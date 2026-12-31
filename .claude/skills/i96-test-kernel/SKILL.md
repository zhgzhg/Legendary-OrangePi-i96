---
name: i96-test-kernel
description: Build, try out, install and check a Linux 6.18 kernel, driver, device tree or SD card image on the real Orange Pi i96. Use this skill whenever a kernel patch, driver, device tree or image of this project has changed and should be tested, when a new kernel should get onto the board, when the user has flashed a card and wants it checked, and when measuring USB, SR9700, WiFi, Bluetooth or SD card behaviour, even if the user only says "try it" or "does it work now".
---

# Testing a kernel on the Orange Pi i96

Go from the harmless step to the lasting one: build, start from memory, install, check. The board's user should never have to flash a card again because of a kernel that does not start.

The serial console comes first, see the skill `i96-serial-console`. Have its recorder running during every test. Below, `console.py` is that skill's tool, and `scripts/` is the folder in this skill.

## 1. Build

On Linux or in WSL, with the sources on a Linux file system. `/mnt/c` is many times slower and does not tell upper from lower case in file names, which damages the kernel source.

    WORK_DIR=~/i96-build OrangePiRDA/linux-6.18/build-kernel.sh ~/i96-kernel

This builds exactly what the repository contains, so use it for the last test before a commit. While you develop, keep a git tree with one commit for each patch and build it with the same compiler, then export the patches with `git format-patch` into `patches/` and `series`.

**Kernel and modules belong together.** Always take both from the same build. After a build with another compiler or configuration the old modules do not load (`Unknown symbol` in `dmesg`), and that looks like a fault of the driver you are testing.

## 2. Start it from memory

    console.py ramboot KERNEL_DIR/zImage-6.18

KERNEL_DIR is the output of the build. On Windows, `console.py` runs outside WSL because the serial port is there, so copy the output from WSL to a Windows folder first.

Nothing on the card changes. This is enough for everything that is built into the kernel: SD card, USB controller, SPI, console, device tree. For a change in a module, install it.

`--args` adds kernel arguments, which is quicker than building again. For small device tree questions, change the tree that is appended to the image instead of rebuilding.

## 3. Install it

Over the network, because the serial console is too slow for the modules. `scripts/ssh.sh` logs in with the image's default password. Ask the board for its address with `console.py run 'ip -br addr'` and pass it in the environment:

    export I96_HOST=<address>
    bash scripts/install-kernel.sh KERNEL_DIR

It checks all files before it changes anything, replaces kernel and modules together, restarts, and prints the check below. The previous kernel and modules stay on the card. `install-kernel.sh --undo` brings them back. If the new kernel does not start at all: `console.py ramboot` with the old kernel, then `--undo`.

Without a network, build an image with `image/build-image.sh` and ask the user to flash it.

## 4. Check it

    bash scripts/ssh.sh bash -s < scripts/check-board.sh     # or: console.py run - < scripts/check-board.sh
    bash scripts/check-network.sh                            # needs I96_HOST

A good start: `system running`, no failed service, 0 module errors, USB at 12 Mbit/s, nothing under "problems". One `VBUS_ERROR ... retry #1` in the first second is normal when a USB device is plugged in: the driver repeats the step. `modem` messages there mean that USB, WiFi and Bluetooth have no power; restart and look again before you search for a fault in the driver.

Then test what the change could have broken. The board has **one USB port**, so the adapter, the card reader and the webcam are tested one after another, with the user plugging. With the SR9700 unplugged there is only WiFi or the serial console.

The other position of the board's DIP switch gives a network without any adapter: through the micro USB cable, if that comes from a PC. `console.py run 'i96-usb-device start net'`, then `I96_HOST=169.254.96.1`. For `install-kernel.sh`, which restarts the board, first run `systemctl enable i96-usb-device@net`. The USB-A port and everything on it is dead in this position. See "The board as a USB device" in the [README](../../../OrangePiRDA/linux-6.18/README.md#the-board-as-a-usb-device).

