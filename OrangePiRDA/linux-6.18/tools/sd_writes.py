#!/usr/bin/env python3
"""Measure how long an SD card needs for small writes.

Installing packages, databases and Docker write little at a time and wait
for the card after each write, so this counts more than the MB/s printed on
the card. Writes 32 MB to a file in the current directory, past the cache,
and deletes it. Takes about 40 seconds with a slow card.
"""
import mmap
import os
import time

NAME = "sd_writes.tmp"
KB = 1024

buffer = mmap.mmap(-1, 1024 * KB)       # O_DIRECT needs aligned memory
buffer.write(os.urandom(1024 * KB))


def measure(fd, size, count, start):
    times = []
    with memoryview(buffer)[:size] as data:
        for i in range(count):
            begin = time.perf_counter()
            os.pwrite(fd, data, start + i * size)
            times.append((time.perf_counter() - begin) * 1000)
    total = sum(times)
    times.sort()
    print("%4d KB  %7.1f  %7.1f  %7.1f  %8.2f" % (
        size // KB, times[0], times[count // 2], times[-1],
        size * count / total / 1000), flush=True)


fd = os.open(NAME, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_DIRECT, 0o600)
try:
    for i in range(32):
        os.pwrite(fd, buffer, i * 1024 * KB)
    os.fsync(fd)
    print("   size  fastest   median  slowest ms    MB/s")
    measure(fd, 4 * KB, 25, 0)
    measure(fd, 16 * KB, 25, 1024 * KB)
    measure(fd, 64 * KB, 25, 2048 * KB)
    measure(fd, 512 * KB, 20, 8192 * KB)
finally:
    os.close(fd)
    os.unlink(NAME)
