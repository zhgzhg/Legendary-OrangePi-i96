# Linux 6.18 and Debian 13 for the Orange Pi i96

A newer system than the 3.10 kernel and Debian 11 of the releases. Work in progress.

| Works | Does not work yet |
|---|---|
| SD card, including TRIM | USB device mode (HID gadget) |
| USB host at 12 Mbit/s (Ethernet, card reader and webcam tested) | Audio on the 40-pin header (I2S) |
| WiFi as a client | WiFi as an access point (not tested) |
| Bluetooth, for example speakers | Bluetooth headset microphones |
| GPIO, LEDs, I2C driver (I2C not tested) | Camera, NAND |
| SPI on the 40-pin header | WiringPi, OPi.GPIO, opio (use `gpiod`) |
| CPU frequency scaling | |
| Serial console, restart | |

The SR9700 is a USB 1.1 chip on a 10 Mbit link: expect about 0.7 MB/s from it, and about 1.4 MB/s from WiFi.

## Contents

- `series`, `patches/`: the patches on top of Linux 6.18.71, in order
  - `rda-mmc-*`: RDA8810PL support by [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96)
  - `i96-*`: USB host, a fix for webcams, SPI, Bluetooth, general purpose outputs, LEDs, CPU frequency scaling, the crystal trim, fixes for the SD, serial and WiFi drivers, and the WiFi driver's change to 6.18
- `i96_defconfig`: the kernel configuration
- `build-kernel.sh`: builds the kernel
- `boot/boot.cmd`: the script for the vendor's U-Boot
- `image/`: builds the Debian 13 (trixie) SD card image
- `tools/regdump.py`: prints hardware registers, for debugging
- `tools/MEASURING.md`: how the clock, WiFi, Bluetooth and USB were measured, with the tools for it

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

### USB

The USB port runs at full speed (12 Mbit/s), so a USB stick or card reader reaches about 1 MB/s. At high speed (480 Mbit/s) the tested board loses packets: a card reader was faster, but it hung for seconds at a time and returned read errors. The manufacturer's 3.10 kernel limits the port in the same way. The [measurements](tools/MEASURING.md#usb) show more.

To try high speed until the next restart, as root:

    echo 1 > /sys/module/rda/parameters/high_speed
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/unbind
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/bind

To keep it, add `rda.high_speed=1` to the kernel parameters in `boot.cmd`. **Do not write important data at high speed.**

Webcams work with small pictures. The tested one offers 320x240 at 5 pictures per second and 160x120 at 20. High speed does not help it: it sends 1600 bytes at once, and the USB controller has room for 1024.

    v4l2-ctl --list-formats-ext                             # what the camera offers (package v4l-utils)

### CPU speed

The CPU runs at 329, 395, 494 or 988 MHz and changes the speed by itself, depending on the load. To keep it at the highest speed until the next restart:

    echo performance | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor

`ondemand` is the default, `powersave` keeps the lowest speed.

### Clock

The board's clock and its radio depend on a 26 MHz crystal, which ran 53 ppm slow on the tested board. The device tree corrects this with `rda,trim`, from 0 to 127; a higher value is faster. To try another value until the next restart:

    echo 120 | sudo tee /sys/devices/platform/modem@10000000/11a0c000.crystal/trim

### SPI

The SPI port of the 40-pin header is `/dev/spidev0.0`. Users in the group `spi` can use it. All four modes work, from 98 kHz to 50 MHz, with 8 bits per word.

| Pin | 8 | 10 | 12 | 14 |
|---|---|---|---|---|
| 96Boards name | SPI0_SCLK | SPI0_DIN (MISO) | SPI0_CS | SPI0_DOUT (MOSI) |
| GPIO | A2 | A4 | A6 | A3 |

Pins 1 and 2 are at the end next to the micro USB port. The even pins are in the row along the edge of the board:

      board edge
     2  4  6  8 10 12 14 ... 36 38 40
     1  3  5  7  9 11 13 ... 35 37 39
    micro USB end           USB-A end

**Do not use the pinout picture on orangepi.org's i96 page** (`Rectangle 741.png`). It shows the header of an Orange Pi with an Allwinner H3 chip: 3.3 V on pin 1, 5 V on pins 2 and 4, ground on pin 14. On the i96, pins 1 and 2 are ground, pin 4 is the power button, pin 14 is a signal, and the 5 V are on pin 37.

Pins 8, 10, 12 and 14 cannot be used as GPIO at the same time. For that, set `status = "disabled"` for `&spi2` in the device tree and build the kernel again.

**The signals of the 40-pin header are 2.8 V, not 1.8 V as in the 96Boards standard.** Pin 35, the "+1.8V" pin of the standard, is connected to the same supply and measured 2.89 V. Use a level shifter for 1.8 V, 3.3 V and 5 V devices unless their datasheet allows 2.8 V signals and they never send more than 2.8 V to the board.

### The 3.10 kernel

The image cannot start the 3.10 kernel, because Debian 13's systemd needs a newer one. On a card with Debian 11 that holds both kernels, `boot/boot.cmd` starts 3.10 if the boot partition contains a file named `boot-3.10`.