| Device | Check | Normal |
|---|---|---|
| SR9700 / QF9700 | `check-network.sh` | no loss, 1 ms, about 500 kB/s through SSH, data unchanged |
| Card reader | read 100 MB twice with `dd ... iflag=direct`, compare the checksums | 0.9 to 1.0 MB/s, no I/O errors |
| Webcam | `scripts/check-webcam.py`, runs on the board | about 6 pictures per second at 320x240 and 15 at 160x120, none damaged. In the dark the camera sends only 2 to 4, so turn on a light first |
| Mouse | `scripts/check-mouse.py`, runs on the board | the clicks as counted by the user, one report every 8 ms while moving |
| Board as a USB device | `i96-usb-device start input net`, then `key f13`, `move 40 0` and `check-network.sh` | the PC gets all of them, 630 kB/s to the board and 310 kB/s from it |
| WiFi | download over `wlan0`, `tools/radio_watch.py` | about 1.4 MB/s; some lost packets are normal for this board |
| USB WiFi adapter | `scripts/check-usb-wifi.sh`, runs on the board; `ap` starts a hotspot, then a phone downloads a file with a new name, and is pinged while its screen is off | 0.5 to 0.8 MB/s, at least 50 of 60 pings, no `VBUS_ERROR`, no `error beacon valid`. A network that a PC finds is no proof of beacons |
| 40-pin header | `scripts/check-gpio.py`, runs on the board, only while **nothing is connected to the header** | 93 pin tests, 0 faults |
| I2S | `i96-overlay load /usr/local/share/i96-overlays/i2s.dts`, then `scripts/check-i2s.py loop` on the board (30 s); `mic` shows the levels of a connected microphone while the user speaks or claps, and does not store the sound | "all right"; a quiet room is at about -74 dB, a clap well above -40 |
| I2C | `scripts/check-oled.py` on the board, with an SSD1306 display; `wait` shows a picture as soon as the display answers, so the user can check the wires | "all right", 6 to 7 pictures per second at 100 kHz |
| Bluetooth headset | `hciconfig` while Bluetooth is on; then ask the user to put it on, record 15 s with `arecord -D bluealsa:PROFILE=sco -f S16_LE -r 8000 -c 1 -d 15 FILE`, play it back with `aplay -D bluealsa:PROFILE=sco FILE`, and delete it | `SCO MTU: 180:8` (180:0 means no microphone); the full 15 s, understandable like a phone call |
| SD card | write and read 12 MB with `sync`, `fstrim -v /` | 5 s, no `mmc` errors |

[`tools/MEASURING.md`](../../../OrangePiRDA/linux-6.18/tools/MEASURING.md) has the methods and the results so far.

To restart the device in the USB port without hands, switch the port's 5 V off and on:

    P=$(echo /sys/bus/usb/devices/usb1/1-0:1.0/*port1); echo 1 > $P/disable; sleep 1.5; echo 0 > $P/disable

Also test a start **from power-off**. The USB supply behaves differently than after a restart, and a fault there showed up only in some of the cold starts. Ask the user for several in one go.

## Before you believe a result

- **Change one thing at a time** and test old and new alternately, several times. The radio and this USB port vary enough to "prove" anything with one run.
- Check that the test tested what you think: the kernel build time in `uname -v`, the USB speed in `/sys/bus/usb/devices/*/speed`, the parameter in `/sys/module`.
- When something fails, first suspect the test itself: mixed modules, a value copied from the console, a setting changed at runtime instead of at the start.
- If a theory about a cause was not confirmed by a test, write "unknown" in the documentation.

## The user's board

- It holds the user's own settings. Do not read saved WiFi passwords, do not record pictures or sound without asking, and leave Bluetooth on or off as the user set it.
- Ask before anything that wipes the card or changes the network that the user works with. A restart is fine during a test the user knows about.
- Addresses, network names, device names and serial numbers stay out of the repository: check a change for them before each commit.
- Record a notable change in `CHANGELOG.md`: the symptom, the cause, and what does what now.
