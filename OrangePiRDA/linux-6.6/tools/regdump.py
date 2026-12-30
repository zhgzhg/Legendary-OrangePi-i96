#!/usr/bin/env python3
"""Dump the RDA8810PL registers that matter for USB host mode (read-only).

Run as root on both kernels and diff the output:
    python3 regdump.py > regs-$(uname -r).txt
Registers with read side effects (MUSB interrupt status, FIFOs) are skipped.
"""
import ctypes
import mmap
import os

WORDS = (
    ("pads", 0x11A09000, 0x80),
    ("gpioC", 0x11A08000, 0x20),
    ("apsys", 0x20900000, 0x100),
    ("gpioA", 0x20930000, 0x40),
    ("gpioB", 0x20931000, 0x20),
    ("gpioD", 0x20932000, 0x20),
    ("musb-phy", 0x20400080, 0x20),
)
MUSB = 0x20400000
MUSB_BYTES = (("FADDR", 0x00), ("POWER", 0x01), ("INTRUSBE", 0x0B),
              ("TESTMODE", 0x0F), ("DEVCTL", 0x60), ("CONFIGDATA?", 0x1F),
              ("EPINFO", 0x78), ("RAMINFO", 0x79), ("LINKINFO", 0x7A),
              ("VPLEN", 0x7B), ("HS_EOF1", 0x7C), ("FS_EOF1", 0x7D),
              ("LS_EOF1", 0x7E))
MUSB_HALVES = (("INTRTXE", 0x06), ("INTRRXE", 0x08), ("HWVERS", 0x6C))

fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)


def read(addr, ctype):
    page = addr & ~(mmap.PAGESIZE - 1)
    m = mmap.mmap(fd, mmap.PAGESIZE, mmap.MAP_SHARED,
                  mmap.PROT_READ | mmap.PROT_WRITE, offset=page)
    return ctype.from_buffer(m, addr - page).value


print("kernel", os.uname().release)
for name, base, size in WORDS:
    for off in range(0, size, 4):
        print("%-9s %08x %08x" % (name, base + off,
                                  read(base + off, ctypes.c_uint32)))
for name, off in MUSB_BYTES:
    print("musb      %-11s %02x" % (name, read(MUSB + off, ctypes.c_uint8)))
for name, off in MUSB_HALVES:
    print("musb      %-11s %04x" % (name, read(MUSB + off, ctypes.c_uint16)))
