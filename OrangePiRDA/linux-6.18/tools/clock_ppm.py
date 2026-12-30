#!/usr/bin/env python3
"""Measure how fast or slow the board's crystal runs, against public time servers.

    python3 clock_ppm.py [-t SECONDS] [SERVER ...]

It asks each server for the time at the start and at the end, and compares the
difference with CLOCK_MONOTONIC_RAW, which time synchronisation does not touch.
"""
import argparse
import glob
import socket
import struct
import time


def now():
    return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


def ask(address, tries=8):
    """Return (round trip, our time, server time) of the fastest answer."""
    best = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(1)
        for _ in range(tries):
            try:
                sent = now()
                s.sendto(b"\x23" + bytes(47), (address, 123))
                answer = s.recv(48)
                back = now()
            except OSError:
                continue
            r = struct.unpack("!4I", answer[32:48])
            server = (r[0] + r[2] + (r[1] + r[3]) / 2**32) / 2
            if best is None or back - sent < best[0]:
                best = (back - sent, (sent + back) / 2, server)
            time.sleep(0.2)
    return best


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("-t", type=int, default=300, metavar="SECONDS",
                   help="time between the two questions (default: 300)")
    p.add_argument("server", nargs="*",
                   default=["time.cloudflare.com", "time.google.com", "pool.ntp.org"])
    a = p.parse_args()

    for f in glob.glob("/sys/devices/platform/*/*.crystal/trim"):
        with open(f) as t:
            print("crystal trim:", t.read().strip())
    # Look up the names once: a pool name leads to another server each time
    servers = {}
    for name in a.server:
        try:
            servers[name] = socket.gethostbyname(name)
        except OSError as e:
            print(f"{name}: {e}")
    first = {n: ask(ip) for n, ip in servers.items()}
    time.sleep(a.t)
    for name, ip in servers.items():
        x, y = first[name], ask(ip)
        if not x or not y:
            print(f"{name}: no answer")
            continue
        ours, real = y[1] - x[1], y[2] - x[2]
        # A round trip can be uneven by at most half of what it takes
        error = (x[0] + y[0]) / 2 / real * 1e6
        print(f"{name}: {(ours / real - 1) * 1e6:+.1f} ppm, "
              f"at most {error:.1f} ppm wrong, over {real:.0f} s")


if __name__ == "__main__":
    main()
