#!/usr/bin/env python3
"""Watch WiFi and Bluetooth at the same time and list every pause.

    sudo python3 radio_watch.py [-t SECONDS] [-g MS] [-i wlan0] [-p ADDRESS]

Start the music or the download first, then this. Bluetooth pauses come from
the chip's own reports of delivered packets, WiFi pauses from missing answers
to 10 pings per second. Network searches and stalls of the whole system are
listed too, because both look like radio trouble.
"""
import argparse
import re
import socket
import struct
import subprocess
import threading
import time

COMPLETED_PACKETS = 0x13


class BtDeliveries(threading.Thread):
    """Collect (time, packets) each time the Bluetooth chip reports deliveries."""

    def __init__(self, adapter=0):
        super().__init__(daemon=True)
        self.seen = []
        self.running = True
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
        # struct hci_filter: packet types, events, command
        self.sock.setsockopt(socket.SOL_HCI, socket.HCI_FILTER, struct.pack(
            "<IIIH2x", 1 << 4, 1 << COMPLETED_PACKETS, 0, 0))
        self.sock.bind((adapter,))
        self.sock.settimeout(0.3)

    def run(self):
        while self.running:
            try:
                event = self.sock.recv(300)
            except TimeoutError:
                continue
            except OSError:
                break
            links = struct.iter_unpack("<HH", event[4:4 + 4 * event[3]])
            self.seen.append((time.time(), sum(count for _, count in links)))

    def stop(self):
        self.running = False
        self.join()
        self.sock.close()


def pauses(times, longer_than):
    return [(a, b - a) for a, b in zip(times, times[1:]) if b - a > longer_than]


def rx_bytes(interface):
    with open(f"/sys/class/net/{interface}/statistics/rx_bytes") as f:
        return int(f.read())


def gateway(interface):
    out = subprocess.run(["ip", "route", "show", "default", "dev", interface],
                         capture_output=True, text=True).stdout
    m = re.search(r"via (\S+)", out)
    return m and m[1]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("-t", type=int, default=60, metavar="SECONDS", help="default: 60")
    p.add_argument("-g", type=int, default=150, metavar="MS",
                   help="list pauses longer than this (default: 150)")
    p.add_argument("-i", default="wlan0", metavar="INTERFACE", help="default: wlan0")
    p.add_argument("-p", metavar="ADDRESS", help="ping this address (default: the router)")
    a = p.parse_args()

    start = time.time()
    gap = a.g / 1000
    events, answers, rates, children = [], [], [], []

    def child(command, handle):
        c = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        children.append(c)
        threading.Thread(target=lambda: [handle(line) for line in c.stdout], daemon=True).start()

    def on_ping(line):
        m = re.match(r"\[([\d.]+)\].*icmp_seq=(\d+).* time=([\d.]+)", line)
        if m:
            answers.append((float(m[1]), int(m[2]), float(m[3])))

    def on_wifi(line):
        if re.search(r"scan started|connected|CQM", line):
            events.append((time.time(), "WiFi: " + line.split(": ", 1)[-1].strip()))

    def heartbeat():
        last = time.time()
        while True:
            time.sleep(0.02)
            t = time.time()
            if t - last > gap:
                events.append((last, f"the whole system stalled for {(t - last) * 1000:.0f} ms"))
            last = t

    try:
        bt = BtDeliveries()
        bt.start()
    except OSError as e:
        bt = None
        print("no Bluetooth:", e)
    target = a.p or gateway(a.i)
    if target:
        child(["ping", "-n", "-D", "-i", "0.1", "-I", a.i, target], on_ping)
    else:
        print(f"{a.i} is not connected")
    child(["stdbuf", "-oL", "iw", "event"], on_wifi)
    threading.Thread(target=heartbeat, daemon=True).start()

    try:
        while time.time() - start < a.t:
            before, t = rx_bytes(a.i), time.time()
            time.sleep(min(5, max(0.1, start + a.t - t)))
            rates.append((rx_bytes(a.i) - before) / (time.time() - t) / 1000)
    except KeyboardInterrupt:
        pass
    for c in children:
        c.terminate()
    if bt:
        bt.stop()

    print("WiFi receives, kB/s:", " ".join(f"{r:.0f}" for r in rates))
    if len(answers) > 1:
        asked = answers[-1][1] - answers[0][1] + 1
        ms = sorted(x[2] for x in answers)
        print(f"WiFi ping: {100 * (1 - len(answers) / asked):.1f} % lost, "
              f"median {ms[len(ms) // 2]:.0f} ms, 90 % below {ms[len(ms) * 9 // 10]:.0f} ms, "
              f"longest {ms[-1]:.0f} ms")
        events += [(t, f"no WiFi answer for {d * 1000:.0f} ms")
                   for t, d in pauses([x[0] for x in answers], gap + 0.1)]
    if bt and len(bt.seen) > 1:
        times = [x[0] for x in bt.seen]
        found = pauses(times, gap)
        longest = max(b - a for a, b in zip(times, times[1:]))
        print(f"Bluetooth: {sum(x[1] for x in bt.seen) / (times[-1] - times[0]):.0f} packets/s, "
              f"{len(found)} pauses, longest {longest * 1000:.0f} ms")
        events += [(t, f"Bluetooth paused for {d * 1000:.0f} ms") for t, d in found]
    elif bt:
        print("Bluetooth: nothing sent")
    for t, text in sorted(events):
        print(f"{t - start:7.2f} s  {text}")


if __name__ == "__main__":
    main()
