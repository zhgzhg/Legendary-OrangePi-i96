# Linux 6.6 and Debian 13 for the Orange Pi i96

A newer system than the 3.10 kernel and Debian 11 of the releases. Work in progress.

| Works | Does not work yet |
|---|---|
| SD card, including TRIM | Bluetooth |
| USB host (SR9700 / QF9700 Ethernet tested) | USB device mode (HID gadget) |
| WiFi as a client | Audio, CPU frequency scaling |
| GPIO, LEDs, I2C driver (I2C not tested) | Camera, NAND |
| SPI on the 40-pin header | WiringPi, OPi.GPIO, opio (use `gpiod`) |
| Serial console, restart | |

The SR9700 is a USB 1.1 chip on a 10 Mbit link: expect about 0.7 MB/s from it, and about 1.4 MB/s from WiFi.

## Contents

- `series`, `patches/`: the patches on top of Linux 6.6.160, in order
  - `rda-mmc-*`: RDA8810PL support by [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96)
  - `i96-*`: USB host, SPI, general purpose outputs, LEDs, and fixes for the SD and serial drivers
- `i96_defconfig`: the kernel configuration
- `build-kernel.sh`: builds the kernel
- `boot/boot.cmd`: the script for the vendor's U-Boot
- `image/`: builds the Debian 13 (trixie) SD card image
- `tools/regdump.py`: prints hardware registers, for debugging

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
