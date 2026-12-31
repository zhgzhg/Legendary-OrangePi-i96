---
name: i96-serial-console
description: Work with the Orange Pi i96 board over its serial console - run commands and get their exact output, copy files, read the boot log, stop in U-Boot, start a kernel from memory. Use this skill whenever something has to be done or looked up on the real board, whenever the user says the board is on, plugged in, restarted, hanging or not booting, and before writing any own pyserial, PuTTY or terminal script for it, even if the user does not mention the serial port.
---

# Serial console of the Orange Pi i96

The serial console is the only connection that always works: before the network is up, in U-Boot, and when a kernel crashes. `scripts/console.py` handles its difficulties. It needs Python 3 with `pyserial` on the PC.

## Start the recorder once

    python .claude/skills/i96-serial-console/scripts/console.py record

Run it as a **background task** and leave it running. It owns the serial port and writes everything the board prints to `out/console/board.log`. A serial port has one owner, so all other commands go through this process. It finds the port by itself if there is only one USB serial adapter; otherwise add `--port`. It survives a sleeping PC and an unplugged adapter.

Start it before the user switches the board on: the log of the start is often what you need, and it cannot be had afterwards.

`console.py status` tells whether a recorder is running. If the port is busy although none is, another terminal program has it open: ask the user to close it.

## Commands

Below, `console.py` stands for the full call as above. Add `-h` for the options.

| Command | What it does |
|---|---|
| `run 'COMMAND'` | logs in if needed, runs the command, prints its exact output (stdout and stderr), returns its exit code |
| `run - < script.sh` | the same for a script, without quoting problems |
| `put LOCAL REMOTE`, `get REMOTE LOCAL` | copies a small file, about 1 to 2 kB/s, checked with MD5 |
| `wait REGEX --timeout S` | waits for **new** output, for example `'login:'` after a restart |
| `tail [LINES]` | the end of the log, for looking only |
| `key ctrl-c` | types one key, also `enter`, `ctrl-d`, `esc`, `space` |
| `uboot ['LINE' ...]` | restarts the board, stops at the U-Boot prompt and runs these commands there; `boot` as the last one starts Linux |
| `ramboot IMAGE [--args '...']` | restarts and starts a kernel from memory, the SD card stays as it is |

Exit code 255 means that the tool failed, not the command; the message says why. A command takes 1 to 2 seconds, so put several questions into one `run`. Use one command at a time: there is only one console. For more than about 100 kB use the network (skill `i96-test-kernel`).

The login is the image's default, `root` / `orangepi`. If the user changed the password, ask them to set `I96_PASSWORD` themselves; do not ask for the password in the conversation, and do not write it into a file.

## The console loses characters

At 921600 baud without flow control the board drops characters, in Linux and in U-Boot. The result usually still looks plausible. Once `7fe0003f` arrived as `73f`, was copied into a test, and the SD card "failed" until two power cycles later.

- `run`, `put` and `get` are safe. They number the lines, add checksums, and ask again for damaged ones.
- **Never copy a value from `tail`, `wait` or `board.log`** into a command, a document or a conclusion. Get it with `run`, or from the source code.
- In U-Boot there are no checksums, so the output of `uboot` can be damaged. Read a value several times, as `ramboot` does.
- One strange line in the log proves nothing. Look again with `run 'dmesg'`.

## U-Boot and starting from memory

`ramboot` is the safe way to try a kernel: when it fails, the next start uses the card again. It takes the boot steps from `OrangePiRDA/linux-6.18/boot/boot.cmd`, so there is no second copy of them to get wrong. IMAGE is the `zImage-6.18` that `build-kernel.sh` makes, with the device tree appended. Sending it takes about 90 seconds.

- It replaces `rootwait` with `rootwait=15` and keeps `panic=10`. A kernel that does not find the card then restarts by itself. With a plain `rootwait` it waits for ever.
- The modules still come from the card. They must be from the same build, see the skill `i96-test-kernel`.
- `uboot` and `ramboot` restart Linux for this. If Linux does not answer, use `--power-cycle` and ask the user to switch the power off and on.
- Load the modem firmware only once per start. A second time stops the modem, and then USB, WiFi and Bluetooth get no power (`modem handshake failed` in `dmesg`). `boot` loads it, so do not run `mdcom_loadm` before it.
- Do not leave the board in U-Boot when you are done: `uboot boot`.
- This U-Boot is from 2012: no `saveenv`, no `env import`. Keys sent before its first message jam its receiver, which is why the tool waits for that message.

## What only a person can do

A silent console is no proof that the board hangs. It has happened that the console alone stopped, three times, while the board finished its tests. A loose serial wire was the likely cause, so ask the user to press the wires into place first. If the network still answers, use SSH; otherwise start the board again and read `journalctl -b -1` first.

Nothing can reset a board that hangs: the serial driver ignores BREAK, so SysRq does not work, and the power supply is not controllable. Before you risk a hang, use `ramboot` with its automatic restart. When you need hands, collect everything into one request: "please unplug the adapter, plug in the card reader, then switch the power off and on". Say what you expect to see, and have the recorder running first.
