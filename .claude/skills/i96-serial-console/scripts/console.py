#!/usr/bin/env python3
"""Work with the Orange Pi i96 over its serial console.

One "record" process owns the serial port and writes everything the board
prints to a log. All other commands talk to that process through files, so
nothing is lost between them. See ../SKILL.md.
"""
import argparse, base64, gzip, hashlib, json, os, pathlib, re, struct, subprocess, sys, textwrap, time, zlib

REPO = pathlib.Path(__file__).resolve().parents[4]
STATE = pathlib.Path(os.environ.get('I96_STATE', REPO / 'out' / 'console'))
LOG, TX, REQ, EVENTS, STATUS = (STATE / n for n in
    ('board.log', 'to-board.bin', 'requests.txt', 'events.log', 'status.json'))
BOOT_CMD = REPO / 'OrangePiRDA' / 'linux-6.18' / 'boot' / 'boot.cmd'
BAUD = 921600
LOAD_ADDR = '84000000'
PROMPT = rb'RDA ?> *$'


# ---------------------------------------------------------------- recorder

def crc16_table():
    t = []
    for i in range(256):
        c = i << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xffff
        t.append(c)
    return t


CRC16 = crc16_table()


def crc16(d):
    c = 0
    for b in d:
        c = CRC16[(c >> 8) ^ b] ^ ((c << 8) & 0xffff)
    return c


def find_port():
    from serial.tools import list_ports
    usb = [p.device for p in list_ports.comports() if p.vid is not None]
    if len(usb) == 1:
        return usb[0]
    sys.exit('Give the serial port with --port. USB serial ports found: ' + (', '.join(usb) or 'none'))


