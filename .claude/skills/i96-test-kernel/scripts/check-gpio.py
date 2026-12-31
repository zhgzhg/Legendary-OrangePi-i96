#!/usr/bin/env python3
"""Test the GPIOs of the 40-pin header: runs on the board, as root, in 5 seconds.

Switches every free pin with WiringPi's gpio command in all three numberings,
and compares with the hardware registers. The pins of SPI, I2C and Bluetooth
are only read. NOTHING MAY BE CONNECTED TO THE HEADER: the pins become outputs.
"""
import mmap, os, struct, subprocess, sys, time
NAMES = dict(zip([3]+[5]+list(range(7, 35)), 'B8 C8 C7 A2 B9 A4 A14 A6 C6 A3 A0 A10 A1 A9 B6 A13 B7 A11 A15 A20 B24 D2 D3 A22 A30 A29 A28 A27 A26 A25'.split()))
WPI = dict(enumerate([23,24,25,26,29,30,31,32,33,34,15,17,8,14,10,12,18,16,22,20,11,13,28,27,19,21,5,7,9,3]))
IO = {'A': 0x20930000, 'B': 0x20931000, 'D': 0x20932000, 'C': 0x11a08000}
PAD = {'C': 0x11a09008, 'A': 0x11a0900c, 'B': 0x11a09010, 'D': 0x11a09014}
NUM = {'A': 0, 'B': 32, 'D': 64, 'C': 96}
# not touched: pins used by SPI, I2C, the Bluetooth UART and 13 (driven by the Bluetooth chip)
SKIP = {5, 7, 8, 10, 11, 12, 13, 14, 15, 17, 19, 21}
fd = os.open('/dev/mem', os.O_RDWR | os.O_SYNC); maps = {}
def rd(a):
    p = a & ~4095
    if p not in maps: maps[p] = mmap.mmap(fd, 4096, offset=p)
    return struct.unpack('<I', maps[p][a-p:a-p+4])[0]
def regs(): return {b: (rd(PAD[b]), rd(IO[b])) for b in PAD}
def gpio(*a):
    r = subprocess.run(['gpio', *map(str, a)], capture_output=True, text=True, timeout=10)
    if r.returncode or r.stderr: print('   gpio', *a, '->', r.returncode, r.stderr.strip())
    return r.stdout.strip()
bad = 0; n = 0; t0 = time.time()
start = regs()
for w, pin in WPI.items():
    b, i = NAMES[pin][0], int(NAMES[pin][1:]); g = NUM[b] + i
    bit = lambda a: rd(a) >> i & 1
    for opt, num in ((), w), (('-g',), g), (('-1',), pin):
        if pin in SKIP:
            v = gpio(*opt, 'read', num); lv = bit(IO[b] + 12)
            ok = v in '01' and len(v) == 1; line = 'read %s level %d' % (v, lv)
        else:
            gpio(*opt, 'mode', num, 'out'); m = bit(PAD[b]), bit(IO[b])
            gpio(*opt, 'write', num, 1); h = bit(IO[b] + 12), gpio(*opt, 'read', num)
            gpio(*opt, 'write', num, 0); l = bit(IO[b] + 12), gpio(*opt, 'read', num)
            gpio(*opt, 'toggle', num); t = bit(IO[b] + 12)
            gpio(*opt, 'mode', num, 'in'); e = bit(PAD[b]), bit(IO[b])
            ok = (m, h, l, t, e) == ((1, 0), (1, '1'), (0, '0'), 1, (1, 1)); line = '%s %s %s %s %s' % (m, h, l, t, e)
        n += 1; bad += not ok
        if not ok: print('wPi %2d pin %2d %-3s gpio %3d %s: %s' % (w, pin, NAMES[pin], g, opt, line))
# The kernel and WiringPi use the same registers: when the kernel changes a pin, the
# outputs that WiringPi has set in the same bank must stay outputs
def sysfs(name, value): open('/sys/class/gpio/' + name, 'w').write(str(value))
for pin, other in ((29, 30), (3, 25), (27, 26)):
    b, i, g = NAMES[pin][0], int(NAMES[pin][1:]), NUM[NAMES[other][0]] + int(NAMES[other][1:])
    new = not os.path.exists('/sys/class/gpio/gpio%d' % g)
    if new: sysfs('export', g)
    gpio('-1', 'mode', pin, 'out'); sysfs('gpio%d/direction' % g, 'in')
    ok = not rd(IO[b]) >> i & 1; bad += not ok; n += 1
    gpio('-1', 'mode', pin, 'in')
    if new: sysfs('unexport', g)
    if not ok: print('pin %d is no output any more after the kernel made pin %d an input' % (pin, other))
end = regs()
for b in PAD:
    mask = sum(1 << int(x[1:]) for p, x in NAMES.items() if x[0] == b and p not in SKIP)
    for k, what in enumerate(('pad', 'direction')):
        if (start[b][k] ^ end[b][k]) & ~mask & 0xffffffff:
            bad += 1; print('bank %s: %s of other pins changed: %08x -> %08x' % (b, what, start[b][k], end[b][k]))
print('%d pin tests in %.0f s, faults: %d' % (n, time.time() - t0, bad))
sys.exit(bad > 0)
