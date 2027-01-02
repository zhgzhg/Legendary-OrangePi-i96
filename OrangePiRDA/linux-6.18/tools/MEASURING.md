# How the clock, the temperature, WiFi, Bluetooth, USB, I2S, the camera port, swap and SD card were measured

Apart from `camera-test/`, these tools need nothing but the Debian 13 image. Copy them to the board and run them there. All results are from one board; yours can differ.

| Tool | Measures |
|---|---|
| `clock_ppm.py` | how fast or slow the crystal runs |
| `radio_watch.py` | every pause of WiFi and Bluetooth, and WiFi's delay and speed |
| `bt_speed.py` | how fast and how evenly Bluetooth sends |
| `bt_split.py` | shows and changes how WiFi and Bluetooth share the radio |
| `sd_writes.py` | how long the SD card needs for small writes |
| `camera-test/` | tests the camera drivers without a camera |

## The crystal

All clocks of the board, including the radio, come from one 26 MHz crystal. WiFi and Bluetooth allow an error of 20 ppm (parts per million). 1 ppm is 0.086 seconds a day.

`clock_ppm.py` asks three public time servers for the time, waits, and asks again. It compares the difference with `CLOCK_MONOTONIC_RAW`, the kernel's clock that time synchronisation does not correct. A minus sign means that the board's clock is slow.

The error comes from the way to the server: 5 ms of uncertainty are 17 ppm in 5 minutes, but 1.4 ppm in an hour. The tool prints this limit. Servers that agree with each other are a good sign that the real error is much smaller. Use the wired network, and do not load it meanwhile.

    python3 clock_ppm.py -t 600

| `trim` | 41 | 61 | 90 | 110 | 127 |
|---|---|---|---|---|---|
| Error | -65.6 ppm | -53.5 ppm | -33.9 ppm | -18.6 ppm | -4.0 ppm |

61 is the modem firmware's value when it finds no calibration data, 127 is the highest. To find the value for your board, write it to `trim` (see the [README](../README.md#clock)), measure, and put the best one into the device tree as `rda,trim`.

## The temperature

The datasheet of the RDA8810PL has no temperature sensor. The modem firmware uses one nevertheless, in the radio transceiver, and raises the core voltage above 50 °C, about 65 °C in reality. Its code shows the formula, `(raw * 26347 - 6012446) / 10000` with 8 bits for `raw`, and where it keeps the last 10 results. Linux can read that memory.

The first value comes 113 seconds after the start and is always 70, which is wrong, so the driver leaves it out. After that there is a new one every 2 to 4 seconds.

A thermal camera showed how far the sensor is off. The chip had a heatsink, so the camera measured the side of the chip and the back of the board behind it. The load was `sha256sum /dev/zero`, and the room had 24 °C:

| | Sensor | Side of the chip | Back of the board | Sensor too low by |
|---|---|---|---|---|
| Idle | 28.0 °C | 42.9 °C | 43 °C | 15.0 °C |
| Full load for 4 minutes | 33.8 °C | 48 °C | 49 °C | 14.7 °C |
| Full load for 8 minutes | 36.0 °C | 51 °C | 50 °C | 14.5 °C |
| 2.5 minutes after the load | 32.5 °C | 49 °C | 47 °C | 15.5 °C |

The error is nearly the same at all four points, so the driver adds 15 °C (`temp1_offset`). To repeat this with another board, write 0 to `/sys/class/hwmon/hwmon*/temp1_offset` first.

The voltages come from the modem too, one sample for each command (0.75 ms). 600 samples of a steady 5 V input lay between 4.60 and 5.13 V, with an average of 4.95 V. The driver therefore takes the average of 16 samples.

**Stay away from the radio's SPI controller (`0x11a0c000`) while the modem runs.** Reading its registers without a pause, and writing the crystal trim without a pause, both stopped the modem within seconds: no more temperatures, and no answer to any command. The network over USB went on, but Linux could not switch the supplies of the board any more. Only a restart helps.

