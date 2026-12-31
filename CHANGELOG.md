# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers are `MAJOR.MINOR` and match the end of the kernel's local version, for example `1.38` for `-legendary-v1.38`.
Versions before 1.38 are in the [version history of the README](README.md#version-history).

## [Unreleased]

### Added

- Debian 13 (trixie) with Linux 6.18 as a second system next to Debian 11 with Linux 3.10, in [`OrangePiRDA/linux-6.18`](OrangePiRDA/linux-6.18). Its [README](OrangePiRDA/linux-6.18/README.md) lists what works and what does not work yet.
- Debian 13: a builder for the SD card image. The first start grows the root filesystem to the size of the card and creates new SSH keys.
- Linux 6.18: the kernel 6.18.71 as a series of patches, with its configuration and a build script. The RDA8810PL support comes from [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96): clocks, DMA, SD card, I2C, modem mailbox, WiFi and restart.
- Linux 6.18: a USB host driver, tested with SR9700 / QF9700 Ethernet adapters, a card reader and a webcam. The port runs at full speed (12 Mbit/s), as in the manufacturer's kernel, because the tested board loses packets at high speed (480 Mbit/s). The kernel parameter `rda.high_speed=1` allows high speed.
- Linux 6.18: a driver for the SPI controller. The SPI port of the 40-pin header is `/dev/spidev0.0`, from 98 kHz to 50 MHz.
- Linux 6.18: a Bluetooth driver for the RDA5991g. It starts Bluetooth without a separate program and works with speakers and phones. The image contains what is needed to play sound on a Bluetooth speaker.
- Linux 6.18: CPU frequency scaling with 329, 395, 494 and 988 MHz.
- Linux 6.18: the three green LEDs as `green:led2`, `green:led3` and `green:led5`, and the general purpose outputs.
- Documentation: the layout and the voltage (2.8 V) of the 40-pin header, with a warning about the wrong pinout picture on orangepi.org.
- Documentation: how the crystal, WiFi, Bluetooth and USB were [measured](OrangePiRDA/linux-6.18/tools/MEASURING.md), with the results.
- Tools: `clock_ppm.py`, `radio_watch.py`, `bt_speed.py` and `bt_split.py` for these measurements, and `regdump.py`, which prints hardware registers.
- This changelog.

### Changed

- Debian 13: GPIO is controlled with `gpiod`. WiringPi, OPi.GPIO and opio do not work with Linux 6.18 yet.
- Linux 6.18: the WiFi driver is adapted to the interfaces of this kernel.

### Fixed

- Linux 6.18: all pictures of a USB webcam were damaged, because the USB core cleared the CPU cache of the whole transfer before each packet and so lost the packets that had already arrived. `usb_hcd_unmap_urb_for_dma()` now clears it once per transfer. This fault is in the original Linux 6.18 too.
- Debian 13: SR9700 / QF9700 Ethernet adapters could lose the network for some seconds. They also show up as a virtual CD drive, the kernel asked it every 2 seconds whether the disc had changed, and reset the whole adapter when it did not answer. A udev rule (`60-sr9700-cd.rules`) now switches these questions off.
- Linux 6.18: the USB port stayed dead after some starts from power-off, because its 5 V dipped for a moment and the controller left the host role. The USB driver (`musb/rda.c`) now checks the role 250 ms after each dip and restarts the port if needed.
- Linux 6.18: writes to the SD card were slow, because the SD driver (`rda-mmc`) accepted only one memory page (4 KB) per request. It now accepts up to 128 pages per request and collects them in a buffer of 512 KB instead of 64 KB. A 12 MB file takes 5 seconds instead of 24.
- Linux 6.18: after a failed write, all later data could reach the SD card shifted by 16 bytes, which destroyed the filesystem. The SD driver now resets the controller after each failed transfer.
- Linux 6.18: TRIM (`fstrim`) caused errors on the SD card, because the SD driver did not notice that the card was still busy erasing. The kernel now asks the card itself.
- Linux 6.18: the serial console could hang when it was opened again, because the serial driver (`rda-uart`) did not release its interrupt when the port was closed. It now does.
- Linux 6.18: the serial ports ignored the requested speed, and their flow control did not work. The clock driver now sets the real rate of the UART clocks, and the serial driver calculates the speed from it and leaves the RTS signal alone when other settings change.
- Linux 6.18: WiFi paused for 1.5 seconds every 32 seconds, because it searched for other access points even with a strong signal. The WiFi driver now reports the signal strength correctly, so it searches only while the signal is weaker than -70 dBm.
- Linux 6.18: the board's clock and radio ran 53 ppm slow (4.6 seconds a day), because the calibration of the 26 MHz crystal is missing when the board starts from an SD card. A new driver now sets a fixed trim from the device tree (`rda,trim`), which brings the tested board to about 4 ppm. Other boards may differ a little.

## [1.38] - 2026-10-26

### Added

- A driver for SR9700 / QF9700 USB Ethernet adapters, including those that first show up as a virtual CD drive. It is built as a module.
- GitHub Actions that build the release images and the kernel, and publish them for a version tag.

### Changed

- Debian 11 gets its packages from Freexian's Extended LTS repository.

### Fixed

- USB devices that were already plugged in at power-on were not always found. The USB driver now waits up to 1 second for the supply to settle.

[unreleased]: https://github.com/zhgzhg/Legendary-OrangePi-i96/compare/1.38...HEAD
[1.38]: https://github.com/zhgzhg/Legendary-OrangePi-i96/releases/tag/1.38
