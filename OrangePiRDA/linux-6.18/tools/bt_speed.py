#!/usr/bin/env python3
"""Measure how fast and how evenly Bluetooth sends to a connected device.

    sudo python3 bt_speed.py ADDRESS [-t SECONDS]

It sends L2CAP echo answers that nobody asked for. The other side drops them
without an answer, so this measures one direction only, as music needs it.
Stop the music first.
"""
import argparse
import socket
import struct
import time

from radio_watch import BtDeliveries, pauses

SIZE = 660
ECHO_ANSWER = 9


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("address")
    p.add_argument("-t", type=float, default=5, metavar="SECONDS", help="default: 5")
    a = p.parse_args()

    link = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_L2CAP)
    # Little buffering, so that send() waits for the radio
    link.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4608)
    link.settimeout(10)
    link.connect((a.address, 0))
    packet = struct.pack("<BBH", ECHO_ANSWER, 200, SIZE - 4) + bytes(SIZE - 4)

    chip = BtDeliveries()
    chip.start()
    start, sent = time.time(), 0
    while time.time() - start < a.t:
        sent += link.send(packet)
    took = time.time() - start
    chip.stop()
    link.close()

    times = [t for t, _ in chip.seen]
    steps = [b - a for a, b in zip(times, times[1:])] or [0]
    waiting = sum(d for _, d in pauses(times, 0.025))
    print(f"{sent / took / 1000:.0f} kB/s, longest pause {max(steps) * 1000:.0f} ms, "
          f"{100 * waiting / took:.0f} % of the time in pauses over 25 ms")


if __name__ == "__main__":
    main()
