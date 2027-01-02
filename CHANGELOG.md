# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers are `MAJOR.MINOR` and match the end of the kernel's local version, for example `1.38` for `-legendary-v1.38`.
Versions up to 1.37 were released by the original author in [TheRemote/Legendary-OrangePi-i96](https://github.com/TheRemote/Legendary-OrangePi-i96).

## [Unreleased]

### Added

- Debian 13 (trixie) with Linux 6.18 as a second system next to Debian 11 with Linux 3.10, in [`OrangePiRDA/linux-6.18`](OrangePiRDA/linux-6.18). Its [README](OrangePiRDA/linux-6.18/README.md) lists what works and what does not work yet.
- Debian 13: a builder for the SD card image. The first start grows the root filesystem to the size of the card and creates new SSH keys.
- Linux 6.18: the kernel 6.18.71 as a series of patches, with its configuration and a build script. The RDA8810PL support comes from [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96): clocks, DMA, SD card, I2C, modem mailbox, WiFi and restart.
- Linux 6.18: a USB host driver, tested with SR9700 / QF9700 Ethernet adapters, a card reader, a webcam and a wireless mouse. The port runs at full speed (12 Mbit/s), as in the manufacturer's kernel, because the tested board loses packets at high speed (480 Mbit/s). The kernel parameter `rda.high_speed=1` allows high speed.
- Linux 6.18: USB device mode. The board can be a keyboard and mouse, a network adapter or a serial port of a PC, over the micro USB cable that also supplies it. The command `i96-usb-device` starts them and sends keys and mouse movements. Eight switches on the board choose between this and the USB-A port, and the USB driver finds out their position at the start. The README [shows](OrangePiRDA/linux-6.18/README.md#the-board-as-a-usb-device) how to set them, and describes a known problem: the network adapter can fail to start after the USB driver was detached and attached again, until the next restart.
- Linux 6.18: drivers for USB WiFi adapters with chips from Atheros, MediaTek, Ralink, Realtek and ZyDAS, and their firmware in the image. With such an adapter the board can also be a WiFi hotspot. Four adapters were tested, see the [README](OrangePiRDA/linux-6.18/README.md#usb-wifi-adapters), which also lists the known problems.
- Linux 6.18: the built-in WiFi can be an access point, open or with WPA2, for up to 7 devices. The firmware in the RDA5991G chip has no such mode, so the WiFi driver (`rdaw80211`) loads its own code into the chip. `nmcli dev wifi hotspot` starts it, see the [README](OrangePiRDA/linux-6.18/README.md#wifi-access-point) for what to expect. A new setting for NetworkManager (`50-i96-wifi.conf`) switches off the protection of management frames, which the chip cannot do.
- Debian 13: the first setup works with a phone, without a cable. While no WiFi network is saved, the board opens the network `i96-setup-XXXX` with a web page that asks for your WiFi and a new password for the board. `sudo systemctl disable --now i96-initial-setup-ap` switches it off for good, see the [README](OrangePiRDA/linux-6.18/README.md#initial-setup-with-a-phone).
- Debian 13: the board answers to the name `orangepii96.local` in the local network (`avahi-daemon`).
- Linux 6.18: a driver for the SPI controller. The SPI port of the 40-pin header is `/dev/spidev0.0`, from 98 kHz to 50 MHz.
- Linux 6.18: a Bluetooth driver for the RDA5991g. It starts Bluetooth without a separate program and works with speakers, phones and headsets. The image contains what is needed to play sound on them and to record from the microphone of a headset, with the quality of a phone call (CVSD, 8 kHz).
- Linux 6.18: CPU frequency scaling with 329, 395, 494 and 988 MHz.
- Linux 6.18: GPIO on the 40-pin header. The pins switch to GPIO when a program asks for them, except for those that SPI, I2C or a serial port uses. They are called `PIN_3` to `PIN_34`, and the numbers in `/sys/class/gpio` are those of the 3.10 kernel.
- Linux 6.18: the two I2C ports of the 40-pin header, as `/dev/i2c-1` (pins 15 and 17) and `/dev/i2c-2` (pins 19 and 21). Both tested with an SSD1306 display.
- Linux 6.18: sound over I2S on the 40-pin header (pins 16, 18, 20 and 22), for a DAC, an amplifier or a microphone, with an example overlay. Rates from 8 to 96 kHz with 16 bits, playing and recording at the same time. Tested with a microphone and with a MAX98357A amplifier. The [README](OrangePiRDA/linux-6.18/README.md#sound-over-i2s) shows the wiring.
- Linux 6.18: drivers for the camera connector (J14) and for cameras with a GC2035, with example overlays for the GC2035 and the OV2640. The camera port is off until one of them is loaded. The drivers replace the manufacturer's drivers for 3.10, which use an interface that Linux no longer has. No camera was at hand, so they were only tested with pictures that a program made on the pins of the processor. The [README](OrangePiRDA/linux-6.18/README.md#camera) tells what to check before you connect one.
- Linux 6.18: device tree overlays, which describe a chip on the 40-pin header without building the kernel again. The command `i96-overlay` loads and unloads them, and those in `/etc/i96-overlays` are loaded at each start.
- Linux 6.18: CAN, with drivers for the MCP2515, MCP2518FD and USB adapters (`gs_usb`, `slcan`), and an example overlay for a module with an MCP2515. Only tested without a module so far.
- Linux 6.18: the kernel options that Docker needs, except `CPUSETS`, which needs more than one CPU. Docker 26 from Debian 13 runs containers with networking, published ports and limits for memory and CPU.
- Linux 6.18: WireGuard, also for all traffic of the board (`AllowedIPs = 0.0.0.0/0`), which needs connection marks (`NF_CONNTRACK_MARK`) in the kernel for `wg-quick`. NetworkManager imports the configuration file of a VPN, and the image contains `wg` and `wg-quick`. Only tested with both ends of the tunnel on the board so far.
- Debian 13: a swap file of up to 512 MB, created at the first start. The kernel compresses swapped memory in RAM first (zswap), and writes to the SD card only when that is full. In a test with 210 MB in use, the board kept working and wrote nothing to the card; without zswap it wrote 80 MB and stopped answering.
- Debian 13: the logs stay in RAM while the board runs, as in Armbian. The service `i96-log-in-ram` copies `/var/log` and the systemd log to the SD card at a restart or shutdown, once a day, and when `/var/log` is 75 % full. Before, the log could keep a slow SD card so busy that NetworkManager did not answer for up to 24 seconds. After a loss of power the logs since the last copy are missing; the README [shows](OrangePiRDA/linux-6.18/README.md#system-log) how to write them to the card all the time.
- Debian 13: WiringPi and its `gpio` command, from [zhgzhg/WiringOP-i96](https://github.com/zhgzhg/WiringOP-i96). It now works with both kernels and with all 30 GPIO pins, including interrupts, software PWM, SPI and I2C. The LEDs have numbers too: wPi 32, 33 and 35.
- Debian 13: the Python library OPi.GPIO, from [Farnsworth9qc/OPi.GPIO](https://github.com/Farnsworth9qc/OPi.GPIO), and access to the GPIO pins for users in the group `gpio`.
- Linux 6.18: the temperature of the chip, the voltage of the 5 V input and the battery voltage, for `sensors` and `htop`. The values come from the modem firmware. The temperature has steps of 2.6 °C. The sensor shows 15 °C too little, which was measured with a thermal camera on one board, and the driver corrects that.
- Linux 6.18: protection against overheating. Above 75 °C the CPU gets slower step by step, until the chip has cooled down to 70 °C.
- Linux 6.18: the kernel counts how much each program reads and writes, so the I/O page of `htop` shows it. It can also count how long a program waits for the disk, which is off: `sysctl kernel.task_delayacct=1` switches it on.
- Linux 6.18: the CPU frequency in `/proc/cpuinfo`. `htop` needs it, because it often finds the other way to read the frequency too slow on this CPU and then showed "N/A".
- Debian 13: `htop`, which also shows the CPU's frequency and temperature, and `sensors` (`lm-sensors`).
- Linux 6.18: the three green LEDs as `green:led2`, `green:led3` and `green:led5`, and the general purpose outputs.
- Documentation: a [diagram of the 40-pin header](README.md#40-pin-header) with all pin numbers, the voltage (2.8 V), the pins that need care and the numbers of the LEDs, and a warning about the wrong pinout picture on orangepi.org.
- Documentation: where the [bootloader](OrangePiRDA/linux-6.18/README.md#bootloader) sits on the SD card, what happens at a start, and why it stays at U-Boot 2012.04.
- Documentation: how the crystal, WiFi, Bluetooth, USB, I2S, the camera port, swap and the SD card were [measured](OrangePiRDA/linux-6.18/tools/MEASURING.md), with the results.
- Tools: `clock_ppm.py`, `radio_watch.py`, `bt_speed.py`, `bt_split.py` and `sd_writes.py` for these measurements, and `regdump.py`, which prints hardware registers.
- Tools: `camera-test`, which tests the camera drivers without a camera: the board sends pictures on its own camera pins and checks what arrives.
- Tools: two skills for AI coding agents such as Claude Code, in [`.claude/skills`](.claude/skills). `i96-serial-console` runs commands, copies files and starts test kernels over the serial console, and corrects the characters that the console loses. `i96-test-kernel` installs a kernel over the network and checks it. Their scripts also work without an agent.
- This changelog.

### Changed

- Linux 6.18: the WiFi driver is adapted to the interfaces of this kernel.
- Linux 6.18: programs can use all 256 MB of the RAM. Before, the last 20 MB were left out, because the manufacturer's kernel reserves them for the camera and the video decoder. `free` now shows 241 MB in total instead of 221 MB. The camera drivers take this memory only while they record.
- Documentation: the main README is written in Markdown instead of HTML, so it can also be read as plain text.

### Fixed

- Linux 6.18: all pictures of a USB webcam were damaged, because the USB core cleared the CPU cache of the whole transfer before each packet and so lost the packets that had already arrived. `usb_hcd_unmap_urb_for_dma()` now clears it once per transfer. This fault is in the original Linux 6.18 too.
- Linux 6.18: in USB device mode, data from the PC could get lost while the board was busy, because the kernel emptied the receive buffer of the USB controller (`musb`) each time a program was ready for more. It now delivers what is in the buffer. This fault is in the original Linux 6.18 too, and the two patches come from the kernel developers' `linux-next` tree.
- Linux 6.18: USB devices with many endpoints lost packets, and WiFi adapters with a MediaTek MT7601U hung within seconds. The USB controller has only 4 endpoints in each direction, cannot be told the packet counter (data toggle) of a device's endpoint, and went on with the counter of the endpoint before. The USB driver (`musb`) now counts the packets itself, and corrects the counter when an endpoint changes over.
- Linux 6.18: switching the USB port off and on through `/sys/bus/usb/devices/*/*port1/disable` left the port dead or reset the device in use. The USB driver (`musb/rda.c`) now switches the 5 V of the port off and on, which also restarts an adapter that hangs.
- Linux 6.18: the USB port stayed dead after the error `Babble`, because the controller left the host role. The USB driver now checks the role after this error too, and restarts the port.
- Linux 6.18: WiFi adapters with an Atheros AR9271 or AR7010 were refused (`endpoint numbers are not the expected ones`), because the driver (`ath9k_htc`) did not expect the endpoint type that they have at 12 Mbit/s. It now accepts it. This fault is in the original Linux 6.18 too.
- Linux 6.18: a hotspot with a Realtek RTL8812AU sent no beacons (`error beacon valid`), so sleeping phones lost data, because the chip does not accept them the usual way at 12 Mbit/s. The driver (`rtw88`) now writes them into the chip's memory through registers, as Realtek's own driver does. This fault is in the original Linux 6.18 too.
- Debian 13: SR9700 / QF9700 Ethernet adapters could lose the network for some seconds. They also show up as a virtual CD drive, the kernel asked it every 2 seconds whether the disc had changed, and reset the whole adapter when it did not answer. A udev rule (`60-sr9700-cd.rules`) now switches these questions off.
- Linux 6.18: the USB port stayed dead after some starts from power-off, because its 5 V dipped for a moment and the controller left the host role. The USB driver (`musb/rda.c`) now checks the role 250 ms after each dip and restarts the port if needed.
- Linux 6.18: after the 5 V of the USB port had been too low for about 12 seconds, for example with a weak supply or a bad cable, the port stayed dead even when the voltage was right again, because the USB driver gave up after 6 attempts (`VBUS keeps failing, port is off`). The driver (`musb/rda.c`) now pauses for 30 seconds and tries again, for as long as it takes.
- Linux 6.18: when the 5 V of the USB port failed, Linux still listed the device and went on talking to it. Switching the port off and on then took a minute. The USB driver now reports the device as gone.
- Linux 6.18: `i2cdetect` found no devices and took 11 seconds, because the I2C driver (`i2c-rda`) refused messages without data and waited 100 ms for each address without a device. It now sends such messages and reports a missing device at once.
- Linux 6.18: writes to the SD card were slow, because the SD driver (`rda-mmc`) accepted only one memory page (4 KB) per request. It now accepts up to 128 pages per request and collects them in a buffer of 512 KB instead of 64 KB. A 12 MB file takes 5 seconds instead of 24.
- Linux 6.18: after a failed write, all later data could reach the SD card shifted by 16 bytes, which destroyed the filesystem. The SD driver now resets the controller after each failed transfer.
- Linux 6.18: TRIM (`fstrim`) caused errors on the SD card, because the SD driver did not notice that the card was still busy erasing. The kernel now asks the card itself.
- Linux 6.18: the serial console could hang when it was opened again, because the serial driver (`rda-uart`) did not release its interrupt when the port was closed. It now does.
- Linux 6.18: the serial ports ignored the requested speed, and their flow control did not work. The clock driver now sets the real rate of the UART clocks, and the serial driver calculates the speed from it and leaves the RTS signal alone when other settings change.
- Linux 6.18: WiFi paused for 1.5 seconds every 32 seconds, because it searched for other access points even with a strong signal. The WiFi driver now reports the signal strength correctly, so it searches only while the signal is weaker than -70 dBm.
- Linux 6.18: a program that was killed while it waited for the WiFi chip could stop all commands to the chip until the next restart (`command was not sent in time`). The WiFi driver counted such a command down twice. It no longer counts, and a command no longer waits behind up to 1792 data packets either.
- Linux 6.18: WiFi with WPA2 could fail until the next restart, when the chip started in a moment in which NetworkManager used a random MAC address. The WiFi driver now compares the addresses of the chip and of Linux before each connection.
- Linux 6.18: the built-in WiFi could be missing until the next restart (`failed to start up chip`) when its chip started while NetworkManager was already running. The WiFi driver showed `wlan0` before the chip was ready, and the first commands of NetworkManager disturbed its start. It now shows `wlan0` only afterwards.
- Linux 6.18: detaching the WiFi driver while the board was running could hang for ever, because the driver released a lock of the network code that belonged to another program. It now takes the lock itself.
- Linux 6.18: the WiFi driver offered AES-CMAC, which the chip cannot do.
- Debian 13: the country for WiFi could not be set, because the kernel starts before it can read the rules (`regulatory.db`) from the SD card, and rejects the signature of Debian's copy. The image now uses the copy signed by the kernel developers, and a udev rule (`60-wifi-country.rules`) loads it when a WiFi adapter appears and sets the country from `/etc/wifi-country`.
- Linux 6.18: pins 24 and 28 to 34 of the 40-pin header always stayed at 0 V, because their supply V_LCD was off. The modem driver (`rda-mdsys`) now switches it on at the start, as the 3.10 kernel does.
- Documentation: the command that clears Docker's data deleted nothing, because the shell of a normal user cannot read `/var/lib/docker` and so does not expand the `*`. The README now deletes as root and stops Docker first.
- Linux 6.18: a program could wait for ever for an interrupt of a GPIO that has none, because the GPIO driver (`gpio-rda`) accepted all 32 lines of a bank. It now accepts only the 8 lines that have one, pins 26 and 27 among the free ones.
- Linux 6.18: whenever the kernel changed the direction of a GPIO, the outputs that WiringPi or the bootloader had set in the same bank became inputs again. For example, `wiringPiISR()` switched off outputs. The GPIO driver (`gpio-rda`) wrote the direction of all 32 lines from its own copy. It now changes only the line in question.
- Linux 6.18: the free pins 3 and 9 of the 40-pin header could be outputs at 0 V, because the bootloader (`mux_config`) leaves them so. The GPIO driver now makes them inputs at the start (`rda,start-as-input` in the device tree).
- Linux 6.18: the board's clock and radio ran 53 ppm slow (4.6 seconds a day), because the calibration of the 26 MHz crystal is missing when the board starts from an SD card. A new driver now sets a fixed trim from the device tree (`rda,trim`), which brings the tested board to about 4 ppm. Other boards may differ a little.

## [1.38] - 2026-10-26

### Added

- A driver for SR9700 / QF9700 USB Ethernet adapters, including those that first show up as a virtual CD drive (`0fe6:9702`). It is built as a module.
- GitHub Actions that build the release images and the kernel, and publish them for a version tag.

### Changed

- Debian 11 gets its packages from Freexian's Extended LTS repository.

### Fixed

- USB devices that were already plugged in at power-on were not always found (`VBUS_ERROR` in `dmesg`), because the USB driver waited only 1 to 10 ms for the 5 V of the port, which needs about 200 ms with a device attached. The driver now waits up to 1 second.

## [1.37] - 2023-03-22

### Changed

- The packages of the image are updated.

### Fixed

- USB serial adapters with a CH340 or CH341 chip sometimes could not send data. The driver `ch341` is replaced with a corrected version. Thanks to Nyanna ([PR #6](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/6)).

## [1.36] - 2022-10-24

### Added

- More kernel parameters that Docker needs.

### Fixed

- The kernel parameter for USB audio is corrected.

## [1.35] - 2022-10-23

### Added

- Kernel modules for thin provisioning and network bridges.

## [1.34] - 2022-10-14

### Added

- Kernel modules for USB audio devices and USB Ethernet adapters.

## [1.33] - 2022-10-13

### Changed

- More improvements of spidev and of the CAN module. Thanks to MZA.

## [1.32] - 2022-10-12

### Added

- The service `gpio_fixup` is back.

## [1.31] - 2022-10-12

### Added

- A driver for USB Bluetooth adapters.

## [1.30] - 2022-10-12

### Added

- CAN modules on the native SPI port work without building the kernel again. Thanks to MZA ([OrangePi-I96-Work](https://github.com/MehdiZAABAR/OrangePi-I96-Work/)).
- The image builder needs the package `libarchive-tools`.

### Removed

- `gpio_fixup.sh`, because the board configuration is corrected.

## [1.29] - 2022-09-28

### Changed

- The lower limit of the transmit power curve is adjusted, which makes WiFi more stable. For more messages from the WiFi driver, use `echo 4 > /sys/kernel/debug/rdawfmac/mmc*/dbglevel` (5 shows the most).

## [1.28] - 2022-09-27

### Fixed

- Some regulatory settings of WiFi are restored, such as the country code `99`, which has a special meaning in the `cfg80211` driver.

## [1.27] - 2022-09-27

### Fixed

- The transmit power of WiFi can be set from 10 to 20 dBm, with `iwconfig wlan0 txpower 20` or `iw dev wlan0 set txpower fixed 2000`.

## [1.26] - 2022-09-27

### Added

- Support for CAN modules with an MCP251x. Thanks to MZA ([OrangePi-I96-Work](https://github.com/MehdiZAABAR/OrangePi-I96-Work/)).
- The package `can-utils`.

## [1.25] - 2022-09-26

### Changed

- The WiFi driver is cleaned up further.

### Removed

- Outdated default options of SSH.

## [1.24] - 2022-09-25

### Changed

- Some regulatory settings that were hardcoded in the WiFi drivers are switched off.

## [1.23] - 2022-09-25

### Fixed

- Many error messages in `dmesg` about WiFi, `rda-mmc` and others no longer appear.

## [1.22] - 2022-09-25

### Added

- The packages `wireless-tools`, `lshw`, `libnl-3-dev` and `libnl-genl-3-dev`, and `haveged`, which supplies enough entropy for random numbers.

### Changed

- The WiFi fixes are in the source code of the driver instead of a binary driver.
- The image builder is divided into more functions and uses its cache better when it builds again.

## [1.21] - 2022-09-24

### Fixed

- The error "unrecognized mount option 'hidepid=invisible' or missing value" no longer appears.

## [1.20] - 2022-09-24

### Changed

- The board starts about 10 seconds faster, because the timeout of `rda-backlight` is shorter.
- `distributions.sh` of the image builder is divided into functions.

### Fixed

- The SD card driver supports the high-speed mode correctly. `sudo cat /sys/kernel/debug/mmc0/ios` shows the mode in use.
- TRIM (`fstrim`) works.

## [1.19] - 2022-09-23

### Added

- The library OPi.GPIO, which supports devices such as the Waveshare e-paper display. Thanks to Michael ([OPi.GPIO fork](https://github.com/Farnsworth9qc/OPi.GPIO)).

### Changed

- The user `orangepi` is in the group `gpio`.

### Removed

- Parts of the scripts for other platforms than RDA.

## [1.18] - 2022-09-22

### Added

- Support for USB sound cards (`CONFIG_SND_USB`).

## [1.17] - 2022-09-20

### Fixed

- More faults of spidev are corrected. Thanks to MZA ([OrangePi-I96-Work](https://github.com/MehdiZAABAR/OrangePi-I96-Work/)).

## [1.16] - 2022-09-19

### Added

- The package `cpufrequtils`. Thanks to Marco ([PR #5](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/5)).

## [1.15] - 2022-09-18

### Fixed

- The MAC address of Bluetooth no longer changes. It is stored in `/data/misc/bluetooth`. Thanks to Marco ([PR #4](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/4)).

## [1.14] - 2022-09-16

### Added

- The package `bluez-tools`.

## [1.13] - 2022-09-16

### Added

- Bluetooth, with a patchram tool that starts it. Thanks to Marco ([RDA5991g_patchram](https://github.com/well0nez/RDA5991g_patchram)).

## [1.12] - 2022-09-14

### Added

- A corrected WiringPi library. Thanks to MZA ([WiringPi fork](https://github.com/MehdiZAABAR/WiringPi)).

## [1.11] - 2022-09-10

### Fixed

- The USB gadget settings of the kernel no longer conflict. Thanks to SteveGotthardt ([PR #3](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/3)).

## [1.10] - 2022-09-10

### Added

- A serial connection over USB. Thanks to SteveGotthardt ([PR #2](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/2)).

### Fixed

- The ACL is set, so that its warnings no longer appear in the log files. Thanks to SteveGotthardt ([PR #2](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/2)).

## [1.9] - 2022-09-04

### Added

- The board can work as a HID device (keyboard and mouse). Thanks to jakeau ([PR #1](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/1)).

## [1.8] - 2022-09-03

### Added

- The package `crda`, and instructions for setting the regulatory domain (`REGDOMAIN`). WiFi was unreliable without them.

## [1.7] - 2022-09-02

### Changed

- The service `systemd-resolved` is on, which helps with DNS over WiFi.
- The user `orangepi` is in the groups `audio`, `bluetooth` and `netdev`.

### Removed

- The service `hostapd`, which crashed.

### Fixed

- The service `e2scrub_all` is corrected.

## [1.6] - 2022-09-02

### Fixed

- spidev is corrected.

## [1.5] - 2022-09-01

### Added

- A spidev interface for SPI on the GPIO pins.

## [1.4] - 2022-08-31

### Removed

- The preset locale, because it broke the serial console on some systems. The README explains how to set your own.

### Fixed

- Errors about GPIO permissions at the start no longer appear.

## [1.3] - 2022-08-30

### Added

- The script `gpio_fixup.sh` by patb, which corrects the GPIO pins at the start.
- The tool `opio` by patb, a replacement for the `gpio` tool of WiringPi.

### Fixed

- The MAC address of WiFi no longer changes at each start.

## [1.2] - 2022-08-26

### Added

- The package `ntp`, which helps to set the time. Use `sudo ntpd -gq` at the first start.

### Fixed

- A fault of the locales is corrected.

## [1.1] - 2022-08-24

### Fixed

- The image did not start a second time, because the chip hangs when it plays or records sound with invalid settings, and restoring the sound settings at the start did that. The sound driver now refuses invalid settings. Thanks to GMMan ([OrangePiRDA_kernel PR #2](https://github.com/orangepi-xunlong/OrangePiRDA_kernel/pull/2)).
- The serial console could stop accepting input after pasting text, because the serial driver never cleared the error of a full receive buffer. It now clears it after every interrupt. Thanks to GMMan ([OrangePiRDA_kernel PR #3](https://github.com/orangepi-xunlong/OrangePiRDA_kernel/pull/3)).

## [1.0] - 2022-08-23

### Added

- The first release, with Debian 11 (bullseye) and Linux 3.10.
- High speed (480 Mbit/s) on the USB port, which the manufacturer's kernel switches off.

[Unreleased]: https://github.com/zhgzhg/Legendary-OrangePi-i96/compare/1.38...HEAD
[1.38]: https://github.com/zhgzhg/Legendary-OrangePi-i96/releases/tag/1.38
[1.37]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.37
[1.36]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.36
[1.35]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.35
[1.34]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.34
[1.33]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.33
[1.32]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.32
[1.31]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.31
[1.30]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.30
[1.29]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.29
[1.28]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.28
[1.27]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.27
[1.26]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.26
[1.25]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.25
[1.24]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.24
[1.23]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.23
[1.22]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.22
[1.21]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.21
[1.20]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.20
[1.19]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.19
[1.18]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.18
[1.17]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.17
[1.16]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.16
[1.15]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.15
[1.14]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.14
[1.13]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.13
[1.12]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.12
[1.11]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.11
[1.10]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.10
[1.9]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.9
[1.8]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.8
[1.7]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.7
[1.6]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.6
[1.5]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.5
[1.4]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.4
[1.3]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.3
[1.2]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.2
[1.1]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.1
[1.0]: https://github.com/TheRemote/Legendary-OrangePi-i96/releases/tag/1.0
