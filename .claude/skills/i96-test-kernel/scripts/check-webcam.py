#!/usr/bin/env python3
"""Runs on the board and counts the complete pictures of a USB webcam:

    console.py put check-webcam.py /run/check-webcam.py
    console.py run 'python3 /run/check-webcam.py [WIDTH HEIGHT [SECONDS]]'

Needs no package. The pictures are only counted, never read or saved.
"""
import fcntl, select, struct, sys, time

WIDTH, HEIGHT, SECS = list(map(int, sys.argv[1:4])) + [320, 240, 10][len(sys.argv[1:4]):]
CAPTURE, MMAP, ERROR = 1, 1, 0x40
FORMAT = '=3I4s3I'          # type, width, height, pixel format, field, bytes per line, picture size
BUFFER = '=5I4x2q4I6I'      # struct v4l2_buffer of a 32-bit system with 64-bit time


def ioctl(nr, data, direction=3):
    b = bytearray(data)
    fcntl.ioctl(video, direction << 30 | len(b) << 16 | ord('V') << 8 | nr, b)
    return b


def buffer(index):
    return struct.pack(BUFFER, index, CAPTURE, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, MMAP, 0, 0, 0, 0)


if struct.calcsize('P') != 4:
    sys.exit('This runs only on a 32-bit system.')
try:
    video = open('/dev/video0', 'rb+', buffering=0)
except OSError as e:
    sys.exit(f'No webcam: {e}')
answer = ioctl(5, struct.pack(FORMAT, CAPTURE, WIDTH, HEIGHT, b'YUYV', 0, 0, 0).ljust(204, b'\0'))
_, w, h, pixels, _, _, size = struct.unpack_from(FORMAT, answer)
count = struct.unpack_from('=I', ioctl(8, struct.pack('=5I', 4, CAPTURE, MMAP, 0, 0)))[0]
for i in range(count):
    ioctl(15, buffer(i))
ioctl(18, struct.pack('=i', CAPTURE), 1)
good, bad, times, end = 0, 0, [], time.time() + SECS
while time.time() < end:
    if select.select([video], [], [], 1)[0]:
        b = ioctl(17, buffer(0))
        used, flags = struct.unpack_from('=2I', b, 8)
        if used == size and not flags & ERROR:
            good += 1
        else:
            bad += 1
        times.append(time.time())
        ioctl(15, b)
ioctl(19, struct.pack('=i', CAPTURE), 1)
rate = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 else 0
print(f'{w}x{h} {pixels.decode()}: {good} complete pictures, {bad} damaged, {rate:.1f} per second')
sys.exit(0 if good and not bad else 1)