## WiFi

`radio_watch.py` pings the router 10 times per second and lists the times without an answer. It also lists network searches, and moments in which the whole system stood still, because both look like a bad connection.

    sudo python3 radio_watch.py -t 120

This is how the regular WiFi pauses were found. Nearly all lost packets were in gaps of 1.45 seconds, 32 seconds apart, and each gap began with a search for networks:

       3.21 s  no WiFi answer for 1445 ms
       3.32 s  WiFi: scan started

Without a search, and without Bluetooth, no packet was lost, and an answer took 4 to 6 ms on average.

During a download the pings wait in the router's queue. With music and a download at the same time they took 5 seconds, so the pauses listed then say little about the radio.

### The access point

The firmware in the chip's ROM has no access point mode. Its text says `Compiled for mode: BSS/IBSS STA`, it handles no association request, and the role that the manufacturer's driver sets (`WID_MAC_ROLE`) changes only one bit of a hardware register. So the driver brings its own code, `wland_ap_fw.S`.

**How new code gets into the chip.** Two settings read and write its memory: an address goes to WID `0x201E`, then 4 bytes are read from or written to WID `0x201F`. Nothing is signed. A unit at `0x20040000` replaces single words of the ROM, here by jumps into the new code. It has 32 places, the manufacturer's corrections use 15. RAM from `0x110340` to `0x114000` is free.

**What the code does.** It builds on the ad hoc mode, which already sends beacons, answers searches and keeps a list of other devices:

- It answers authentication and association, and changes the addresses and marks in the frames from "ad hoc" to "access point".
- It gives the chip's encryption unit one key per device and one for everybody. The WPA2 handshake itself runs on the board, in `wpa_supplicant`.
- It keeps up to 20 packets for devices that sleep, 12 for one of them, and announces them in the beacon.
- It repairs a fault in the ROM's list of timers, which froze the chip soon after any ad hoc network started.

**Lost packets.** The ROM throws a packet from Linux away when fewer than 8 of its 32 buffers are free. It counts them at `0x10AC48`. The new code keeps such a packet and tries again. As a client the chip lost none in a comparison at full load (14 Mbit/s), so there the ROM stays as it is.

**The receiver.** Two of its registers decide what it hears, `23h` (gain) and `25h` (from which level on a signal counts as a packet). WID `0x1B` takes the number of the register and WID `0x1C` the value. Careful: reading WID `0x1C` returns a copy in RAM, not what the register really holds.

With `25h` = 0, the manufacturer's start value, the access point missed most of the short confirmations that a laptop sent at 6 to 54 Mbit/s, although every packet had arrived: of 150 pings at 54 Mbit/s all were answered, but the chip believed that 89 had failed. It then sends everything again and falls back to slow rates. Full load for some seconds, median of three, and broken frames without any load:

