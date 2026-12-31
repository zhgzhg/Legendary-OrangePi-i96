#!/usr/bin/env python3
"""Check an I2C port of the 40-pin header with an SSD1306 display (128x64).

Runs on the board, as root or in the group i2c:

    check-oled.py               all checks, with moving bars on the display
    check-oled.py wait [s]      show a picture as soon as a display answers

Wiring: SCL pin 15, SDA pin 17 (port 1) or SCL pin 19, SDA pin 21 (port 2),
VCC pin 35 (2.8 V), GND pin 39. Never use the 5 V of pin 37: many displays pull
the signals up to their supply, and the pins of the board are made for 2.8 V.
"""
import ctypes
import fcntl
import os
import sys
import time

I2C_RDWR = 0x0707
PORTS, ADDRESSES = (1, 2), (0x3c, 0x3d)
INIT = bytes.fromhex("aed580a83fd300408d142002a1c8da1281cfd9f1db40a4a6")


class Msg(ctypes.Structure):
    _fields_ = [("addr", ctypes.c_uint16), ("flags", ctypes.c_uint16),
                ("len", ctypes.c_uint16), ("buf", ctypes.POINTER(ctypes.c_uint8))]


class Rdwr(ctypes.Structure):
    _fields_ = [("msgs", ctypes.POINTER(Msg)), ("nmsgs", ctypes.c_uint32)]


def transfer(fd, addr, data=b"", read=0):
    size = read or len(data)
    buf = (ctypes.c_uint8 * max(size, 1))(*data)
    msg = Msg(addr, 1 if read else 0, size, buf)
    fcntl.ioctl(fd, I2C_RDWR, Rdwr(ctypes.pointer(msg), 1))
    return bytes(buf)


def answers(fd, addr, data=b"\x00\xe3"):        # e3 is the command "do nothing"
    try:
        transfer(fd, addr, data)
        return True
    except OSError:
        return False


def picture(shift=0):
    """A frame, a diagonal and bars that move with "shift", as 8 rows of 128 bytes."""
    rows = [bytearray(128) for _ in range(8)]
    for x in range(128):
        rows[0][x] |= 0x01
        rows[7][x] |= 0x80
        rows[x // 16][x] |= 1 << (x // 2 % 8)
        if (x + shift) // 4 % 2:
            rows[5][x] |= 0xff
    for row in rows:
        row[0] = row[127] = 0xff
    return rows


def show(fd, addr, rows):
    for page, row in enumerate(rows):
        transfer(fd, addr, bytes((0, 0xb0 + page, 0x00, 0x10)))
        transfer(fd, addr, b"\x40" + bytes(row))


def start(fd, addr):
    transfer(fd, addr, b"\x00" + INIT)
    show(fd, addr, picture())
    transfer(fd, addr, b"\x00\xaf")


def main():
    ports = {n: os.open("/dev/i2c-%d" % n, os.O_RDWR) for n in PORTS}
    end = time.time()
    if sys.argv[1:2] == ["wait"]:
        end += float(sys.argv[2]) if len(sys.argv) > 2 else 600
    while True:
        found = [(n, a) for n in PORTS for a in ADDRESSES if answers(ports[n], a)]
        if found or time.time() >= end:
            break
        time.sleep(.3)
    if not found:
        sys.exit("no display answers on port 1 or 2")

    bad = 0
    for n, addr in found:
        fd = ports[n]
        start(fd, addr)
        print("port %d: display at 0x%02x, picture sent" % (n, addr))
        if sys.argv[1:2] == ["wait"]:
            continue

        # An empty message, as i2cdetect sends it, also to an address without a device
        empty = answers(fd, addr, b"") and not answers(fd, addr ^ 1, b"")
        print("  empty messages: %s" % ("right" if empty else "WRONG"))

        # Bit 6 of the status is set while the display is off
        right = 0
        for i in range(50):
            transfer(fd, addr, bytes((0, 0xaf - i % 2)))
            right += transfer(fd, addr, read=1)[0] >> 6 & 1 == i % 2
        transfer(fd, addr, b"\x00\xaf")
        print("  status read back: %d of 50 right" % right)

        errors, count, begin = 0, 100, time.time()
        for i in range(count):
            try:
                show(fd, addr, picture(i))
            except OSError:
                errors += 1
        rate = count / (time.time() - begin)
        print("  %d pictures: %d errors, %.1f per second" % (count, errors, rate))
        bad += not empty or right != 50 or errors > 0
    print("NOT right" if bad else "all right")
    sys.exit(bad > 0)


main()
