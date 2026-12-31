# Linux 6.18 and Debian 13 for the Orange Pi i96

A newer system than the 3.10 kernel and Debian 11 of the releases. Work in progress.

| Works | Does not work yet |
|---|---|
| SD card, including TRIM | Camera, NAND |
| USB host at 12 Mbit/s (Ethernet, card reader, webcam and wireless mouse tested) | Audio on the 40-pin header (I2S) |
| The board as a keyboard, mouse, network adapter or serial port of a PC | WiFi as an access point ([the chip cannot do it](#no-wifi-access-point)) |
| WiFi as a client | Bluetooth headset microphones |
| Bluetooth, for example speakers | |
| GPIO on the 40-pin header, with WiringPi, `gpiod` and Python | |
| SPI and I2C on the 40-pin header (I2C only tested without a device) | |
| LEDs, CPU frequency scaling | |
| CAN modules with an MCP2515 (driver only tested without a module) | |
| Swap file with compression in memory (zswap), Docker | |
| Serial console, restart | |

The SR9700 is a USB 1.1 chip on a 10 Mbit link: expect about 0.7 MB/s from it, and about 1.4 MB/s from WiFi.

## Contents

- `series`, `patches/`: the patches on top of Linux 6.18.71, in order
  - `rda-mmc-*`: RDA8810PL support by [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96)
  - `i96-*`: USB host, a fix for webcams, GPIO, SPI, I2C, Bluetooth, general purpose outputs, LEDs, CPU frequency scaling, the crystal trim, loading device tree overlays, fixes for the SD, serial and WiFi drivers, and the WiFi driver's change to 6.18
- `i96_defconfig`: the kernel configuration
- `build-kernel.sh`: builds the kernel
- `boot/boot.cmd`: the script for the vendor's U-Boot
- `image/`: builds the Debian 13 (trixie) SD card image
- `tools/regdump.py`: prints hardware registers, for debugging
- `tools/MEASURING.md`: how the clock, WiFi, Bluetooth, USB, swap and SD card were measured, with the tools for it

## Building

On Debian or Ubuntu, as a normal user and then as root:

    WORK_DIR=~/i96-build ./build-kernel.sh ~/i96-kernel
    sudo WORK_DIR=/var/tmp/i96-image ./image/build-image.sh ~/i96-kernel BASE.img i96-debian13.img

`BASE.img` is any unpacked release image of this project. Only its bootloader and modem firmware are used. The modem firmware must be loaded at boot because it controls the power supply of the USB port.

## Using the image

The first start takes a little longer: it grows the root filesystem to the size of the card and creates new SSH keys. Log in as `root` / `orangepi` or `orangepi` / `orangepi` and **change both passwords**, SSH accepts them.

    sudo nmtui                                              # WiFi
    sudo dpkg-reconfigure tzdata                            # time zone
    echo heartbeat | sudo tee /sys/class/leds/green:led2/trigger

The LEDs are `green:led2`, `green:led3` and `green:led5`, as printed on the board. `cat .../trigger` lists what they can show.

### Bluetooth

The chip is an RDA5991g: Bluetooth 2.1 with EDR. It does not support Bluetooth Low Energy, which most sensors, trackers and newer keyboards and mice need. Tested with a Bluetooth speaker, and with an Android phone that sent a file. Receiving files needs the package `bluez-obexd`, which is not in the image.

Put the other device into pairing mode, then run `bluetoothctl` and enter these commands. Use the address that the scan shows, and stay in the same session:

    scan bredr
    pair 11:22:33:44:55:66
    trust 11:22:33:44:55:66
    connect 11:22:33:44:55:66

A connected speaker is the ALSA device `bluealsa`:

    mpg123 -a bluealsa song.mp3
    aplay -D bluealsa sound.wav
    bluealsa-cli list-pcms                                  # then: bluealsa-cli volume PCM 80

WiFi and Bluetooth share one radio and take turns. WiFi keeps its full speed while a Bluetooth device is connected but silent, and reaches about 60 kB/s while music plays. When WiFi data arrives in bursts, the music can pause for 0.2 to 0.6 seconds. Internet radio over WiFi does this every few seconds, over USB Ethernet it does not.

The driver's register values are RDA's, as published in [well0nez/RDA5991g_patchram](https://github.com/well0nez/RDA5991g_patchram), except for the division of the radio time.

### No WiFi access point

The board cannot be a WiFi access point (hotspot), with any kernel. The firmware in the ROM of its RDA5991G chip calls itself `Compiled for mode: BSS/IBSS STA`: it can join a network, but it has no code that lets another device join. The chip confirms all settings for an access point and then sends nothing.

The WiFi driver therefore offers only the client mode, and `nmcli dev wifi hotspot` answers `Device 'wlan0' supports neither AP nor Ad-Hoc mode`. For a hotspot you need a USB WiFi adapter whose driver supports it. This kernel does not contain such drivers yet.

### USB

The USB port runs at full speed (12 Mbit/s), so a USB stick or card reader reaches about 1 MB/s. At high speed (480 Mbit/s) the tested board loses packets: a card reader was faster, but it hung for seconds at a time and returned read errors. The manufacturer's 3.10 kernel limits the port in the same way. The [measurements](tools/MEASURING.md#usb) show more.

To try high speed until the next restart, as root:

    echo 1 > /sys/module/rda/parameters/high_speed
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/unbind
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/bind

To keep it, add `rda.high_speed=1` to the kernel parameters in `boot.cmd`. **Do not write important data at high speed.**

Webcams work with small pictures. The tested one offers 320x240 at 5 pictures per second and 160x120 at 20. High speed does not help it: it sends 1600 bytes at once, and the USB controller has room for 1024.

    v4l2-ctl --list-formats-ext                             # what the camera offers (package v4l-utils)

### The board as a USB device

The board can be a keyboard and mouse, a network adapter or a serial port of a PC, over the micro USB cable that also supplies it. It has only one USB controller, and a block of eight switches connects that either to the USB-A port or to the micro USB connector:

```text
                [ USB-A port ]
       ON
       1   2   3   4   5   6   7   8
       off off off off ON  ON  ON  ON     the USB-A port works
       ON  ON  ON  ON  off off off off    the micro USB connector works
                [ 40-pin header ]
```

`ON` is the side of the USB-A port. **Move the switches only while the board has no power**, and use a cable that carries data. The kernel finds out at the start which position it is and prints `host mode` or `device mode` (`dmesg | grep musb`). In the second position, nothing works on the USB-A port, and its 5 V are off.

Then, as root on the board:

    i96-usb-device start input          # keyboard and mouse
    i96-usb-device type 'Hello\n'       # as on a US keyboard
    i96-usb-device key ctrl+alt+t
    i96-usb-device move 100 -50         # to the right and up
    i96-usb-device click
    i96-usb-device start net            # network adapter: ssh root@169.254.96.1 on the PC
    i96-usb-device start serial         # /dev/ttyGS0 here, a new COM port or /dev/ttyACM0 on the PC
    i96-usb-device stop

Two of them work at the same time: `i96-usb-device start input net`. To start them with the board: `systemctl enable --now i96-usb-device@net`, or `i96-usb-device@input-net` for two.

Windows 11 needs no drivers for any of them. For the network, the PC takes an address in 169.254.0.0/16 by itself, which can last a minute. On Linux, set the connection to "link-local only". Programs of your own can write reports to `/dev/hidg0` (keyboard, 8 bytes) and `/dev/hidg1` (mouse, 4 bytes).

The connection runs at full speed (12 Mbit/s): the network reaches about 0.6 MB/s to the board and 0.3 MB/s from it. High speed (480 Mbit/s) worked on this connector without errors in a short test with one PC, unlike on the USB-A port, and reached 1.0 and 1.6 MB/s. To use it, add `rda.high_speed=1` to the kernel parameters in `boot.cmd`, and remove it before you move the switches back.

**Known problem:** `i96-usb-device start net` can fail with `Device or resource busy` after the USB driver was detached and attached again (`unbind` and `bind`) while the board was running. `dmesg` then shows `kobject_add_internal failed for usb0 (error: -2 parent: net)`. The kernel's USB network code leaves the folder `net` of the earlier network adapter behind, and the new one collides with it. The keyboard and mouse still start. Restart the board to use the network again. Starting and stopping with `i96-usb-device` does not cause this.

If a self-powered USB hub feeds 5 V back into the USB-A port, the kernel takes that for the other switch position. Add `rda.mode=host` to the kernel parameters in `boot.cmd` then.

### CPU speed

The CPU runs at 329, 395, 494 or 988 MHz and changes the speed by itself, depending on the load. To keep it at the highest speed until the next restart:

    echo performance | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor

`ondemand` is the default, `powersave` keeps the lowest speed.

### Clock

The board's clock and its radio depend on a 26 MHz crystal, which ran 53 ppm slow on the tested board. The device tree corrects this with `rda,trim`, from 0 to 127; a higher value is faster. To try another value until the next restart:

    echo 120 | sudo tee /sys/devices/platform/modem@10000000/11a0c000.crystal/trim

### The 40-pin header

The main README has [a diagram of the header](../../README.md#40-pin-header) with all pin numbers and what to take care of. The signals are 2.8 V. SPI, both I2C ports, the serial console and the serial port of the Bluetooth chip are switched on. The other pins, 3, 9, 16, 18, 20 and 22 to 34, are free for GPIO and start as inputs.

### GPIO

[WiringOP-i96](https://github.com/zhgzhg/WiringOP-i96), the WiringPi for this board, is installed. This table shows all pins with their numbers:

    gpio readall

`gpio -1` takes the pin numbers of the header, `gpio -g` the GPIO numbers, and `gpio` alone those of WiringPi:

    gpio -1 mode 25 out
    gpio -1 write 25 1

With `gpiod`, the pins are called `PIN_3` to `PIN_34`:

    gpioget PIN_26
    gpioset PIN_25=1                                        # until Ctrl+C
    gpiomon PIN_26 PIN_27

The files in `/sys/class/gpio` have the same numbers as with the 3.10 kernel, so scripts and programs such as `opio` work as before. The Python library [OPi.GPIO](https://github.com/Farnsworth9qc/OPi.GPIO) is installed. It takes the pin numbers of the header:

    from OPi import GPIO
    import orangepi.i96
    GPIO.setmode(orangepi.i96.BOARD)
    GPIO.setup(25, GPIO.OUT)
    GPIO.output(25, 1)

Users in the group `gpio` can use `gpiod`, OPi.GPIO and these files without `sudo`.

- Only pins 26 and 27 have interrupts. WiringPi reads the others every millisecond instead.
- Linux does not hand out pins that SPI, I2C or a serial port uses. WiringPi takes such a pin anyway when a program calls `pinMode()`, and the device then does not work until the next start.

### I2C

| Device | SCL | SDA |
|---|---|---|
| `/dev/i2c-1` | pin 15 | pin 17 |
| `/dev/i2c-2` | pin 19 | pin 21 |

`/dev/i2c-0` is the WiFi chip, leave it alone. Users in the group `i2c` can use the ports. `i2cdetect -y 1` lists the devices.

### SPI

The SPI port of the 40-pin header is `/dev/spidev0.0`. Users in the group `spi` can use it. All four modes work, from 98 kHz to 50 MHz, with 8 bits per word.

| Pin | 8 | 10 | 12 | 14 |
|---|---|---|---|---|
| 96Boards name | SPI0_SCLK | SPI0_DIN (MISO) | SPI0_CS | SPI0_DOUT (MOSI) |
| GPIO | A2 | A4 | A6 | A3 |

### Device tree overlays

Linux only finds a chip on the 40-pin header, such as a CAN controller, when a device tree overlay describes it. `i96-overlay` loads overlays, as source text (`.dts`) or compiled (`.dtbo`):

    sudo i96-overlay load my-chip.dts                       # until the next start
    sudo i96-overlay list
    sudo i96-overlay unload my-chip

All files in `/etc/i96-overlays` are loaded at each start. `/usr/local/share/i96-overlays` has an example.

### CAN

The example `mcp2515.dts` is for a module with an MCP2515:

| Module | SCK | SO | CS | SI | INT |
|---|---|---|---|---|---|
| Pin | 8 | 10 | 12 | 14 | 26 |

The signals of the board are 2.8 V, and it must never get more. A module for 5 V needs level shifters. Set `clock-frequency` in the file to the crystal of the module, which is often 8 MHz instead of 16. Then:

    sudo cp /usr/local/share/i96-overlays/mcp2515.dts /etc/i96-overlays/
    sudo i96-overlay load /etc/i96-overlays/mcp2515.dts
    sudo ip link set can0 up type can bitrate 500000
    candump can0

`/dev/spidev0.0` is gone while the overlay is loaded.

### Swap

The first start creates `/swapfile` with a quarter of the free space, 512 MB at most. The kernel compresses swapped memory and keeps it in RAM (zswap, up to 20 % of the RAM). Only when that is full does it write to the SD card. To do without the swap file:

    sudo systemctl disable --now swapfile
    sudo rm /swapfile

[The measurements](tools/MEASURING.md#swap) show why these settings were chosen.

### Docker

    sudo apt install --no-install-recommends docker.io docker-cli iptables
    sudo docker run --rm busybox uname -m

Docker needs no other settings. Limits for memory and CPU work, but a container cannot be tied to certain CPUs (`--cpuset-cpus`), because the board has only one. It needs patience: on the tested board the installation took 10 minutes, and starting a container 35 to 75 seconds. Programs waited for the SD card about two thirds of that time, because [this card is slow with small writes](tools/MEASURING.md#sd-card).

### The 3.10 kernel

The image cannot start the 3.10 kernel, because Debian 13's systemd needs a newer one. On a card with Debian 11 that holds both kernels, `boot/boot.cmd` starts 3.10 if the boot partition contains a file named `boot-3.10`.
