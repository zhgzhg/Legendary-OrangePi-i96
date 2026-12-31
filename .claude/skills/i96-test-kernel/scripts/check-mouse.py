#!/usr/bin/env python3
"""Check a USB mouse: runs on the board, as root.

    check-mouse.py [SECONDS]        default 20

Start it before or after the mouse is plugged in, then move the mouse, click
all buttons and turn the wheel. It ends after SECONDS of use, or when the
mouse rests for 15 seconds after 5 seconds of use, or after 15 minutes. Only reads mice: a keyboard on the same receiver
is not opened.
"""
import glob
import os
import select
import struct
import sys
import time

EVENT = struct.Struct("@LLHHi")
EV_SYN, EV_KEY, EV_REL = 0, 1, 2
REL_X, REL_Y, REL_HWHEEL, REL_WHEEL = 0, 1, 6, 8
BUTTONS = {0x110: "left", 0x111: "right", 0x112: "middle", 0x113: "side",
           0x114: "extra", 0x115: "forward", 0x116: "back", 0x117: "task"}


def bits(path):
    """A capability file: words of the kernel's size, the highest first."""
    value = 0
    for word in open(path).read().split():
        value = value << (struct.calcsize("@L") * 8) | int(word, 16)
    return value


def mice():
    for d in glob.glob("/sys/class/input/event*"):
        try:
            if (bits(d + "/device/capabilities/rel") >> REL_X & 1 and
                    bits(d + "/device/capabilities/key") >> 0x110 & 1):
                yield ("/dev/input/" + os.path.basename(d),
                       open(d + "/device/name").read().strip())
        except OSError:
            pass


def say(*text):
    print(time.strftime("%T"), *text, flush=True)


seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
files, reports, gaps = {}, 0, []
clicks, wheel, side_wheel, moved = {}, [0, 0], 0, [0, 0, 0, 0]
used, last = 0, None
touched = time.time()
give_up = time.time() + 900
say("waiting for a mouse")
while (used < seconds and time.time() < give_up and
       not (used > 5 and time.time() - touched > 15)):
    for path, name in mice():
        if path not in files.values():
            try:
                files[os.open(path, os.O_RDONLY | os.O_NONBLOCK)] = path
                say("found:", name)
            except OSError:
                pass
    for fd in select.select(list(files), [], [], 0.5)[0]:
        try:
            data = os.read(fd, EVENT.size * 64)
        except OSError:
            say("unplugged")
            os.close(fd)
            del files[fd]
            last = None
            continue
        for sec, usec, kind, code, value in EVENT.iter_unpack(data):
            if kind == EV_SYN:
                now = sec + usec / 1e6
                reports += 1
                if last is None and not gaps:
                    say("first movement or click")
                elif last and now - last < 0.5:     # else the hand rested
                    gaps.append((now - last) * 1000)
                    used += now - last
                last = now
                touched = time.time()
            elif kind == EV_KEY and code in BUTTONS and value == 1:
                clicks[BUTTONS[code]] = clicks.get(BUTTONS[code], 0) + 1
            elif kind == EV_REL and code == REL_WHEEL:
                wheel[value < 0] += abs(value)
            elif kind == EV_REL and code == REL_HWHEEL:
                side_wheel += abs(value)
            elif kind == EV_REL and code in (REL_X, REL_Y):
                moved[2 * code + (value < 0)] += abs(value)
if not reports:
    say("no mouse was used")
    sys.exit(1)
say("used for %.0f s" % used)
gaps.sort()
print("moved     right %d, left %d, down %d, up %d" % tuple(moved))
print("clicks    " + (", ".join("%s %d" % c for c in clicks.items()) or "none"))
print("wheel     up %d, down %d, sideways %d" % (*wheel, side_wheel))
if gaps:
    print("reports   %d, while moving one every %.1f ms, 99 %% within %.0f ms, longest pause %.0f ms" % (
        reports, gaps[len(gaps) // 2], gaps[len(gaps) * 99 // 100], gaps[-1]))