class Recorder:
    def __init__(self, port):
        self.port, self.s = port, None
        self.armed = self.typing = False
        self.tail = b''
        self.log = open(LOG, 'ab', buffering=0)
        for f in (TX, REQ, EVENTS):
            open(f, 'ab').close()
        # Only what is added from now on is sent, not leftovers
        self.tx, self.rq = TX.stat().st_size, REQ.stat().st_size
        self.last = 0

    def event(self, text):
        line = time.strftime('%H:%M:%S ') + text
        print(line, flush=True)
        with open(EVENTS, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

    def status(self, force=False):
        if force or time.time() - self.last > 1:
            self.last = time.time()
            try:
                STATUS.write_text(json.dumps({'pid': os.getpid(), 'port': self.port, 'time': self.last,
                                              'open': self.s is not None, 'sent': self.tx}))
            except OSError:
                pass    # someone is reading it, the next one is a second away

    def open(self):
        import serial
        s = serial.Serial()
        s.port, s.baudrate, s.timeout, s.dtr, s.rts = self.port, BAUD, 0.005, False, False
        s.open()
        if hasattr(s, 'set_buffer_size'):
            s.set_buffer_size(rx_size=1 << 20)
        self.s = s
        self.event('open ' + self.port)

    def wait(self, want, secs):
        end = time.time() + secs
        while time.time() < end:
            b = self.s.read(1)
            if b and b in want:
                return b
            if b:
                self.log.write(b)
            self.status()
        return None

    def packet(self, n, d, size):
        d = d.ljust(size, b'\x1a' if size == 1024 else b'\0')
        return bytes([2 if size == 1024 else 1, n & 255, 255 - (n & 255)]) + d + struct.pack('>H', crc16(d))

    def put(self, p):
        for i in range(15):
            self.s.write(p)
            r = self.wait(b'\x06\x15\x18', 3)
            if r == b'\x06':
                return i
            if r == b'\x18':
                raise OSError('cancelled by the board')
            time.sleep(0.05)    # let line noise settle before sending again
            self.s.reset_input_buffer()
        raise OSError('no ACK')

    def ymodem(self, path):
        data, t, again = pathlib.Path(path).read_bytes(), time.time(), 0
        self.event(f'ymodem start {len(data)} bytes')
        if not self.wait(b'C', 15):
            raise OSError("the board never asked for data ('C')")
        time.sleep(0.05)
        self.s.reset_input_buffer()
        self.put(self.packet(0, os.path.basename(path).encode() + b'\0' + str(len(data)).encode() + b'\0', 128))
        self.wait(b'C', 3)
        for i in range(0, len(data), 1024):
            again += self.put(self.packet(i // 1024 + 1, data[i:i + 1024], 1024))
        for _ in range(5):
            self.s.write(b'\x04')
            if self.wait(b'\x06\x15', 2) == b'\x06':
                break
        # U-Boot returns at EOT: a closing null block would end up in its shell
        self.event(f'ymodem done in {time.time() - t:.0f} s, {again} blocks sent again')

    def stop_boot(self, d):
        """Type into U-Boot's countdown. Only from its banner on: earlier keys jam its receiver."""
        self.tail = (self.tail + d)[-3000:]
        if not self.typing and b'U-Boot 2012' in self.tail:
            self.typing = True
            self.event('U-Boot banner')
        if self.typing:
            self.s.write(b' ')
            if re.search(PROMPT, self.tail):
                self.s.write(b'\x03')
                self.armed = self.typing = False
                self.event('at the U-Boot prompt')
            elif b'Starting kernel' in self.tail:
                self.typing, self.tail = False, b''
                self.event('missed the prompt, trying again on the next start')

    def step(self):
        d = self.s.read(max(1, self.s.in_waiting))
        if d:
            self.log.write(d)
        if self.armed:
            self.stop_boot(d)
        n = TX.stat().st_size
        if n > self.tx:
            with open(TX, 'rb') as f:
                f.seek(self.tx)
                c = f.read(n - self.tx)
            for i in range(0, len(c), 8):       # paced, the board has no flow control
                self.s.write(c[i:i + 8])
                time.sleep(0.002)
                if self.s.in_waiting:
                    self.log.write(self.s.read(self.s.in_waiting))
            self.tx = n
            self.status(True)
        n = REQ.stat().st_size
        if n > self.rq:
            with open(REQ, 'rb') as f:
                f.seek(self.rq)
                c = f.read(n - self.rq).decode()
            if c.endswith('\n'):
                self.rq = n
                for line in c.splitlines():
                    if line == 'stop-boot':
                        self.armed, self.typing, self.tail = True, False, b''
                        self.event('waiting for U-Boot')
                    elif line == 'boot-on':
                        self.armed = self.typing = False
                    elif line.startswith('ymodem '):
                        try:
                            self.ymodem(line[7:])
                        except OSError as e:
                            self.event(f'ymodem FAILED: {e}')
        self.status()

    def loop(self):
        import serial
        lost = False
        while True:
            try:
                if not self.s:
                    self.open()
                    lost = False
                self.step()
            except (serial.SerialException, OSError) as e:
                # The PC slept or the adapter was unplugged: the port comes back
                if not lost:
                    self.event(f'port lost, waiting for it: {e}')
                    lost = True
                try:
                    self.s and self.s.close()
                except Exception:
                    pass
                self.s = None
                self.status()
                time.sleep(1)


def recorder_status():
    for _ in range(5):
        try:
            return json.loads(STATUS.read_text())
        except (OSError, ValueError):
            time.sleep(0.1)
    return {}


# ------------------------------------------------------------------ client

class Fail(Exception):
    pass


# Prints a file as short lines, each with its number and checksum, so that the
# PC can ask again for the lines that the console damaged. Line -1 describes the
# file, line -2 is an error message.
HELPER_SRC = '''import sys,zlib,gzip,hashlib,base64
def p(i,b):
    b=base64.b64encode(b)
    print('~%d %08x %s~'%(i,zlib.crc32(b'%d '%i+b),b.decode()))
try:
    d=open(sys.argv[1],'rb').read(); g=gzip.compress(d,9,mtime=0); n=(len(g)+47)//48
    for i in [int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else range(-1,n):
        p(i,g[i*48:i*48+48] if i>=0 else b'%d %d '%(n,len(d))+hashlib.md5(d).hexdigest()[:16].encode())
except OSError as e:
    for i in 1,2,3: p(-2,str(e).encode())
for i in 1,2,3: print('~E%d~'%7)
'''
HELPER = f'/run/i96/h-{hashlib.md5(HELPER_SRC.encode()).hexdigest()[:6]}.py'


def quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def undo_git_bash(s):
    """Git Bash turns /run/x in an argument into C:/Program Files/Git/run/x. Turn it back."""
    if os.environ.get('MSYSTEM') and re.search(r'[A-Za-z]:/', s):
        try:
            r = subprocess.run(['cygpath', '-m', '/tmp', '/'], capture_output=True, text=True, check=True).stdout.split('\n')
        except (OSError, subprocess.CalledProcessError):
            return s
        s = s.replace(r[0], '/tmp').replace(r[1].rstrip('/') + '/', '/')
    return s


def clean(b):
    b = re.sub(rb'\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07]*\x07|.)', b'', b)
    return b.replace(b'\r', b'').replace(b'\0', b'')


class Board:
    def __init__(self):
        st = recorder_status()
        if time.time() - st.get('time', 0) > 6:
            raise Fail('The recorder is not running. Start it as a background task:\n'
                       f'  python {pathlib.Path(__file__).as_posix()} record')
        if not st['open']:
            raise Fail(f'The recorder runs, but the port {st["port"]} is gone. Is the serial adapter plugged in?')
        self.mark()

    def mark(self):
        self.pos = LOG.stat().st_size

    def new(self):
        with open(LOG, 'rb') as f:
            f.seek(self.pos)
            return clean(f.read())

    def send(self, data):
        with open(TX, 'ab') as f:
            f.write(data)
            end = f.tell()
        limit = time.time() + 5 + len(data) / 1000
        while recorder_status().get('sent', 0) < end:
            if time.time() > limit:
                raise Fail('The recorder does not send. Is it busy or stopped?')
            time.sleep(0.02)

    def request(self, line):
        with open(REQ, 'ab') as f:
            f.write(line.encode() + b'\n')

    def wait(self, regex, secs):
        end = time.time() + secs
        while True:
            m = re.search(regex, self.new(), re.M)
            if m or time.time() > end:
                return m
            time.sleep(0.05)

    def type(self, line, regex, secs):
        self.mark()
        self.send(line.encode() + b'\r')
        return self.wait(regex, secs)

    def login(self):
        """Get a shell prompt, and log in if that is needed."""
        user, password = os.environ.get('I96_USER', 'root'), os.environ.get('I96_PASSWORD', 'orangepi')
        quiet, end = 0, time.time() + 120
        while quiet < 4 and time.time() < end:
            m = self.type('', rb'(login: ?|Password: ?|RDA ?> ?|[#$] )$', 4)
            text = m.group(1) if m else b''
            size = 0
            while not m and len(self.new()) > size + 10 and time.time() < end:
                size = len(self.new())      # still starting: only listen, Enter would stop U-Boot
                self.wait(rb'login: ?$', 5)
            quiet = 0 if size else quiet + 1
            if text.startswith(b'RDA'):
                raise Fail('The board is at the U-Boot prompt, not in Linux.')
            if text[:1] in b'#$' and text:
                return
            if b'login' in text:
                if self.type(user, rb'Password: ?$', 8):
                    m = self.type(password, rb'([#$] $|incorrect)', 25)
                    if m and m.group(1) != b'incorrect':
                        # Kernel messages on the console damage everything else
                        self.type('dmesg -n 1 2>/dev/null; mkdir -p /run/i96', rb'[#$] $', 5)
                        return
                    if m:
                        raise Fail('Wrong user or password. Set I96_USER and I96_PASSWORD.')
        raise Fail('No answer from the board. It is off, it hangs, or a program runs on its console.\n'
                   'Last output:\n' + tail_text(8))

    def put_bytes(self, data, remote):
        b = base64.b64encode(gzip.compress(data, 9, mtime=0)).decode()
        want = hashlib.md5(data).hexdigest().encode()
        for _ in range(3):
            self.type('mkdir -p /run/i96; : > /run/i96/up', rb'[#$] $', 5)
            for i in range(0, len(b), 800):     # a terminal line holds 4095 characters
                self.type(f"printf %s '{b[i:i + 800]}' >> /run/i96/up", rb'[#$] $', 5)
            self.type(f'base64 -d /run/i96/up | gzip -d > {quote(remote)}; '
                      f'for i in 1 2 3; do md5sum < {quote(remote)}; done; rm /run/i96/up', want + rb'|[#$] $', 10)
            text = self.new()
            if want in text:
                self.wait(rb'[#$] $', 3)
                return
            m = re.search(rb'bash: .*(No such|denied|Read-only|directory|No space).*', text)
            if m:
                raise Fail(m.group(0).decode('utf-8', 'replace'))
        raise Fail(f'{remote} arrived damaged three times')

    def get_bytes(self, remote):
        got, total, helped = {}, None, False
        for _ in range(12):
            if total is None:
                want = ''
            else:
                missing = [i for i in range(-1, total) if i not in got]
                if not missing:
                    break
                want = ' ' + ','.join(map(str, missing[:120]))
            self.type(f'python3 -I {HELPER} {quote(remote)}{want}', rb'(~E7~|open file)', 60)
            time.sleep(0.15)
            for i, c, b in re.findall(rb'~(-?\d+) ([0-9a-f]{8}) ([A-Za-z0-9+/=]*)~', self.new()):
                if zlib.crc32(i + b' ' + b) == int(c, 16):
                    got[int(i)] = base64.b64decode(b)
            if -2 in got:
                raise Fail(got[-2].decode('utf-8', 'replace'))
            if -1 in got:
                total = int(got[-1].split()[0])
            elif not got and not helped:
                helped = True
                self.put_bytes(HELPER_SRC.encode(), HELPER)
        if total is None or any(i not in got for i in range(total)):
            raise Fail(f'{remote} could not be read without damage')
        _, size, md5 = got[-1].split()
        d = gzip.decompress(b''.join(got[i] for i in range(total)))
        if len(d) != int(size) or hashlib.md5(d).hexdigest()[:16].encode() != md5:
            raise Fail(f'{remote}: wrong checksum')
        return d

    def run(self, cmd, secs):
        """Run a command, return its exit code and its exact output."""
        self.login()
        self.put_bytes(cmd.encode() + b'\n', '/run/i96/cmd')
        n = int(time.time() * 1000) % 100000000
        line = (f'bash /run/i96/cmd </dev/null >/run/i96/out 2>&1; r=$?; '
                f'for i in 1 2 3; do echo "~D$(({n}+1)) $r~"; done')
        m = self.type(line, rb'~D%d (\d+)~' % (n + 1), secs)
        if not m:
            raise Fail(f'Not finished after {secs} s, the command still runs on the console.\n'
                       'Give it more time with "wait", or stop it with "key ctrl-c".')
        self.wait(rb'[#$] $', 3)
        return int(m.group(1)), self.get_bytes('/run/i96/out')

    def events(self, pos, regex, secs):
        end = time.time() + secs
        while True:
            with open(EVENTS, encoding='utf-8') as f:
                f.seek(pos)
                t = f.read()
            m = re.search(regex, t)
            if m or time.time() > end:
                return m
            time.sleep(0.2)

    def stop_boot(self, reboot, secs):
        pos = EVENTS.stat().st_size
        restart = b'systemctl reboot\r'
        if self.in_uboot():
            reboot, restart = True, b'reset\r'
        elif reboot:
            self.login()
        self.request('stop-boot')
        self.events(pos, 'waiting for U-Boot', 5)
        if reboot:
            self.send(restart)
        else:
            print('Waiting for the board: switch its power off and on again.', flush=True)
        if not self.events(pos, 'at the U-Boot prompt', secs):
            raise Fail('U-Boot did not appear.')
        time.sleep(0.6)

    def in_uboot(self):
        self.mark()
        self.send(b'\x03')      # not Enter: U-Boot would repeat its last command
        return self.wait(PROMPT, 1.5)

    def uboot(self, line, quiet=3):
        """Run a U-Boot command. The prompt itself can be damaged: ask for it again when nothing more comes."""
        self.mark()
        self.send(line.encode() + b'\r')
        for _ in range(4):
            size = -1
            while size != len(self.new()):
                size = len(self.new())
                if self.wait(PROMPT, quiet):
                    return self.new()
            self.send(b'\x03')
        raise Fail(f'U-Boot: no prompt after "{line}"\n' + self.new().decode('utf-8', 'replace')[-400:])

    def uboot_check(self, line, regex, what):
        """The console drops characters, so one wrong answer proves nothing."""
        for _ in range(4):
            if re.search(regex, self.uboot(line)):
                return
        raise Fail(what)

    def ramboot(self, image, extra, reboot, secs):
        data = pathlib.Path(image).read_bytes()
        if data[0x24:0x28] != b'\x18\x28\x6f\x01':
            raise Fail(f'{image} is not a zImage')
        cmds, bootargs, pads = boot_settings(extra)
        # Always from a fresh start: loading the modem firmware a second time stops the modem
        self.stop_boot(reboot, secs)
        pos = EVENTS.stat().st_size
        self.send(f'loady {LOAD_ADDR}\r'.encode())
        time.sleep(1)
        self.request('ymodem ' + str(pathlib.Path(image).resolve()))
        print(f'Sending {len(data)} bytes, about {len(data) / 62000:.0f} s', flush=True)
        m = self.events(pos, r'ymodem (done|FAILED).*', 60 + len(data) / 20000)
        if not m or m.group(1) != 'done':
            raise Fail(m.group(0) if m else 'the transfer did not finish')
        time.sleep(0.5)
        self.uboot_check(f'crc32 {LOAD_ADDR} {len(data):x}', b'%08x' % zlib.crc32(data), 'The kernel arrived damaged.')
        for c in cmds:
            self.uboot(c, 10)
        for addr, value in pads:
            self.uboot(f'mw.l {addr} {value}')
            self.uboot_check(f'md.l {addr} 1', addr.encode() + b': ' + value.lower().zfill(8).encode() + rb'\b', f'Pad register {addr} is not {value}.')
        # Lines of more than about 128 characters always lose some, so check the arguments in pieces
        parts = textwrap.wrap(bootargs, 80, break_long_words=False, break_on_hyphens=False)
        for i, p in enumerate(parts):
            self.uboot_check(f'setenv args{i} "{p}"; printenv args{i}',
                             rb'(?m)^args%d=' % i + re.escape(p.encode()) + rb'$', 'The kernel arguments arrived damaged.')
        self.uboot_check('setenv bootargs "' + ' '.join('${args%d}' % i for i in range(len(parts))) + '"; printenv bootargs',
                         rb'(?m)^bootargs=' + re.escape(bootargs[:60].encode()) + rb'.*' + re.escape(bootargs[-20:].encode()) + rb'$',
                         'The kernel arguments arrived damaged.')
        m = self.type(f'bootz {LOAD_ADDR}', rb'(login:|Kernel panic.*|U-Boot 2012)', 120)
        if not m or not m.group(1).startswith(b'login'):
            raise Fail('The kernel did not start: ' + (m.group(1).decode() if m else 'no login prompt after 120 s') +
                       '\n' + tail_text(25))
        if b'modem handshake failed' in self.new():
            raise Fail('The kernel started, but the modem does not run: no USB, WiFi and Bluetooth. Try again.')


def boot_settings(extra):
    """Take the boot steps of Linux 6.18 from boot.cmd, the only place where they are kept."""
    t = BOOT_CMD.read_text()
    root = re.search(r'setenv rootargs "(.*)"', t).group(1)
    part = t[t.rindex('\nelse\n'):]
    args = re.search(r'setenv bootargs "(.*)"', part).group(1).replace('${rootargs}', root)
    # Without the card, restart after 15 + 10 s instead of waiting for ever:
    # a hanging board can only be reset by hand
    args = re.sub(r'\brootwait\b(?!=)', 'rootwait=15', args)
    pads = re.findall(r'mw\.l (\w+) (\w+)', part)
    modem = [l.strip() for l in t[:t.index('if test')].splitlines() if 'modem' in l and not l.startswith('#')
             or l.startswith('mdcom')]
    if len(pads) < 5 or len(modem) < 3 or 'panic=' not in args:
        raise Fail(f'{BOOT_CMD} has changed, please adapt boot_settings()')
    return modem, ' '.join((args + ' ' + extra).split()), pads


def tail_text(lines):
    with open(LOG, 'rb') as f:
        f.seek(max(0, LOG.stat().st_size - 200 * lines - 2000))
        return '\n'.join(clean(f.read()).decode('utf-8', 'replace').split('\n')[-lines:])


KEYS = {'enter': b'\r', 'ctrl-c': b'\x03', 'ctrl-d': b'\x04', 'esc': b'\x1b', 'space': b' '}


def main():
    sys.stdout.reconfigure(errors='replace')     # damaged characters from the board
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='do', required=True)
    c = s.add_parser('record', help='own the serial port and log it; runs until it is stopped')
    c.add_argument('--port', help='for example COM5 or /dev/ttyUSB0; default: the only USB serial port')
    s.add_parser('status', help='is the recorder running?')
    c = s.add_parser('run', help='run a command, print its exact output, return its exit code')
    c.add_argument('command', help='"-" reads it from standard input'); c.add_argument('--timeout', type=float, default=60)
    c = s.add_parser('put', help='copy a small file to the board'); c.add_argument('local'); c.add_argument('remote')
    c = s.add_parser('get', help='copy a small file from the board'); c.add_argument('remote'); c.add_argument('local')
    c = s.add_parser('tail', help='show the end of the log'); c.add_argument('lines', type=int, nargs='?', default=30)
    c = s.add_parser('wait', help='wait until new output matches a regular expression')
    c.add_argument('regex'); c.add_argument('--timeout', type=float, default=60)
    c = s.add_parser('key', help='type one key'); c.add_argument('key', choices=KEYS)
    for n, h in (('uboot', 'restart and stop at the U-Boot prompt'), ('ramboot', 'start a kernel from memory')):
        c = s.add_parser(n, help=h)
        if n == 'ramboot':
            c.add_argument('image', help='zImage with the device tree appended')
            c.add_argument('--args', default='', help='additional kernel arguments')
        else:
            c.add_argument('line', nargs='*', help='U-Boot commands to run there, "boot" starts Linux')
        c.add_argument('--power-cycle', action='store_true', help='wait for a person to do it, instead of restarting Linux')
        c.add_argument('--timeout', type=float, default=None)
    a = p.parse_args()
    STATE.mkdir(parents=True, exist_ok=True)
    if a.do == 'record':
        if time.time() - recorder_status().get('time', 0) < 6:
            sys.exit('A recorder is already running: ' + str(recorder_status()))
        return Recorder(a.port or find_port()).loop()
    if a.do == 'tail':
        return print(tail_text(a.lines))
    b = Board()
    if a.do == 'status':
        print('recorder is running, port', recorder_status()['port'], '- log', LOG)
    elif a.do == 'run':
        code, out = b.run(sys.stdin.read() if a.command == '-' else undo_git_bash(a.command), a.timeout)
        sys.stdout.buffer.write(out)
        sys.stdout.flush()
        sys.exit(code)
    elif a.do == 'put':
        b.login()
        d = pathlib.Path(a.local).read_bytes()
        a.remote = undo_git_bash(a.remote)
        b.put_bytes(d, a.remote)
        print(f'{a.remote}: {len(d)} bytes, checksum is right')
    elif a.do == 'get':
        b.login()
        d = b.get_bytes(undo_git_bash(a.remote))
        pathlib.Path(a.local).write_bytes(d)
        print(f'{a.local}: {len(d)} bytes, checksum is right')
    elif a.do == 'wait':
        m = b.wait(a.regex.encode(), a.timeout)
        print(b.new().decode('utf-8', 'replace')[-4000:])
        sys.exit(0 if m else 1)
    elif a.do == 'key':
        b.send(KEYS[a.key])
    else:
        secs = a.timeout or (3600 if a.power_cycle else 180)     # some services stop only after 90 s
        if a.do == 'uboot':
            if not b.in_uboot():
                b.stop_boot(not a.power_cycle, secs)
            print('at the U-Boot prompt')
            for line in a.line:
                if line in ('boot', 'reset'):
                    b.send(line.encode() + b'\r')
                    break
                print(b.uboot(undo_git_bash(line), 10).decode('utf-8', 'replace'))
        else:
            b.ramboot(a.image, a.args, not a.power_cycle, secs)
            print('started, the login prompt is there')


if __name__ == '__main__':
    try:
        main()
    except Fail as e:
        # Like ssh: 255 is a failure of the tool, anything else comes from the command
        print(e, file=sys.stderr)
        sys.exit(255)
    except KeyboardInterrupt:
        pass
