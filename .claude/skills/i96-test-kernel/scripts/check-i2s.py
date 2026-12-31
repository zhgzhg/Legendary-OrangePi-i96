#!/usr/bin/env python3
"""Check the I2S pins of the i96. Runs on the board, with the overlay i2s.dts:

    check-i2s.py loop    plays into the recording side, inside the chip
    check-i2s.py wire    the same through the pins, with a wire from 20 to 22
    check-i2s.py mic 10  shows the levels of a microphone for 10 s

"loop" and "wire" play random samples and compare each recorded bit. "mic"
does not store the sound.
"""
import array
import math
import os
import random
import subprocess
import sys
import threading
import time

CARD = 'I2S'


def device(direction):
    """The first device of the card that can play or record"""
    card = os.path.basename(os.readlink(f'/proc/asound/{CARD}'))[4:]
    for line in open('/proc/asound/pcm'):
        if line.startswith('%02d-' % int(card)) and direction in line:
            return f'hw:{CARD},{int(line[3:5])}'
    sys.exit(f'{CARD} has no {direction} device')


PLAY, RECORD = device('playback'), device('capture')


def loopback(on):
    subprocess.run(['amixer', '-q', '-c', CARD, 'cset', 'name=Loopback Switch',
                    'on' if on else 'off'], check=True)


def compare(rate, channels, seconds, seed, extra=()):
    """Return the errors, or None if the samples did not arrive at all."""
    count = int(rate * seconds) * channels
    sent = random.Random(seed).randbytes(count * 2)
    form = ['-q', '-t', 'raw', '-f', 'S16_LE', '-r', str(rate), '-c', str(channels), *extra]
    # 0.6 s more, for the start of both programs
    frames = str(int(rate * (seconds + 0.6)))
    rec = subprocess.Popen(['arecord', '-D', RECORD, *form, '-s', frames],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(0.2)
    play = subprocess.Popen(['aplay', '-D', PLAY, *form],
                            stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    play_err = []
    writer = threading.Thread(target=lambda: play_err.append(play.communicate(sent)[1]))
    writer.start()
    got, rec_err = rec.communicate()
    writer.join()
    for text in (rec_err, play_err[0]):
        if text.strip():
            print('   ', text.decode().strip())
    # The first two frames are silent, while the transmitter starts
    offset = 4 * channels
    start = got.find(sent[offset:offset + 32])
    if start < 0:
        return None, len(got)
    length = min(len(sent) - offset, len(got) - start)
    a, b = sent[offset:offset + length], got[start:start + length]
    errors = 0 if a == b else sum(x != y for x, y in zip(a, b))
    return errors, length


def microphone(seconds):
    rate, part = 16000, 1600
    rec = subprocess.Popen(['arecord', '-q', '-D', RECORD, '-t', 'raw', '-f', 'S16_LE', '-r', str(rate),
                            '-c', '1', '-d', str(seconds)], stdout=subprocess.PIPE)
    for i in range(seconds * rate // part):
        samples = array.array('h', rec.stdout.read(part * 2))
        mean = sum(samples) / len(samples)
        rms = math.sqrt(sum((x - mean) ** 2 for x in samples) / len(samples))
        db = 20 * math.log10(rms / 32768) if rms else -100
        print(f'{i * part / rate:5.1f} s  {db:6.1f} dB  {min(samples):6d} to {max(samples):6d}  '
              + '#' * max(0, int(db + 90) // 2), flush=True)
    rec.wait()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    if mode == 'mic':
        loopback(False)
        return microphone(int(sys.argv[2]) if len(sys.argv) > 2 else 5)
    if mode not in ('loop', 'wire'):
        sys.exit(__doc__)
    loopback(mode == 'loop')
    bad = 0
    tests = [(r, 2, 2, ()) for r in (8000, 16000, 32000, 48000, 96000)]
    tests += [(48000, 2, 2, ('--period-size=256', '--buffer-size=1024')),
              (48000, 2, 2, ('--period-size=4096', '--buffer-size=8192')),
              (48000, 2, 20, ())]
    for n, (rate, channels, seconds, extra) in enumerate(tests):
        errors, length = compare(rate, channels, seconds, n, extra)
        want = rate * seconds * channels * 2
        ok = errors == 0 and length > want * 0.99
        bad += not ok
        print(f'{rate:6d} Hz, {channels} channel(s) {" ".join(extra)}: '
              + ('nothing arrived' if errors is None else f'{length} of {want} bytes, {errors} wrong')
              + ('' if ok else '   <-- FAULT'), flush=True)
    loopback(False)
    print('FAULTS: %d' % bad if bad else 'all right')
    sys.exit(bool(bad))


main()