| `25h` | Laptop | Phone | Broken frames per second |
|---|---|---|---|
| 00h (manufacturer) | 3.8 Mbit/s | 7.4 Mbit/s | 1582 |
| **07h (the chip's default)** | 11.7 Mbit/s | 7.9 Mbit/s | 362 |
| 0Ch | 11 to 13 Mbit/s | 4.8 Mbit/s | 19 |
| 10h | 11 to 13 Mbit/s | 2.5 Mbit/s | 21 |
| 1Fh | hears nothing | hears nothing | 0 |

As a client, a correction by the manufacturer changes both registers with the signal strength of the router, for example to `23h` = 03h and `25h` = 0Ah at -41 dBm. It keeps the pair at `0x110170`. After the connection the low gain stayed, and an access point that was started then heard nothing at all. So the driver sets both registers when an access point starts (16h and 07h) and returns to the manufacturer's start values when it stops. Client, access point, client and so on: before, the access point was deaf in 3 of 3 cases, now it hears in 3 of 3.

**How to see whether it hears.** The chip counts at `0x10A08C`, 13 numbers of 32 bits: sent, sent to everybody, failed, repeated, repeated several times, received twice, CTS received, CTS missing, confirmation missing, received, received for everybody, broken, and sent packets of Linux. On a busy channel the number of broken frames grows by some hundred per second. If it stands still, the receiver is deaf. The number of beacons at `0x101BB4` grows by 10 per second.

**Two faults of the driver** that also hit the client, and are corrected:

- A program that was killed while it waited for the chip stopped all commands until the next restart (`command was not sent in time`). In a test, a program that read the chip's memory without a pause was killed 50 times. Before, 38 commands were lost, now none.
- The chip learned its MAC address only when it started. NetworkManager changes the address while it searches. If the chip started in such a moment, WPA2 failed from then on.

**Distance.** With a phone that was carried away from the board, at full load:

| Signal | 25h = 07h | 25h = 00h |
|---|---|---|
| -36 to -40 dBm | 9.9 Mbit/s | 10.4 Mbit/s |
| -46 to -50 dBm | 10.2 Mbit/s | 10.3 Mbit/s |
| -51 to -55 dBm | 10.2 Mbit/s | 9.2 Mbit/s |
| -56 to -60 dBm (3 readings) | 8.5 Mbit/s | 9.8 Mbit/s |

A slow SD card can make NetworkManager look broken: it waits until its files are written, and that took up to 24 seconds while the system log kept the card busy. The image therefore keeps the logs in RAM and [copies them to the card](../README.md#system-log) once a day and at shutdown. It moves the files of the systemd log. A copy of all logs took 1.4 to 3 seconds. systemd's own way, `journalctl --flush`, took 25 seconds for 3500 lines, because it writes each line anew.

**An open fault.** In one start of the board, a phone was refused five times although its password was right. It joined, the board sent the first message of the WPA2 handshake four times, and no answer reached Linux. All later starts worked. To find it again, a USB WiFi adapter was moved into its own network namespace (`iw phy PHY set netns name cl`) and joined the board's access point with `wpa_supplicant`:

- after 14 restarts of the board, in 7 of them without NetworkManager's saved state, as on a new card
- after 47 restarts of only the WiFi chip, which also clear its memory, with Bluetooth and CPU load at random

All 61 joined. Not the cause: a wrong password, the phone's random address, damaged code in the chip (9 starts compared word by word), a device that sleeps, and NetworkManager's random address. Worth reading if it happens again: the counters at `0x10A08C` before and after an attempt. If "received" grows, the chip heard the answer and dropped it. If it does not, the phone never answered.

**Restarting only the WiFi chip.** This takes 2 seconds instead of a minute for the whole board, and also clears the chip's memory. Bluetooth is in the same chip and must be off. The 5 V of the USB port dip for a moment, so an Ethernet adapter loses its connection for about 3 seconds:

    cd /sys/bus/platform/drivers/rda-mmc; P=$(ls /sys/bus/i2c/devices/*/wifi_power | head -1)
    echo 20a60000.mmc > unbind; echo 0 > $P; sleep 1; echo 1 > $P; sleep 0.2; echo 20a60000.mmc > bind

Run it from a script (`nohup`), not over the WiFi that it switches off. Repeated while NetworkManager was running, it showed that the chip did not start in 3 of 14 cases (`resumed on timeout`, `failed to start up chip`), because `wlan0` was visible before the chip was ready. In 8 of the 14, and in all later ones, a second program opened `wlan0` and searched for networks as soon as it appeared. Since the driver shows `wlan0` only after the start of the chip, 35 of 35 such starts worked.

### USB WiFi adapters

Each adapter was a hotspot at channel 6, the RTL8812AU also at channel 36. A phone next to the board downloaded a file of 20 MB of random data from `python3 -m http.server`. The counters come from `nstat` and `iw dev NAME station dump`. Use a new file name for each download, or the phone takes the file from its cache.

| | MT7601U | RT3070 | AR9271 | RTL8812AU |
|---|---|---|---|---|
| Networks found | 27 to 39 | not counted | not counted | 31 |
| Download at 2.4 GHz | no hotspot | 545 to 560 kB/s | 615 kB/s | 751 kB/s, limited to 13 dBm |
| Download at 5 GHz | | | | 809 kB/s |
| TCP packets sent again | | 557 to 595 of 13,800 | 2 of 13,822 | 0 of 13,822 at 5 GHz, 26 of 13,834 at 2.4 GHz |

A download says nothing about a phone that sleeps. For that, its screen was switched off, and `ping -c 60 -i 0.7` sent single packets. This found the missing beacons of the RTL8812AU:

| RTL8812AU | Answers | Half of them within | 90% within | Beacon errors |
|---|---|---|---|---|
| Before the fix | 36 of 60 | 83 ms | 691 ms | 68 |
| After it | 52 and 54 of 60 | 111 and 93 ms | 234 and 146 ms | 0 |

A PC still found the network without beacons, because the adapter answers active searches. So a network in the list does not prove that it sends beacons. The proof was the adapter's memory: the chip writes a number for each beacon into the header stored with it, and that number now grows by 10 per second.

With the final kernel, a phone that was awake answered 39 of 40 pings. To test the shared connection without a second adapter, two network namespaces on the board took the places of the phone and of a server: the answer came back, and the server saw only the board's address.

The same adapter took more power than the port could give. `ping -f -s 1400 -l 8` for 8 to 12 seconds, at 2.4 GHz, with the board supplied by a PC:

| Limit of the transmit power | `VBUS_ERROR` | Sent |
|---|---|---|
| none | 2 of 2 times | |
| 16 dBm | 1 of 1 | |
| 13 dBm | 0 of 1, and none in a download of 20 MB | 423 kB/s, and as much received |
| 10 dBm | 0 of 1 | 418 kB/s, and as much received |

## Bluetooth

While music plays, `radio_watch.py` also shows how evenly Bluetooth sends. The chip reports each packet that the other device has received, so a pause in these reports is a pause on the air. Music in the usual quality (SBC, 44.1 kHz) is a steady 165 packets per second. A speaker's own buffer hides short pauses.

`bt_speed.py ADDRESS` measures the highest speed in one direction. The music must be stopped for it.

WiFi and Bluetooth take turns on one antenna. `bt_split.py` changes the length of the turns while everything runs. The turns are in slots of 625 µs, Bluetooth first:

| Turns with data | Bluetooth's highest speed | Typical longest pause | WiFi download while music plays |
|---|---|---|---|
| 112/160 (RDA) | 44 kB/s | 110 ms, all the time | not measured |
| 224/16 | 88 kB/s | 40 ms | almost nothing |
| 96/96 | 55 kB/s | 76 ms | 50 to 180 kB/s |
| 64/64 | 59 kB/s | 54 ms | 55 to 100 kB/s |
| 64/48 | 66 kB/s | 55 ms | 40 kB/s |
| **48/48** | 63 kB/s | 49 ms | 64 kB/s |

The pauses are those at the highest speed. A single pause of up to 200 ms can happen with every setting.

Music needs 44 kB/s. 48/48 was chosen because of a second test: WiFi data that arrives in bursts, as from an internet radio station, can stop Bluetooth for 0.2 to 0.6 seconds. In 70 seconds this happened 6 times with 48/48 and 14 times with 64/64. The reason is not known. WiFi's power saving, the player and the WiFi firmware's own settings for Bluetooth (`WID_PTA_PARAMETER`) make no difference.

The turns without data are 16/48. With them, WiFi reached about 550 kB/s next to a silent speaker, as much as without Bluetooth.

**Voice.** With RDA's settings, the chip says that it takes 0 voice packets (`SCO MTU: 180:0` in `hciconfig`): it sends the voice of a headset to its PCM pins. With bit 7 in the first byte of the setting 0x15 it takes 8, and the voice goes over HCI. This was measured with a headset that offers both codecs:

| Codec | Packets from the microphone | Result |
|---|---|---|
| CVSD, 8 kHz | 133 per second with 60 samples | all sound there, no clicks at the borders of the packets |
| mSBC, 16 kHz | 133 per second with 60 bytes | not one frame header of the codec in 2100 packets |

The mSBC packets contain smooth waves of 16 bit samples instead of codec data: the chip runs its CVSD decoder over them, with each of the four voice settings that were tried (0x0003, 0x0063, 0x0043 and 0x0023). The chip marks all voice packets as lost, also the good ones, so ignore that mark.

## USB

A card reader with an SD card was read for minutes at a time, past the kernel's cache:

    dd if=/dev/sdb of=/dev/null bs=2M count=100 iflag=direct
    dmesg | grep -c -E 'three-strikes|reset .* USB device|I/O error'

"Three strikes" means that the controller got no valid answer three times in a row and gave up.

| | High speed (480 Mbit/s) | Full speed (12 Mbit/s) |
|---|---|---|
| Speed | 1.7 to 4.4 MB/s, at times near zero | 0.9 to 1.0 MB/s |
| Three strikes | 5 to 18 per minute, even without a transfer | 0 in 7.5 minutes |
| Failed reads | 2 of 40 in 45 seconds | 0 of 203 (400 MB) |

The typical hang at high speed: the reader gets a command, but its confirmation is lost. The controller sends the command again, while the reader already waits to deliver the data. After up to 4.5 seconds the controller gives up, and the kernel resets the reader.

These made no difference: WiFi or Bluetooth off, the CPU's speed, the PHY's clock (register 0x8c), `HS_EOF1`, and the settings of the USB PLL, also those of RDA's later chips. The USB clock itself is right to about 10 ppm.

One PLL value (register 0x89 = 0x7441) stopped the errors on an idle port, but also nearly all transfers. An idle port is not enough of a test.

All of that is about the USB-A port. With the board as a USB device of a PC, on the micro USB connector, high speed had no errors. The network was measured through SSH, the serial port with random data and checksums (26 transfers of up to 2 MB, half of them while the CPU was busy, and 13 at high speed; all arrived unchanged):

| | Full speed | High speed |
|---|---|---|
| Network to the board | 631 kB/s | 994 kB/s |
| Network from the board | 308 kB/s | 1562 kB/s |
| Serial port to the board | 540 kB/s | 2000 kB/s |
| Serial port to the PC | 700 kB/s | 9000 kB/s |
| Keyboard, mouse | one report every 8 ms, 2 ms | not measured |

Test the serial port with more than 100 kB at once. Before the fix in `musb`, smaller amounts arrived complete, but of 300 kB between 6 and 128 packets of 64 bytes were missing.

The webcam was tested with `v4l2-ctl --stream-mmap --verbose` from the package `v4l-utils`, which marks damaged pictures. The driver's own counters are in `/sys/kernel/debug/usb/uvcvideo/*/stats`. At full speed, all 1350 pictures of the last test were complete. In a dark room the same camera sent 1.6 to 3.8 pictures per second instead of 6 and 15, all complete. In 2 of about 80 tests the kernel logged `broken !rx_reinit` from the USB driver, probably for a packet that was still on its way when the video stopped. No picture was damaged.

After the error `Babble` the port stayed dead. It appeared 3 times within two minutes after a SR9700 had been plugged in, and never in the 58 starts of the port and resets after that. Later it came again while a mouse was pulled out: the contact broke and closed three times within half a second (register `DEVCTL`, read every 2 ms), and the error came right after that. So a bad contact is the likely cause. The driver restarted the port, and the next device worked. Switching the 5 V off for 0.1 to 9 ms gave a `VBUS_ERROR` each time, never a `Babble`, and the driver restarted the port. After six such errors in a short time it pauses for 30 seconds and starts again.

A weak supply was imitated by a small program that switches the 5 V off again every millisecond (GPIO_A17, through `/dev/mem`) for 14 seconds. The network adapter was in the port, so the test ran by itself on the board, with a timer that would have restarted it. It was done with a cable that was poor anyway.

| Case | Before | Now |
|---|---|---|
| 5 V missing for 14 s, nobody touches the port | not back after 60 s, the driver had given up | network back after 36 and 43 s |
| Port switched off and on during the pause | took 63 s | network back after 11 s |
| Port switched off during the pause | stayed off, switching it on took 29 s | stays off (checked for 35 s), network back 9 s after switching it on |
| One interruption of 0.3 s | network back after 13 s, with a kernel warning | after 7 s |

With one attempt after each pause instead of six, the port was not back after 60 seconds: on that cable 4 of 5 first attempts after a pause failed, and one of the next ones worked. With a good supply, the network was back about 3 seconds after each of 5 restarts of the port by hand.

An AirSpy Mini was the stress test for the port, because it sends without a pause: `airspy_rx -t 5 -a 3000000` into a pipe that counts the bytes. A meter in the supply line showed up to 0.8 A.

| Supply | Result |
|---|---|
| Charger, meter in the line, never below 5 V | 1.0 MB/s for 50, 45, 34 (with a busy CPU and SD card), 50 and 20 seconds; 20 of 20 short starts; worked again 5 of 5 times after `airspy_rx` had been killed, and 3 of 3 times after the port was switched off and on; no `VBUS_ERROR` |
| PC, short cable | all parts of the test ran to the end, but the serial console stopped answering after 11 seconds of the first stream |
| PC, two cables and the meter, down to 4.8 V at the meter | the AirSpy did not start: 24 times `VBUS_ERROR` in 15 seconds, then the driver switched the port off; the board kept running |

The console most likely stopped because of a loose wire at the serial adapter. It happened twice more, each time while a device was being plugged in, and the board kept running. Load, breaks and characters at wrong speeds on the line did not stop it.

When `airspy_rx` ends, the kernel logs `broken !rx_reinit` and `Rx interrupt with no errors or packet!` once or more. These are packets that were still on their way. The next start worked each time.

To see whether the few samples that arrive are good for anything, 512 of them at a time went through a Fourier transform. The receiver was tuned to five frequencies next to each other, and one signal stayed at the same place each time, so it was a real one.

## I2S

There is no documentation of the audio interface (AIF), and the vendor's drivers never use its pins, so its behaviour had to be measured. No instrument is needed for that: the input register of the GPIO bank (`0x2093000c`) shows the levels of the pins also while the audio interface uses them. A small C program that maps `/dev/mem` reads it 12 million times per second, enough to see every bit at 16 kHz (1 MHz bit clock) and most of them at 48 kHz.

- **Clock.** The audio DMA controller played from memory while its address register was read. The bit clock can come from 100 MHz or from a PLL with 24.576 MHz, which the modem firmware has already started. Divided by 8 and by 64, the second one gives exactly 48 kHz.
- **Playing.** With the settings one would expect, LRCK and DO changed at the rising edge of the bit clock. I2S devices read at that edge, so the driver inverts the clock.
- **Finding a bad wire.** A MAX98357A amplifier played noise or nothing at all. The samples read from the pins at the same time were right, and LRCK and DO changed at the falling edge of the bit clock, so the fault had to be after the pins. It was the contact of the wires, above all the ground.
- **Recording.** A microphone was connected, and the bits at pin 22 were compared with the recorded samples. With a delay of 1, the setting for I2S, each sample began one bit too early. With 2, all samples were the same: 536 of 536 at 16 kHz and 1605 of 1605 at 48 kHz.
- **Both together.** The chip can send what it plays to its own receiver (`Loopback Switch` in `amixer -c I2S`). `check-i2s.py loop`, from the [test skill](../../../.claude/skills/i96-test-kernel/scripts/check-i2s.py), plays random samples and compares them: no wrong bit at 8 to 96 kHz, nor in 45 seconds at 48 kHz while programs, the network and the SD card were busy. Only the first two samples of each playback are silent.

The reset bits of the audio interface and of its DMA controller must stay alone: a driver that used them stopped the whole board.

## I2C

An SSD1306 display (128x64) was the first real device on the 40-pin header. On both ports, 100 pictures were sent without an error, 6.7 per second at 100 kHz, and its status was read back right 50 of 50 times. The display ran on the 2.8 V of pin 35 and was bright enough.

`i2cdetect` did not find it at first, because it searches with messages without data, which the driver refused. A program that used the registers of the controller through `/dev/mem` showed what the hardware does:

| Message without data | Result |
|---|---|
| Write to the display | ACK bit there at the first look, 4000 of 4000 |
| Write to an address without a device | no ACK, 4000 of 4000, and it never came later |
| Read from the display | the bus hangs: the display sends its data right away, so there can be no STOP |

So the driver now sends empty writes, still refuses empty reads, and does not wait for a late ACK any more. A search takes 0.05 seconds instead of 11.

A wire on the wrong pin was found without touching the board: software I2C on every pair of free pins, which only ever pulls the pins low, showed on which two pins the display was.

## The camera port

There was no camera, so the board played one. Its camera pins can be GPIOs while the camera port still sees their levels. One program (`camtest play`) moves VSYNC, HREF, the pixel clock and the eight data pins like a sensor, and another one (`camtest cap`) records from `/dev/video0` and compares every byte. The two sensors are software as well: `fakecam.c` is an I2C bus with a GC2035 and an OV2640 that only answer with the right clock and the right levels at RESET and PWDN.

**Do not run this with a camera connected.** Both would drive the same pins. Build the tools on a PC with the kernel tree that `build-kernel.sh` leaves in its `WORK_DIR`, copy the folder to the board, and install `v4l-utils` there:

    make KERNEL=~/i96-build/linux-6.18.71 ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
    sudo ./camera-test.sh

It runs 53 tests in about two minutes, and all of them passed:

- All orders of Y, U and V, RGB565 and grey, with normal and with inverted signals, from 100x75 to 1600x1200, without a wrong byte.
- Pictures that are empty, too short or too long, a cable that is pulled out, a program that is too slow, and interrupts that come after the next picture has begun. A damaged picture was always marked as one, and the next one was right.
- Both sensor drivers, `v4l2-compliance`, and overlays that are unloaded during a recording.
- A recording of 1600x1200 while another program fills the RAM with random data. The camera got its memory, and the data of the program stayed right.

Small pictures with a pause of only 2 ms were recorded while the board was busy: 500 while it read the SD card, 626 with two programs that only calculate, and 535 while login sessions started and ended. All were right. Once, in some 2000 recordings and pictures of all tests, a picture was marked as damaged for a reason that was not found. Do not log in to the board during the tests, its single CPU is busy for seconds then.

Before Linux got the last 20 MB of the RAM, which the manufacturer's kernel keeps for the camera and the video decoder, they were filled with random data. Nothing had changed after a minute in which the WiFi was switched off and on, searched for networks, and the SD card was read.

The GC2035 driver writes the same values as the manufacturer's: all 265 registers were compared for each of the four sizes. The clock for the sensor was right at 13 rates from 1.6 to 50 MHz, measured by reading its pin 16384 times at known moments.

**This does not replace a camera.** The program sends about 3 MB/s, a GC2035 up to 58 (15 pictures of 1600x1200 per second). Nobody knows yet whether the port keeps up with that while the board is busy, or whether the values for the sensor give good pictures.

What the hardware does, as far as it was not clear from the manufacturer's source:

- **Its pins have a supply of their own, V_CAM.** An early test seemed to show that they work without it. RESET was an input then, and its pull-up resistor to 2.8 V fed all the pins. With RESET low, as a driver holds it, none of them worked.
- **The FIFO keeps what is left of a damaged picture** and puts it in front of the next one, whose byte counter then looks right. So the driver clears the FIFO after each picture, and a picture is only good if the FIFO is empty at its end.
- **VSYNC is only seen while the pixel clock runs.** When the clock starts, the old level can look like an empty picture.
- Data is taken over when the pixel clock rises. Bit 28 of the register at 0x28 changes that to the falling edge.

## Swap

A small C program filled its memory with pages copied from other running programs, so that they compressed like real ones. Then it read and changed one page after the other, 95 % of them in a "hot" part. It counted how many pages it got through in a second, and `/proc/vmstat` and `/sys/block/mmcblk0/stat` told what went to the card.

The compressors, with 28 MB of real memory in a `zram` device:

| | lzo | lzo-rle | lz4 | zstd |
|---|---|---|---|---|
| Compressed to | 40 % | 41 % | 42 % | 30 % |
| Store | 31 MB/s | 30 MB/s | 31 MB/s | 8 MB/s |
| Load | 80 MB/s | 85 MB/s | 84 MB/s | 26 MB/s |

A program that uses 210 MB, 110 MB of it often, on a board with 221 MB. Linux read one page at a time from the swap, except in the last row:

| | Pages per second | Written to the card |
|---|---|---|
| zswap with lzo | 112,000 | 0 MB |
| zswap with lzo-rle | 59,000 | 0 MB |
| zswap with zstd | 4,100 | 0 MB |
| zswap with lzo, and its shrinker | 680 | 13 MB |
| No zswap | did not finish, SSH did not answer | 80 MB |

These are single runs, and the numbers vary a lot from run to run: with the settings of the first row, two later runs gave 17,000 and 56,000. The differences to the last three rows are large enough to count, the one between lzo and lzo-rle is not.

`vm.page-cluster` is how many neighbours Linux fetches with each swapped page. The default of 8 pages gave 2 and 458 pages per second, one page at a time 17,000 and 56,000. The image therefore sets it to 0, which means one page.

With 270 MB in use, everything was slow (at most 140 pages per second). zswap makes the memory go further, but does not replace it.

## SD card

Programs that install packages, and also Docker, write a little and then wait for the card, many times over. `sd_writes.py` measures that. This is the result of the tested card, which is sold as class 10:

       size  fastest   median  slowest ms    MB/s
       4 KB     53.7    103.6    104.4      0.05
      16 KB     54.2     54.4    207.6      0.25
      64 KB     57.2     57.4    161.2      0.91
     512 KB     97.9     98.9    162.9      4.65

Nearly every write takes 50 or 100 ms longer than its data needs. The pause comes from the card: it accepts the first 512 bytes at once and then reports that it is busy. The pause was the same at a bus clock of 25, 12.5 and 6.25 MHz, and also after `fstrim`. Sometimes this card stood still for seconds: once it was busy for 5.8 seconds to write 304 kB, and once NetworkManager waited 10.8 seconds for one `fsync`, during which `nmcli` got no answer. No other card was measured, so compare yours before you blame the board.

## What led to wrong results

- **One measurement per setting.** WiFi's speed changes by a factor of two from one moment to the next. Switch between the settings several times (A, B, A, B) and compare the averages.
- **A silent serial console.** It looked as if the board had frozen under load, but its log (`journalctl -b -1` after the restart) showed that every test had run to the end. That only works after a loss of power if the log is [written to the SD card all the time](../README.md#system-log). Look there before you search for a crash, and press the serial wires firmly into place.
- **A phone as the other side.** It shares its own radio between WiFi and Bluetooth, and added pauses of 70 ms to every result. A speaker does not.
- **A distant server.** Over one WiFi network, a server on another continent sent less than 10 kB/s even without Bluetooth. Check each server without Bluetooth first.
- **Downloads of a few seconds.** Much of that time is the slow start of the connection. Read the interface's counters over a longer time instead, as `radio_watch.py` does.
- **Switching the chip off while a device is connected.** Some devices then end the next connection after about 20 seconds. Disconnect first.
- **A log file on the SD card.** A test sometimes reported that no picture arrived. The program that sends the pictures had started up to 16 seconds late, because its output went to a file on the slow SD card. Write such files to `/run`, which is in RAM.
