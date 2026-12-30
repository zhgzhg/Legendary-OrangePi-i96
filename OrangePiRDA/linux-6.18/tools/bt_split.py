#!/usr/bin/env python3
"""Show or change how WiFi and Bluetooth of the RDA5991g share the radio.

    sudo python3 bt_split.py                      show the turns
    sudo python3 bt_split.py 48 48 16 48          Bluetooth and WiFi with data, then without

The turns are in slots of 625 us and count while a Bluetooth device is
connected. A change works at once, also during music, and is gone when the
adapter is switched off. The driver's values are in rda5991g_misc in hci_rda.c.
"""
import struct
import subprocess
import sys

# Vendor commands of the chip: write and read its memory
WRITE, READ = "0x102", "0x101"
IDLE_BT, IDLE_WIFI_DATA_BT, DATA_WIFI = 0x800033CC, 0x800033D0, 0x800033D4


def command(which, *words):
    data = b"\x00\x01" + b"".join(struct.pack("<I", w) for w in words)
    out = subprocess.run(["hcitool", "cmd", "0x3f", which, *(f"{b:02x}" for b in data)],
                         capture_output=True, text=True, check=True).stdout
    answer = bytes.fromhex("".join(out.split("plen")[-1].split("\n", 1)[1].split()))
    # Number of commands, the command, a status; then the data
    if len(answer) < 4 or answer[3]:
        sys.exit("the chip refused the command: " + answer.hex(" "))
    return answer


def read(address):
    return struct.unpack("<I", command(READ, address)[-4:])[0]


def main():
    if len(sys.argv) == 5:
        bt, wifi, idle_bt, idle_wifi = (int(x) for x in sys.argv[1:])
        # All zeros stop Bluetooth completely
        if not all(1 <= x <= 1000 for x in (bt, wifi, idle_bt, idle_wifi)):
            sys.exit("each turn must be 1 to 1000 slots")
        command(WRITE, IDLE_BT, idle_bt << 16 | read(IDLE_BT) & 0xFFFF)
        command(WRITE, IDLE_WIFI_DATA_BT, idle_wifi << 16 | bt)
        command(WRITE, DATA_WIFI, read(DATA_WIFI) & 0xFFFF0000 | wifi)
    elif len(sys.argv) != 1:
        sys.exit(__doc__)
    middle = read(IDLE_WIFI_DATA_BT)
    for name, bt, wifi in (("with data", middle & 0xFFFF, read(DATA_WIFI) & 0xFFFF),
                           ("without data", read(IDLE_BT) >> 16, middle >> 16)):
        print(f"{name}: Bluetooth {bt} slots ({bt * 0.625:.1f} ms), "
              f"WiFi {wifi} slots ({wifi * 0.625:.1f} ms)")


if __name__ == "__main__":
    main()
