# Orange Pi i96 boot script for the vendor U-Boot, which has neither
# "env import" nor "saveenv".
#
# Boots Linux 6.18 by default. To boot the 3.10 kernel instead, create a file
# named "boot-3.10" with some text in it on this partition, or stop U-Boot
# with a key and run:   setenv kernel 3.10; run bootcmd

setenv rootargs "root=/dev/mmcblk0p2 rootwait rootfstype=ext4 panic=10 loglevel=8"

if ext2load mmc 0:1 83000000 boot-3.10; then
	setenv kernel 3.10
fi

# The modem firmware controls supplies such as the one of the USB PHY
ext2load mmc 0:1 ${modem_addr} modem.bin
mdcom_loadm ${modem_addr}
mdcom_check 1

if test "x${kernel}" = "x3.10"; then
	setenv bootargs "${rootargs} console=ttyS0,921600 consoleblank=0"
	ext2load mmc 0:1 ${initrd_addr} uInitrd
	ext2load mmc 0:1 ${kernel_addr} zImage
	bootz ${kernel_addr} ${initrd_addr}
else
	# These are the pad settings of the 3.10 kernel with WiFi up, as found by
	# the pantavisor/meta-orangepi-i96 project. Linux 6.18 only sets the pins
	# of the 40-pin header itself.
	mw.l 11a09008 7fe0003f
	mw.l 11a0900c 000210fc
	mw.l 11a09010 3f00033f
	mw.l 11a09018 14040040
	mw.l 11a0901c 006e4524
	setenv bootargs "${rootargs} console=ttyRDA2,921600 earlycon"
	ext2load mmc 0:1 ${kernel_addr} zImage-6.18
	bootz ${kernel_addr}
fi

# Recompile with:
# mkimage -C none -A arm -T script -d boot.cmd boot.scr
