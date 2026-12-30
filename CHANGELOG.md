# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers are `MAJOR.MINOR` and match the end of the kernel's local version, for example `1.38` for `-legendary-v1.38`.

## [Unreleased]

A second system next to the Debian 11 releases: Debian 13 with Linux 6.18, in [`OrangePiRDA/linux-6.18`](OrangePiRDA/linux-6.18). Its [README](OrangePiRDA/linux-6.18/README.md) lists what works and what does not work yet. Debian 11 with Linux 3.10 has not changed since 1.38.

### Added

- A builder for an SD card image with Debian 13 (trixie). The first start grows the root filesystem to the size of the card and creates new SSH keys.
- Linux 6.18.71 as a series of patches, with its configuration and a build script. The RDA8810PL support comes from [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96): clocks, DMA, SD card, I2C, modem mailbox, WiFi and restart.
- Linux 6.18: USB host support, tested with SR9700 / QF9700 Ethernet adapters.
- Linux 6.18: a driver for the SPI controller. The SPI port of the 40-pin header is `/dev/spidev0.0`, from 98 kHz to 50 MHz.
- Linux 6.18: CPU frequency scaling with 329, 395, 494 and 988 MHz.
- Linux 6.18: the three green LEDs as `green:led2`, `green:led3` and `green:led5`, and the general purpose outputs.
- The layout and the voltage (2.8 V) of the 40-pin header, with a warning about the wrong pinout picture on orangepi.org.
- `tools/regdump.py`, which prints hardware registers for debugging.
- This changelog.

### Changed

- The WiFi driver is adapted to the interfaces of Linux 6.18.
- Debian 13 controls GPIO with `gpiod`. WiringPi, OPi.GPIO and opio do not work with Linux 6.18 yet.

### Fixed

These faults were in the RDA8810PL drivers that the Linux 6.18 port started from, or in its own new USB driver:

- The USB port stayed dead after some starts from power-off, when its 5 V dipped for a moment.
- Writes to the SD card were slow because they were split into pieces of 4 KB. A 12 MB file takes 5 seconds instead of 24.
- After a failed transfer the SD driver could write data to the wrong place.
- TRIM (`fstrim`) caused errors on the SD card.
- The serial console could hang when it was opened again.

## [1.38] - 2026-10-26

### Added

- A driver for SR9700 / QF9700 USB Ethernet adapters, including those that first show up as a virtual CD drive. It is built as a module.
- GitHub Actions that build the release images and the kernel, and publish them for a version tag.

### Changed

- Debian 11 gets its packages from Freexian's Extended LTS repository.

### Fixed

- USB devices that were already plugged in at power-on were not always found. The USB driver now waits up to 1 second for the supply to settle.

## 1.37 and older

See the [version history in the README](README.md#version-history).

[unreleased]: https://github.com/zhgzhg/Legendary-OrangePi-i96/compare/1.38...HEAD
[1.38]: https://github.com/zhgzhg/Legendary-OrangePi-i96/releases/tag/1.38
