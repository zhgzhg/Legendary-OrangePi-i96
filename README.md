# Legendary-OrangePi-i96

An image for the Orange Pi i96 made from fixes around the internet as
well as a set of build system modifications (to the official
OrangePi_Build tool) to be able to build it yourself if desired.

**Debian Bullseye (11) is available. Debian Trixie (13) is coming soon.**

**You do not have to build this yourself.** Images from V1.38 on are
available [in this repository's releases section](../../releases),
V1.37 and older in
[the original author's releases section](https://github.com/TheRemote/Legendary-OrangePi-i96/releases).

Each release also contains its kernel (zImage and modules) on its own,
which installs on top of an existing image, see Releases below.

The original author's blog post that birthed this image is located at
[Orange Pi i96 Getting Started Guide](https://jamesachambers.com/orange-pi-i96-getting-started-guide/).

## First Startup Instructions

1. Log in as `orangepi` / `orangepi` or `root` / `orangepi` and change
both passwords:

   ```bash
   passwd
   sudo passwd root
   ```

2. Set correct timezone:

   ```bash
   sudo dpkg-reconfigure tzdata
   ```

3. Sync time:

   ```bash
   sudo systemctl stop ntp
   sudo ntpd -gq
   sudo systemctl start ntp
   ```

4. Set correct locale:

   ```bash
   sudo apt install locales -y && sudo dpkg-reconfigure locales
   ```

5. Set wireless regulatory country:

   ```bash
   sudo nano /etc/default/crda
   ```

   Add your two letter country code (e.g. US) to the end of the bottom
   line (after the equals sign) that says `REGDOMAIN=`.
   Press Ctrl+X, then Y and Enter to save the file.

## Docker Instructions

With Debian 13 and Linux 6.18, Docker
[works without changes](OrangePiRDA/linux-6.18/README.md#docker).

On Debian 11, Docker will run on the image as of V1.36. It requires the following
change so that you don't get a service startup error:

```bash
sudo update-alternatives --set iptables /usr/bin/iptables-legacy
```

Now try starting the Docker service. If it still won't start then clear
everything out (warning: will clear all Docker containers and data so
only do this if you are installing for the first time):

```bash
sudo systemctl stop docker.socket docker.service
sudo sh -c 'rm -rf /var/lib/docker/*'
sudo systemctl start docker
```

This will remove all of Docker's existing cache and regenerate it.
It should start but it will be slow the first startup since it will
rebuild the cache we just cleared.

## 40-Pin Header

This is the header seen from above, with the micro USB port at the top.
The **even pins are next to the edge** of the board:

```text
                          micro USB end
  wPi  GPIO  signal           pin   pin           signal  GPIO  wPi
 -------------------------------------------------------------------
             GND                 1 | 2                 GND
   29    40  UART2 CTS     [1]   3 | 4        power button
   26   104  UART2 TX      [2]   5 | 6               reset
   27   103  UART2 RX      [2]   7 | 8             SPI CLK   2   12
   28    41  UART2 RTS     [1]   9 | 10        SPI DI (in)   4   14
   20    14  UART1 TX      [3]  11 | 12             SPI CS   6   15
   21   102  UART1 RX      [3]  13 | 14       SPI DO (out)   3   13
   10     0  I2C2 SCL           15 | 16           I2S LRCK  10   17
   11     1  I2C2 SDA           17 | 18            I2S BCK   9   16
   24    38  I2C3 SCL           19 | 20             I2S DO  13   19
   25    39  I2C3 SDA           21 | 22             I2S DI  11   18
    0    15  GPIO          [4]  23 | 24  [5]          GPIO  20    1
    2    56  GPIO               25 | 26  [6]          GPIO  66    3
   23    67  GPIO          [6]  27 | 28  [5]          GPIO  22   22
    4    30  GPIO          [5]  29 | 30  [5]          GPIO  29    5
    6    28  GPIO          [5]  31 | 32  [5]          GPIO  27    7
    8    26  GPIO          [5]  33 | 34  [5]          GPIO  25    9
             2.8 V         [7]  35 | 36      not connected
             5 V           [8]  37 | 38      not connected
             GND                39 | 40                GND
 -------------------------------------------------------------------
                            USB-A end
```

- **pin** is the position on the header, for `gpio -1`.
- **GPIO** is the number in `/sys/class/gpio` and for `gpio -g`. It is
  the same with both kernels.
- **wPi** is the number in WiringPi, and for `gpio` without an option.
- **signal** is what the pin is made for. Pins 3, 9, 16, 18, 20 and 22 to
  34 are free for GPIO.

The numbers in brackets mean:

1. The bootloader makes this pin an output at 0 V until Linux starts, for
   a few seconds. Put a resistor of about 1 kΩ in between if you connect
   the output of another device.
2. The serial console, with 921600 baud.
3. The serial port of the Bluetooth chip. The chip drives pin 13, so
   never make pin 13 an output.
4. Bluetooth stops while this pin is at 1, because it is also the CTS
   signal of the Bluetooth chip's serial port.
5. This pin has a supply of its own, which Linux switches on when it
   starts. Do not rely on its level before that.
6. The only free pins with an interrupt. Programs have to read the others
   again and again to notice a change, which WiringPi does every
   millisecond.
7. The supply of the signals. The 96Boards standard calls this pin
   "+1.8V", but it has 2.8 V here.
8. The supply for devices that need 5 V. Never connect it to a signal
   pin.

**The signals are 2.8 V, not 1.8 V as in the 96Boards standard.** Use a
level shifter for 1.8 V, 3.3 V and 5 V devices, unless their datasheet
allows 2.8 V signals and they never send more than 2.8 V to the board.

**Do not use the pinout picture on orangepi.org's i96 page**
(`Rectangle 741.png`). It shows the header of an Orange Pi with an
Allwinner H3 chip: 3.3 V on pin 1, 5 V on pins 2 and 4, ground on pin 14.
On the i96, pins 1 and 2 are ground, pin 4 is the power button, pin 14 is
a signal, and the 5 V are on pin 37.

### LEDs

The three green LEDs are not on the header, but they have WiringPi numbers
too, 30 plus the number in their name:

| LED | wPi | GPIO | after the start |
|---|---|---|---|
| led2 | 32 | 126 | off |
| led3 | 33 | 125 | on |
| led5 | 35 | 101 | on |

```bash
gpio write 32 1
```

In a program this is `digitalWrite(32, HIGH)` after `wiringPiSetup()`.
`softPwmCreate(32, 0, 100)` can dim the LED.

Linux 6.18 also has the LEDs as `/sys/class/leds/green:led2` and so on. It
does not notice what WiringPi does, so use only one of the two ways.

## Debian 11 Extended LTS

Debian's own support for Debian 11 (bullseye) ended on 31 August 2026,
and its packages are being moved off the Debian mirrors to
archive.debian.org.
Upgrading to a newer Debian is not an option: from Debian 12 on,
systemd needs Linux 3.15 or newer and the i96 kernel is 3.10.

Images built from this repository use Freexian's
[Extended LTS](https://www.freexian.com/lts/extended/) repository
instead. It carries the full Debian 11 archive plus security updates
until June 2031, for the base system and the packages used by Freexian's
paying customers. It is not an official Debian service.

To switch an existing install of V1.37:

```bash
wget https://deb.freexian.com/extended-lts/pool/main/f/freexian-archive-keyring/freexian-archive-keyring_2022.06.08_all.deb
sudo dpkg -i freexian-archive-keyring_2022.06.08_all.deb
echo "deb http://deb.freexian.com/extended-lts bullseye main contrib non-free" | sudo tee /etc/apt/sources.list.d/extended-lts.list
sudo sed -i 's/^deb /#deb /' /etc/apt/sources.list
sudo apt update && sudo apt upgrade
```

The last `sed` disables the Debian entries, which will stop working once
Debian removes Debian 11 from its mirrors.

## Build Instructions

1. You should first clone the OrangePi_Build repository:

   ```bash
   git clone https://github.com/orangepi-xunlong/OrangePi_Build.git --depth=1
   cd OrangePi_Build
   ./Build_OrangePi.sh
   ```

2. Choose the "Orange Pi i96" option which will create the "OrangePiRDA"
folder.

3. The files in this repository are meant to replace the stock
OrangePiRDA ones that are generated (specifically in the scripts
folder). You simply copy them over the top of your generated folder:

   ```bash
   cd ..
   git clone https://github.com/zhgzhg/Legendary-OrangePi-i96.git
   cp -R Legendary-OrangePi-i96/OrangePiRDA/* OrangePiRDA/
   ```

4. You may now build the image the same way I did!

Debian images are bootstrapped from Freexian's Extended LTS repository
(see Debian 11 Extended LTS above), so the repository server option only
applies to Ubuntu. Ubuntu is not building correctly yet.

To build the Debian Bullseye server image without OrangePi_Build's
menus, use `.github/scripts/build-image.sh`, see Releases below.

## Releases

GitHub Actions (`.github/workflows/build.yml`) builds the kernel on
every change to `OrangePiRDA`.  The image takes longer, since its
packages are installed under qemu, so it is only built for releases and
when the workflow is started by hand from the Actions tab; the files are
then attached to the run.

Pushing a tag that matches `CONFIG_LOCALVERSION` in
`i96_linux_defconfig` (`1.38` for `-legendary-v1.38`) builds both and
publishes them as a release with install instructions:

```bash
git tag 1.38
git push origin 1.38
```

The same scripts build locally on Debian or Ubuntu (or WSL);
the 2012 Linaro toolchain needs `lib32z1 libc6-i386 lib32stdc++6`.
The kernel alone:

```bash
bash .github/scripts/build-kernel.sh out
```

It fetches pinned commits of the OrangePiRDA kernel and toolchain,
applies `OrangePiRDA/kernel` on top, builds with `i96_linux_defconfig`
and writes `zImage`, `modules-<release>.tar.gz`, `config-<release>`
and `SHA256SUMS` to `out`.

The full image (needs root and additionally
`qemu-user-static binfmt-support debootstrap libarchive-tools`):

```bash
sudo bash .github/scripts/build-image.sh out
```

It runs OrangePi_Build's "Build Release Image" steps for the i96 with
Debian Bullseye server on pinned OrangePiRDA sources with this
repository's files on top, and adds
`Legendary_OrangePi_i96_debian_bullseye_server_v<version>.tar.xz`
to the kernel files.

## Version History

The changes of all versions are listed in [CHANGELOG.md](CHANGELOG.md).

## License

The files under `OrangePiRDA/kernel` and `OrangePiRDA/uboot`
are modified copies of files from the Orange Pi Linux kernel and U-Boot
source trees
([OrangePiRDA_kernel](https://github.com/orangepi-xunlong/OrangePiRDA_kernel),
[OrangePiRDA_uboot](https://github.com/orangepi-xunlong/OrangePiRDA_uboot)).
The files under `OrangePiRDA/linux-6.18/patches` are changes to the
Linux kernel. All of these stay under those projects' GPL licenses
(GPL-2.0 for the Linux kernel). A few other files name their own license
at the top, which then applies to them. The MIT license in `LICENSE`
covers the rest of this repository.

## Credits

The drama surrounding this board is ridiculous. Is it a great board?
Not really. It also [costs like $7 on Amazon](https://amzn.to/3QaYDeY).
Is it a good board for $7?  Yes it is, especially in 2022 when Pis are
routinely over $100.

This board honestly isn't more broken than any other boards were at
release. It just never got support and it was almost right from
the start. It never received support from Armbian and Orange Pi
has never supported it either (I mean most of the fixes in this were
submitted to their official repository years ago with no response).
There are much more popular and widely used boards with much more
serious hardware defects that are supported by both Armbian and
Orange Pi (as they're well aware).

It's hard to say why everyone's jimmies were so rustled but from what
I can tell it's mostly groupthink and political nonsense that has
nothing to do with how defective the board actually is.  There were
only 2 Pull Requests to even integrate from Orange Pi's repository as
well as the USB issue.  Those are pretty much the only known issues with
the board other than the flaky WiFi. That is honestly a better track
record than definitely most of Orange Pi's other boards and most boards
in general. Again, as someone who has been working with SBCs for nearly
a decade and still has their Raspberry Pi 1 Model B's to prove it, what
are you guys talking about?  This board is too toxic to touch with
a flaky WiFi and some easily resolved kernel driver issues? What?

The lack of support is real though and has real consequences. What hope
is there then? The community basically. This image is just a compilation
of fixes from people who dreamed of something better for the board and
submitted PRs or fixes around the internet as well as patching
Orange Pi's imaging tool to produce images that aren't literally 5 years
outdated (although the kernel still is).

Is it enough? You'll have to judge for yourself if it's enough but it is
enough to make this a decent headless Bullseye board with one working
USB port. The original ones really weren't which is why this was born.

The port supports high speed USB 2.0 (480 Mbit/s), but the board tested
loses packets at that speed. The new image with Linux 6.18 therefore
runs it at full speed (12 Mbit/s), see its
[README](OrangePiRDA/linux-6.18/README.md#usb).

The eight small switches next to the port decide whether it works at all:
1-4 off and 5-8 `ON` for the USB-A port, the other way round for a PC on
the micro USB connector. With Linux 6.18 the board can then be a keyboard,
mouse, network adapter or serial port of that PC, see
[The board as a USB device](OrangePiRDA/linux-6.18/README.md#the-board-as-a-usb-device).

- [The original Legendary-OrangePi-i96 repository](https://github.com/TheRemote/Legendary-OrangePi-i96) over which this one improves.
- [Credit to Gabor Hidvegi for the patch itself](https://forum.armbian.com/topic/3232-orange-pi-2g-iot/page/6/) as I found his patch (which wasn't as effective for the 2G version as he would have liked due to the modem initialization dropping the speed) to be working as-is for the regular i96 without the 2G modem present.
- [Credit to GMMan](https://github.com/orangepi-xunlong/OrangePiRDA_kernel/pull/2) for the pull request on the official repository to fix sound playback kernel parameter issues
- [Credit to GMMan again](https://github.com/orangepi-xunlong/OrangePiRDA_kernel/pull/3) for the pull request on the official repository to fix UART serial issues fixing copy/pasting
- [Credit to patb](https://wiki.pbeirne.com/patb/i96/src/master/gpio_fixup.sh) for `gpio_fixup.sh` / `devmem2.py` which fixes the GPIO pins and the [gpio tool replacement for WiringPi](https://wiki.pbeirne.com/patb/opio)
- [Credit to MesihK](https://github.com/MesihK/linux-RDA8810/commit/d7089f4c43bd76082459e6995652b578ce2d10f4?diff=unified) for the gpio files permissions fix
- [Credit to Yoshie](https://4pda.to/forum/index.php?showtopic=813602&st=280) for enough hints to enable the spidev interface
- [Credit to jakeau](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/1) for adding the ability to use the i96 as a HID device (PR #1)
- [Credit to SteveGotthardt](https://github.com/TheRemote/Legendary-OrangePi-i96/pull/2) for adding the USB serial connection and fixing ACL entries to eliminate warnings (PR #2)
- [Credit to MZA](https://github.com/MehdiZAABAR/WiringPi) for fixing the WiringPi library to work with the i96 as well as fixes to the spidev interface
- [Credit to Marco](https://github.com/well0nez/RDA5991g_patchram) for fixing the Bluetooth patchram utility to work with the i96 as well as fixing the Bluetooth MAC address (PR #4)
- [Credit to Michael](https://github.com/Farnsworth9qc/OPi.GPIO) for adding i96 support to OPi.GPIO library.  Also see his [Waveshare e-paper display fork](https://github.com/Farnsworth9qc/e-Paper) for getting a Waveshare e-ink screen working with the i96
- Credit to Liu Junliang for the sr9700 driver in the Linux kernel, backported here from Linux 7.3
- [Credit to Ethan Nelson-Moore](https://github.com/torvalds/linux/commit/bf4172bd870c3a34d3065cbb39192c22cbd7b18d) for the Linux support of SR9700 adapters with a virtual driver CD (0fe6:9702)
