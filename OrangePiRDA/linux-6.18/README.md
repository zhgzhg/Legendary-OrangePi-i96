# Linux 6.18 and Debian 13 for the Orange Pi i96

A newer system than the 3.10 kernel and Debian 11 of the releases. Work in progress.

| Works | Does not work yet |
|---|---|
| SD card, including TRIM | NAND |
| USB host at 12 Mbit/s (Ethernet, USB stick, card reader, webcam and mice tested) | The GPU ([what is known about it](#gpu)) |
| [USB WiFi adapters](#usb-wifi-adapters), also as an access point (4 tested) | |
| The board as a keyboard, mouse, network adapter or serial port of a PC | |
| WiFi as a client, or as an [access point](#wifi-access-point) for other devices | |
| [WireGuard](#wireguard) | |
| [Bluetooth](#bluetooth): speakers, headsets with their microphone, files from a phone | |
| GPIO on the 40-pin header, with WiringPi, `gpiod` and Python | |
| SPI and I2C on the 40-pin header | |
| [Sound over I2S](#sound-over-i2s) on the 40-pin header | |
| LEDs, CPU frequency scaling, [temperature and voltages](#temperature-and-voltages) | |
| Swap file with compression in memory (zswap), Docker | |
| Serial console, restart | |

**Not tried yet**, although the drivers and instructions are here:

- [A camera](#camera): its drivers only got pictures that a program made
- [CAN](#can) with any module: only the driver was loaded
- A PCM5102A DAC for [sound over I2S](#sound-over-i2s)
- SPI with a real device: it was tested with a wire from MOSI to MISO
- The voice of a Bluetooth headset while WiFi is busy, and music from a phone to the board
- The built-in WiFi as an [access point](#wifi-access-point) for more than three devices at once, for a long time, or together with Bluetooth
- [The board as a USB device](#the-board-as-a-usb-device) of a Linux PC: only Windows 11 was tested
- The kernel parameter `rda.mode=host` with a USB hub that feeds back 5 V
- [USB WiFi adapters](#usb-wifi-adapters) other than the four in the table
- [WireGuard](#wireguard) with another device: both ends of the tested tunnel were on the board
- The command `nmcli dev wifi hotspot` with a USB WiFi adapter: the tests set up the same hotspot with `nmcli con add`

The SR9700 is a USB 1.1 chip on a 10 Mbit link: expect about 0.7 MB/s from it, and about 1.4 MB/s from WiFi.

## Contents

- `series`, `patches/`: the patches on top of Linux 6.18.71, in order
  - `rda-mmc-*`: RDA8810PL support by [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96)
  - `i96-*`: USB host, fixes for webcams and USB WiFi adapters, GPIO, SPI, I2C, I2S, the camera connector, Bluetooth, the WiFi access point, general purpose outputs, LEDs, CPU frequency scaling, the temperature and voltage sensors, the crystal trim, loading device tree overlays, fixes for the SD, serial and WiFi drivers, and the WiFi driver's change to 6.18
- `i96_defconfig`: the kernel configuration
- `build-kernel.sh`: builds the kernel
- `boot/boot.cmd`: the script for the vendor's U-Boot, see [Bootloader](#bootloader)
- `image/`: builds the Debian 13 (trixie) SD card image
- `tools/regdump.py`: prints hardware registers, for debugging
- `tools/MEASURING.md`: how the clock, the temperature, WiFi, Bluetooth, USB, I2S, the camera port, swap and SD card were measured, with the tools for it

## Building

On Debian or Ubuntu, as a normal user and then as root:

    WORK_DIR=~/i96-build ./build-kernel.sh ~/i96-kernel
    sudo WORK_DIR=/var/tmp/i96-image ./image/build-image.sh ~/i96-kernel BASE.img i96-debian13.img

`BASE.img` is any unpacked release image of this project. Only its bootloader and modem firmware are used. The modem firmware must be loaded at boot because it controls the power supply of the USB port.

## Using the image

The first start takes a little longer: it grows the root filesystem to the size of the card and creates new SSH keys. Then there are two ways in:

- **With a phone, over WiFi:** the board opens a network for the [initial setup](#initial-setup-with-a-phone), which asks for your WiFi and a new password.
- **With an Ethernet adapter or the serial console:** log in as `root` / `orangepi` or `orangepi` / `orangepi` and **change both passwords**, SSH accepts them.

In your network the board is also called `orangepii96.local`.

    sudo systemctl stop i96-initial-setup-ap; sudo nmtui    # WiFi
    sudo dpkg-reconfigure tzdata                            # time zone
    echo heartbeat | sudo tee /sys/class/leds/green:led2/trigger

The LEDs are `green:led2`, `green:led3` and `green:led5`, as printed on the board. `cat .../trigger` lists what they can show.

### Initial setup with a phone

While no WiFi network is saved, the built-in WiFi is an access point with one web page:

1. Connect the phone to `i96-setup-XXXX` with the password `orangepi`. `XXXX` is the end of the board's MAC address.
2. The phone offers to sign in to the network and shows the page. If it does not, open `http://10.96.0.1`.
3. Choose your WiFi network, enter its password, and choose a new password for the board. It replaces the default password of `root` and `orangepi`. The new password is valid immediately, even if the board then cannot join your network.
4. The board joins your WiFi, and `i96-setup-XXXX` disappears. Connect to the same WiFi and log in with `ssh orangepi@orangepii96.local`. If joining fails, `i96-setup-XXXX` comes back after a minute or two, and the page says why.

Things to know:

- If nobody connects for 30 minutes, the network stops until the next start of the board. It does not start any more once a WiFi network is saved.
- A phone on this network reaches only the page: no SSH, and no other network of the board.
- Everybody can read the password `orangepi` here. Somebody nearby who records the radio traffic during the setup can find out the WiFi password that you enter. To avoid that, use the Ethernet adapter or the serial console, or choose another password for the setup network before the first start, in `/etc/default/i96-initial-setup-ap` on the SD card. The name and the time limit are there too.
- The board can join networks with WPA2 or without a password from this page. For a network with a user name use `nmtui`. The built-in WiFi cannot do WPA3.
- While the access point is on, `nmtui` finds no networks. The message at the login tells you that too.
- **Open fault, seen once:** in one start of the board, a phone could not connect. It said five times that the password was wrong, although it was right. Restarting the board helped. The cause is not known, and it did not happen again in 14 restarts of the board and 47 restarts of the WiFi chip with a test device. If it happens to you, restart the board.

If you do not want it, for example because you never use the board's WiFi, switch it off for good:

    sudo systemctl disable --now i96-initial-setup-ap

### Bluetooth

The chip is an RDA5991g: Bluetooth 2.1 with EDR. It does not support Bluetooth Low Energy, which most sensors, trackers and newer keyboards and mice need. Tested with a speaker, a headset with a microphone, and an Android phone that sent a file. Receiving files needs the package `bluez-obexd`, which is not in the image.

Put the other device into pairing mode, then run `bluetoothctl` and enter these commands. Use the address that the scan shows, and stay in the same session:

    scan bredr
    pair 11:22:33:44:55:66
    trust 11:22:33:44:55:66
    connect 11:22:33:44:55:66

A connected speaker is the ALSA device `bluealsa`:

    mpg123 -a bluealsa song.mp3
    aplay -D bluealsa sound.wav
    bluealsa-cli list-pcms                                  # then: bluealsa-cli volume PCM 80

A headset also has a voice connection, for its microphone and for sound in the other direction:

    arecord -D bluealsa:PROFILE=sco -f S16_LE -r 8000 -c 1 voice.wav
    aplay -D bluealsa:PROFILE=sco voice.wav

It sounds like a phone call, because the chip only handles the codec CVSD with 8 kHz. It garbles the clearer codec mSBC, so the driver does not offer it to headsets. Play such a recording over the voice connection, as above. On `bluealsa` alone, ALSA has to convert it to 48 kHz, and its simple conversion sounds scratchy. The voice connection was not tested together with WiFi traffic.

WiFi and Bluetooth share one radio and take turns. WiFi keeps its full speed while a Bluetooth device is connected but silent, and reaches about 60 kB/s while music plays. When WiFi data arrives in bursts, the music can pause for 0.2 to 0.6 seconds. Internet radio over WiFi does this every few seconds, over USB Ethernet it does not.

The driver's register values are RDA's, as published in [well0nez/RDA5991g_patchram](https://github.com/well0nez/RDA5991g_patchram), except for the division of the radio time and the two settings for the voice of headsets.

### WiFi access point

The board's own WiFi can be an access point (hotspot), so that phones and laptops connect to the board without a router:

    sudo nmcli dev wifi hotspot ifname wlan0 con-name hotspot ssid NAME password PASSWORD
    sudo nmcli con down hotspot                             # stop it
    sudo nmcli con up hotspot                               # start it again

Devices get an address from the board, and use its other network connection if there is one. The board itself is `10.42.0.1`. The built-in WiFi is either an access point or a client, not both at once.

The chip's firmware has no access point mode. The WiFi driver therefore loads its own code into the chip when an access point starts, and removes it when it stops. What to expect:

- 2.4 GHz, 802.11b/g (up to 54 Mbit/s on the air), up to 7 devices. Three at once were tested.
- WPA2 with AES, or an open network. No WPA3, WPA or TKIP, and no hidden name.
- To a phone next to the board 7.9 Mbit/s (1 MB/s), to a laptop 11.7 Mbit/s (1.5 MB/s). Further away, at -56 to -60 dBm, a phone still got 8.5 Mbit/s. Weaker signals were not tested.
- The first start after a restart of the board takes about 20 seconds, because NetworkManager loads the kernel's firewall modules.
- A phone whose screen is off answers with a delay of up to a second and misses some of the packets that come without being asked for. In a test with single pings it answered 28 of 40.

The chip cannot protect management frames (PMF, 802.11w). The image switches that off in `/etc/NetworkManager/conf.d/50-i96-wifi.conf`, otherwise the hotspot does not start (`802.1X supplicant took too long to authenticate`). If you set up a connection with `nmcli con add`, also limit it to what the chip can do:

    sudo nmcli con mod NAME wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp

How it works and how it was measured is in [`tools/MEASURING.md`](tools/MEASURING.md#the-access-point).

### USB WiFi adapters

A USB WiFi adapter can be a hotspot, and some also work at 5 GHz. The image contains the drivers and their firmware. These four adapters were tested:

| Chip | Driver | Hotspot | Speed to a phone | Remarks |
|---|---|---|---|---|
| Atheros AR9271 (`0cf3:9271`) | `ath9k_htc` | yes | 0.6 MB/s | best choice for a hotspot |
| Realtek RTL8812AU (`0bda:8812`) | `rtw88_8812au` | yes, also at 5 GHz | 0.8 MB/s | fastest, but [needs a lot of power](#known-problems-with-usb-wifi-adapters) |
| Ralink RT3070 (`148f:3070`) | `rt2800usb` | yes | 0.55 MB/s | sends 4% of the packets again |
| MediaTek MT7601U (`148f:7601`) | `mt7601u` | no, the driver is client only | | only the search for networks was tested |

The USB port has 12 Mbit/s, so no adapter gets much faster than that. The kernel also contains the drivers for most other adapters that Linux 6.18 supports, from Atheros, MediaTek, Ralink, Realtek and ZyDAS. They were not tested.

The name of the adapter begins with `wlx`. To start a hotspot with WPA2 at 2.4 GHz:

    nmcli dev                                               # shows the name
    sudo nmcli dev wifi hotspot ifname wlx001122334455 con-name hotspot ssid NAME password PASSWORD band bg channel 6
    sudo nmcli con down hotspot                             # stop it
    sudo nmcli con up hotspot                               # start it again

Devices get an address from the board, and use its other network connection if there is one. The board itself is `10.42.0.1`.

#### Known problems with USB WiFi adapters

- **The adapter disappears during a transfer** (`VBUS_ERROR` in `dmesg`): it takes more power than the port has. This happened with the RTL8812AU at 2.4 GHz each time that it sent a lot, with the board supplied by a PC. It comes back by itself, but the hotspot does not. With a limit of 13 dBm for its transmit power it was stable, and still sent 0.75 MB/s to a phone. Only the drivers `rtw88_*` have this setting, and it lasts until the adapter is plugged in again:

      phy=$(basename $(readlink /sys/class/net/wlx001122334455/phy80211))
      sudo iw phy $phy set sar_specs 0 0:52 1:52 2:52 3:52  # 52 quarters of a dBm are 13 dBm

- **A hotspot at 5 GHz does not start** (`Failed to start AP functionality`): without a country, the adapter may send there only after it has heard another network on that channel. Tell the board its country, for example `DE`, then plug the adapter in again:

      echo DE | sudo tee /etc/wifi-country

- **`nmcli` waits for up to half a minute, or reports `NetworkManager is not running`**: each time a connection starts, NetworkManager saves its state to the SD card and answers nobody until the card has written it. The tested card sometimes needs more than 10 seconds for this. Wait a moment, then repeat the command.
- **A sleeping phone misses single packets** with the RTL8812AU: 6 to 8 of 60 pings, sent one at a time. While the phone was awake, 1 of 200 was lost. Programs that use TCP send lost packets again.

### WireGuard

To connect the board to a WireGuard VPN, copy the configuration file from your server or VPN provider to the board, for example as `wg0.conf`. The name of the file becomes the name of the connection and of its network interface, so it can have at most 15 characters before `.conf`.

    sudo nmcli con import type wireguard file wg0.conf      # starts the tunnel too
    sudo wg show                                            # "latest handshake" appears when the other side has answered
    sudo nmcli con down wg0                                 # stop it
    sudo nmcli con up wg0                                   # start it again
    sudo nmcli con modify wg0 autoconnect no                # do not start it together with the board
    sudo nmcli con delete wg0                               # remove it

After the import you can delete the file, which contains your private key.

`wg-quick up ./wg0.conf` works too, but not with a `DNS =` line in the file (`resolvconf: command not found`). Delete that line, or use `nmcli`, which sets the DNS server itself.

Tested with a single network and with all traffic through the tunnel (`AllowedIPs = 0.0.0.0/0, ::/0`), with IPv4 and IPv6. The processor is not the limit: with both ends of the tunnel on the board it moved 7 MB/s, much more than the network adapters can.

### USB

The USB port runs at full speed (12 Mbit/s), so a USB stick or card reader reaches about 1 MB/s. At high speed (480 Mbit/s) the tested board loses packets: a card reader was faster, but it hung for seconds at a time and returned read errors. The manufacturer's 3.10 kernel limits the port in the same way. The [measurements](tools/MEASURING.md#usb) show more.

To try high speed until the next restart, as root:

    echo 1 > /sys/module/rda/parameters/high_speed
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/unbind
    echo 20400000.usb > /sys/bus/platform/drivers/musb-rda/bind

To keep it, add `rda.high_speed=1` to the kernel parameters in `boot.cmd`. **Do not write important data at high speed.**

A device that hangs can be started again without unplugging it. As root, switch the 5 V of the port off and on:

    P=$(echo /sys/bus/usb/devices/usb1/1-0:1.0/*port1)
    echo 1 > $P/disable; sleep 2; echo 0 > $P/disable

**Devices that need much power** can overload the supply of the board. With an AirSpy Mini, the board and the device together took up to 0.8 A, but a USB 2.0 port of a PC has to supply only 0.5 A. Use a charger with 5 V and 2 A, and a short cable. When the voltage is too low, `dmesg` shows `VBUS_ERROR` and in the end `VBUS keeps failing, port is off for 30 s`. The driver then waits for 30 seconds and tries again, for as long as it takes, so the port comes back by itself once the voltage is right. To try at once, switch the port off and on as shown above.

Webcams work with small pictures. The tested one offers 320x240 at 5 pictures per second and 160x120 at 20. In a dark room it sends fewer, because it exposes each picture longer. High speed does not help it: it sends 1600 bytes at once, and the USB controller has room for 1024.

    v4l2-ctl --list-formats-ext                             # what the camera offers (package v4l-utils)

Radio receivers (SDR) are too fast for the port. The AirSpy Mini is recognized and can be tuned, and the package `airspy` works with it. But it sends at least 12 MB/s, and 1 MB/s arrives, so more than 90% of the samples are lost. That is enough to see which frequencies are in use, but not to listen to a station.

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

### Temperature and voltages

`htop` shows the temperature and the frequency of the CPU, and `sensors` shows all values:

    rda8810pl-isa-12000000
    Adapter: ISA adapter
    VBUS:          4.99 V
    VBAT:          3.82 V

    cpu_thermal-isa-12000000
    Adapter: ISA adapter
    temp1:        +48.0°C

The same values for your own scripts, in thousandths of a degree and of a volt:

    cat /sys/class/thermal/thermal_zone0/temp
    cat /sys/class/hwmon/hwmon*/in0_input
    cat /sys/class/hwmon/hwmon*/in1_input

- **Temperature:** it does not come from the CPU itself, which has no sensor that we know of, but from a sensor in the radio part of the same chip. `htop` shows it as the CPU's temperature. It measures in steps of 2.6 °C up to 85 °C, and the driver shows the average of the last 10 values. There is no temperature in the first two minutes after a start.
- **Accuracy:** the sensor itself shows 15 °C too little, and the driver corrects that. The number comes from a comparison with a thermal camera on one board, which has a heatsink: 43 °C at idle and 50 °C under full load. The inside of the chip is somewhat warmer than its surface.
- **`VBUS`** is the 5 V input. If it falls clearly when the board or a USB device works hard, use a shorter cable or a better charger.
- **`VBAT`** is the battery rail of the power chip, about 3.8 V without a battery.
- **Firmware:** all values come from the modem firmware (`modem.bin`) that is in the image. With another build of it, the driver shows only the voltages, and there is no protection against overheating.
- **`htop`** saves your own settings in `~/.config/htop/htoprc`. If that file is older than these sensors, switch the two values on with F2, "Display options".

If your board needs another correction, for example 12 °C, put this into a file `/etc/sensors.d/i96.conf` and run `sudo sensors -s`. The board does that by itself at every start:

    chip "cpu_thermal-*"
        set temp1_offset 12

**Protection against overheating:** when the chip is above 75 °C and still gets warmer, the CPU gets slower step by step, down to 329 MHz. When the chip cools down, the CPU gets faster again, and below 70 °C it has its full speed. This works from the third minute after a start. The board never switches itself off. The tested board reached only 51 °C under full load, so the protection was tested with a changed correction, not with real heat.

### Clock

The board's clock and its radio depend on a 26 MHz crystal, which ran 53 ppm slow on the tested board. The device tree corrects this with `rda,trim`, from 0 to 127; a higher value is faster. To try another value until the next restart:

    echo 120 | sudo tee /sys/devices/platform/modem@10000000/11a0c000.crystal/trim

Do not do this in a loop. If it happens while the modem reads the temperature, the modem can hang, and the board then needs a restart. A test needed thousands of changes for that.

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

The signals are 2.8 V, so connect the supply of a device to pin 35 and not to the 5 V of pin 37: many modules pull SCL and SDA up to their supply. Both ports were tested with an SSD1306 display (128x64), which is bright enough at 2.8 V and shows 6 to 7 full pictures per second at 100 kHz.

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

All files in `/etc/i96-overlays` are loaded at each start. `/usr/local/share/i96-overlays` has examples.

### Sound over I2S

The board has no socket for headphones, but a DAC, an amplifier or a microphone with I2S can be connected to the 40-pin header:

| Pin | Signal | Names on modules |
|---|---|---|
| 16 | LRCK | WS, LRC, LCK, LR clock |
| 18 | BCK | SCK, BCLK, CK |
| 20 | DO | DIN, DI of a DAC or an amplifier |
| 22 | DI | DOUT, SD, DA of a microphone |
| 35 | 2.8 V | VCC, 3V of a microphone |
| 37 | 5 V | VIN of an amplifier with a MAX98357A |
| 39 | GND | GND, and L/R of a microphone: it then sends the left channel |

Connect the wires only while the board is off. The signals are 2.8 V, and pin 37 has 5 V: never connect a microphone's supply to it.

Give GND a firm contact. With a bad ground wire an amplifier plays distorted sound or stays silent, although the board sends the right signals.

The example `i2s.dts` describes a PCM5102A DAC and a microphone. Then ALSA has a sound card `I2S`:

    sudo cp /usr/local/share/i96-overlays/i2s.dts /etc/i96-overlays/
    sudo i96-overlay load /etc/i96-overlays/i2s.dts
    aplay -D plughw:I2S,0 sound.wav
    arecord -D plughw:I2S,1 -c 1 -r 16000 -f S16_LE sound.wav

If only one of the two is connected, delete the `dai-link` of the other one in the file. The remaining one is then device 0.

For an amplifier with a MAX98357A, replace `ti,pcm5102a` in the file with `maxim,max98357a`. The tested module worked with nothing connected to GAIN and SD. The speaker belongs only on the two speaker terminals, never on GND.

- The rates 8, 12, 16, 24, 32, 48 and 96 kHz are exact. `plughw` converts all others, such as 44.1 kHz. With a MAX98357A it also converts 12 and 24 kHz, which the driver of that amplifier does not accept.
- The controller handles 16 bits per channel. It reads the upper 16 of a microphone with 24 bits.
- The board always provides the clocks, with 64 bit clocks per frame. It has no output for a master clock (MCLK), so use modules that do not need one.
- Playing and recording at the same time works, but only at the same rate.
- Use `-c 1` for one microphone. The other channel contains noise, because nothing drives the wire during that time.
- The first half second of a microphone is often useless, until it has settled.

Tested with a microphone with an MSM261S4030H0: its recordings sound clear but are quiet (peaks at about -33 dB), so make them louder afterwards. Playing was tested with a MAX98357A amplifier and a speaker: tones at 8, 16, 48 and 96 kHz, a voice, a melody and internet radio with `mpg123`. The PCM5102A was not tested. What the board sends was also checked [at the pins](tools/MEASURING.md#i2s).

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

### Camera

**Nobody has connected a camera yet.** The drivers for the connector J14 passed [many tests](tools/MEASURING.md#the-camera-port), but with pictures that a program made on the pins of the processor, much slower than a camera sends them.

| Sensor | Found in | Example | Contact 10 of J14 |
|---|---|---|---|
| GC2035 | probably the camera in the manual of the board | `gc2035.dts` | connected: 1.8 V for its core |
| OV2640 | many 24-pin modules, such as those of the ESP32-CAM | `ov2640.dts` | **must not be connected** |

#### Before you connect one

**Do not plug an OV2640 module of an ESP32-CAM into J14**, although it has 24 contacts too and fits mechanically. With the lens up its contacts are in the reversed order, and with the lens down the metal plate on its cable can short the contacts of the board. Seen from above, with the 40-pin header at the top:

```
 micro-USB end                              LED end
 J14 of the i96:       1  2  3 ... 22 23 24
 OV2640, lens up:     24 23 22 ...  3  2  1
```

A module fits only if its contact 1 is at the micro-USB end while its contacts face the board. Many cables have 1 and 24 printed on them. For other modules, an extension board for 24-pin cameras (0.5 mm pitch) and a flat cable with the contacts on opposite sides should turn the order around. Check with a multimeter that contact 1 of the camera reaches contact 1 of J14 before you connect anything, and connect it only while the board is off.

Apart from the direction, contacts 1 to 22 have the same meaning on the board and on an OV2640. Three contacts need care:

| Contact | i96 | OV2640 | What to do |
|---|---|---|---|
| 10 | 1.8 V while the camera is in use | supply of the core, 1.24 to 1.36 V | disconnect |
| 23 | ground | data output Y1 | disconnect |
| 24 | 2.8 V | data output Y0 | disconnect |

The board cannot leave contact 10 without voltage, because the same supply feeds the camera pins of the processor. The OV2640 has its own regulator for the core, so it may run without contact 10, but nobody tried. Otherwise it needs about 1.3 V from outside.

#### Switching the camera port on and off

The camera port is off by default: no driver is loaded and its supply is off. The overlay for your sensor switches it on, without a restart:

    sudo i96-overlay load /usr/local/share/i96-overlays/gc2035.dts   # on, until the next start
    sudo i96-overlay unload gc2035                                   # off

To switch it on at each start, copy the overlay to `/etc/i96-overlays`. Delete it there to go back:

    sudo cp /usr/local/share/i96-overlays/gc2035.dts /etc/i96-overlays/
    sudo rm /etc/i96-overlays/gc2035.dts

The pictures need up to 20 MB of RAM, enough for five of 1600x1200. Only a recording takes this memory away from other programs, even if the port is always on. That took less than 0.1 seconds in a test, and 0.6 to 1.5 seconds with a full RAM.

#### Taking pictures

With the overlay loaded:

    sudo apt install v4l-utils
    v4l2-ctl --list-formats-ext --list-ctrls-menus
    v4l2-ctl --set-fmt-video=width=640,height=480,pixelformat=YUYV --stream-mmap --stream-skip=10 --stream-count=1 --stream-to=picture.yuv

The camera is `/dev/video0` if no webcam was there first. `dmesg` says `gc2035 0-003c: error -ENXIO: no answer` or `ov2640 0-0030: Product ID error` if the sensor does not react: then check the contacts.

If pictures are missing or damaged, `v4l2-ctl --log-status; dmesg | tail` shows how many were good, too short, too long, lost or empty since the start of the recording. If all are empty, HREF has no contact. Please report what you find out with a real camera.

- The GC2035 offers 1600x1200, 640x480, 320x240 and 160x120 in YUYV, and settings for brightness, white balance, mirrored pictures and a test picture. The OV2640 uses the driver that Linux has for it, in YUYV and RGB565.
- For another sensor with an 8 bit parallel output, copy one of the examples and change it. The kernel also has drivers for the GC0308, OV2659, OV5640 and OV7740.

#### For developers

- The last 20 MB of the RAM are a CMA pool (`camera@8ec00000`). Linux uses them for programs and the file cache, and moves that data elsewhere when a program asks the camera driver for buffers. The manufacturer's kernel reserves them for the camera and the video decoder all the time.
- The supply `v_cam` feeds the camera pins of the processor, GPIO_B 10 to 23, and contact 10. Without it, the pins only seem to work while RESET is not low: its pull-up resistor then feeds all of them a little. The modem firmware switches the supply, and can only make 1.8 V or 2.8 V of it. Its setting is 1.8 V, so the signals of the processor should be 1.8 V too, while contact 11 gives the camera 2.8 V for its pins. Nobody has measured the levels.
- The 2.8 V for the camera come on together with the 2.8 V of the 40-pin header.
- The sensor is on `/dev/i2c-0`, together with the WiFi chip. An OV2640 has the address 0x30, a GC2035 0x3c.
- The drivers `rda-camera` and `gc2035` replace those of the manufacturer for Linux 3.10, [`rda_camera_8810.c`](https://github.com/orangepi-xunlong/OrangePiRDA_kernel/tree/master/drivers/media/platform/rda) and its table for the sensor. These use an interface (`soc_camera`) that Linux no longer has, and handed out damaged pictures as good ones.

### GPU

The processor contains a GPU, which this system does not use. Linux could probably drive it with little work, but the board would gain little from it: it has no video output, and the GPU only offers OpenGL ES 2.0. The most useful case would be a small SPI display on the 40-pin header.

The GPU gives no temperature. The public register lists of this GPU family contain no sensor, and the temperature that [`sensors` shows](#temperature-and-voltages) comes from another part of the same chip.

#### For developers

**Nothing of this was tried on the board.** It comes from the sources of the manufacturer's 3.10 kernel, its U-Boot, Linux 6.18 and Mesa.

| Property | Value | Source |
|---|---|---|
| Type | Vivante, called GC860 in documents. The revision is unknown. | `board-rda8810.c` only says `vivante` |
| Registers | `0x20080000`, 256 KB | `iomap-rda8810.h` |
| Interrupt | 25 | `irqs-rda8810.h` |
| Clock | 200 MHz: the bus PLL (800 MHz) divided by the register `0xE4` of the clock controller, which U-Boot sets to `0x1A` | `tgt_ap_clock_config.h` |
| Clock gates | APO bit 11 and MEM bit 2 | `ap_clk.c`, `apsys_enable_gpu_clk()` |
| Resets | MEM bit 1 and AXI bit 4. The manufacturer's kernel only writes 1 to the GPU register `0x1028` at the start. | `reg_sysctrl_8810.h`, `board-rda8810.c` |

- The driver would be `etnaviv`. It has no entry for the GC860 in its database and then asks the chip for its features. Linux has device tree nodes for the GC860 of two other processors (`jz4770.dtsi`, `mmp2.dtsi`).
- The clock driver here already knows `CLK_GPU` and `RST_MEM_GPU`. Missing are the clock gate MEM bit 2, the reset AXI bit 4, a device tree node, and the options `CONFIG_DRM` and `CONFIG_DRM_ETNAVIV`. That is about 40 lines. This kernel builds with both options as modules (410 KB).
- The GPU needs 2.5 MB of contiguous memory for its page tables. It would take them from the default CMA pool.
- Debian 13 has the OpenGL part in its [Mesa package](https://packages.debian.org/trixie/armhf/libgl1-mesa-dri/filelist) (`etnaviv_dri.so`), and `ili9341_dri.so` for one type of SPI display. They need about 140 MB on the card. At 20 MHz, SPI limits a display with 320x240 pixels to about 16 pictures per second.
- The GPU of the GCW Zero, a GC860 too, [runs `glmark2` with `etnaviv`](https://gist.github.com/pcercuei/c4cad0f6574cc7459173b09349626a21).
- The display controller (`Gouda`) has no driver in Linux. The 40-pin header carries only some of its signals. It can also scale and rotate pictures and convert their colours. The processor also has a video decoder at `0x20830000` (interrupts 26 and 27), for which we found neither a driver nor documentation.

To find out more, read the identity of the GPU first:

1. Switch on the clock: write `0x800` to `0x209000C0` and `0x4` to `0x209000B4`. The clock is probably on already, because the manufacturer's kernel writes to the GPU without switching it on.
2. Read `0x20080020` (type, should be `0x860`) and `0x20080024` (revision).

Reading the GPU without its clock can freeze the board until the power is switched off, so run `sync` before. Keep away from the reset registers at `0x20900054` and `0x20900058`: bits next to those of the GPU reset the memory controller.

### Swap

The first start creates `/swapfile` with a quarter of the free space, 512 MB at most. The kernel compresses swapped memory and keeps it in RAM (zswap, up to 20 % of the RAM). Only when that is full does it write to the SD card. To do without the swap file:

    sudo systemctl disable --now swapfile
    sudo rm /swapfile

[The measurements](tools/MEASURING.md#swap) show why these settings were chosen.

### System log

The logs stay in RAM while the board runs, because writing them all the time to a slow SD card holds up other programs. This works as in [Armbian](https://github.com/armbian/build/blob/main/packages/bsp/common/usr/lib/armbian/armbian-ramlog): `/var/log` is a compressed disk in RAM of at most 32 MB, the systemd log is in RAM too (16 MB at most), and the copy on the card is in `/var/log.hdd`. The service `i96-log-in-ram` loads the old logs at the start, and copies the logs to the card

- at a restart or shutdown,
- once a day, together with `logrotate`, which puts old logs aside on the card only,
- when `/var/log` is 75 % full. It then empties the logs in RAM.

`journalctl` reads both places, so it also shows earlier starts, for example `journalctl -b -1`. On the card the systemd log uses at most 100 MB. `/var/log.hdd/i96-log-in-ram.log` shows when the logs were copied, and what went wrong.

If you pull the power plug, the logs since the last copy are lost. To copy them at once:

    sudo i96-log-in-ram write

To find out why a board freezes, let it write all logs to the SD card at once. `enable` instead of `disable` brings the RAM back:

    sudo systemctl disable --now i96-log-in-ram

The sizes are in `/etc/default/i96-log-in-ram`.

### Docker

    sudo apt install --no-install-recommends docker.io docker-cli iptables
    sudo docker run --rm busybox uname -m

Docker needs no other settings. Limits for memory and CPU work, but a container cannot be tied to certain CPUs (`--cpuset-cpus`), because the board has only one. It needs patience: on the tested board the installation took 10 minutes, and starting a container 35 to 75 seconds. Programs waited for the SD card about two thirds of that time, because [this card is slow with small writes](tools/MEASURING.md#sd-card).

### Bootloader

The bootloader is U-Boot 2012.04 from the manufacturer, the same as with the 3.10 kernel. It is not a file: it sits on the SD card in the space before the first partition. A sector has 512 bytes.

    Byte        Sector
    0x000000         0  +----------------------------------------------+
                        | partition table                              |
    0x020000       256  +----------------------------------------------+
                        | first stage (SPL), 48 KB at most:            |
                        | sets up the clocks and the RAM               |
    0x032000       400  +----------------------------------------------+
                        | U-Boot, 442 KB                               |
    0x200000      4096  +----------------------------------------------+
                        | partition 1, /media/boot, 50 MB:             |
                        | boot.scr, modem.bin, zImage-6.18             |
    0x3400000   106496  +----------------------------------------------+
                        | partition 2: Debian, the rest of the card    |
                        +----------------------------------------------+

At a start, a program inside the chip reads the first stage from the card, and the first stage starts U-Boot. U-Boot runs `boot.scr`, which loads the modem firmware (`modem.bin`) and then the kernel (`zImage-6.18`). The image builder copies both stages and the modem firmware from `BASE.img`. Nothing of this is stored on the board itself, so a card with a damaged bootloader only has to be written again.

A newer U-Boot is possible, but it was not tried and would bring little:

- The official U-Boot does not support the RDA8810PL (checked up to 2027.01-rc5).
- [pantavisor/meta-orangepi-i96](https://github.com/pantavisor/meta-orangepi-i96) has a port of U-Boot 2024.01. It still needs the manufacturer's first stage, and it does not load the modem firmware, without which the USB port has no power.
- U-Boot takes 3.4 of the 33 seconds of a restart. About 2 of them load the modem firmware and the kernel, and 1 second is the wait for a key.

### The 3.10 kernel

The image cannot start the 3.10 kernel, because Debian 13's systemd needs a newer one. On a card with Debian 11 that holds both kernels, `boot/boot.cmd` starts 3.10 if the boot partition contains a file named `boot-3.10`.
