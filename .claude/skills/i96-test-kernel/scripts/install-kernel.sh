#!/bin/bash
# Install a kernel on the running board over SSH, restart it and check it:
#
#   I96_HOST=<address> install-kernel.sh KERNEL_DIR    (the output of build-kernel.sh)
#   I96_HOST=<address> install-kernel.sh --undo        (back to the kernel before)
#
# The kernel and the modules are always replaced together. The previous ones
# stay on the card as zImage-6.18.old and /lib/modules/<release>.old.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
board() { bash "$HERE/ssh.sh" "$@"; }

before=$(board cat /proc/sys/kernel/random/boot_id)
if [ "${1:?give the folder of the kernel}" = --undo ]; then
	board 'set -e
		cd /media/boot; [ -e zImage-6.18.old ]
		new=$(cat zImage-6.18.release); old=$(cat zImage-6.18.old.release)
		mv /lib/modules/$new /lib/modules/$new.undone
		mv /lib/modules/$old.old /lib/modules/$old
		rm -rf /lib/modules/$new.undone
		mv zImage-6.18.old zImage-6.18; mv zImage-6.18.old.release zImage-6.18.release
		sync'
else
	cd "$1"
	release=$(ls modules)
	[ -e zImage-6.18 ] && [ "$(wc -w <<< "$release")" = 1 ]
	sums=$(mktemp); trap 'rm -f "$sums"' EXIT
	find zImage-6.18 modules -type f -exec md5sum {} + | sed 's/ \*/  /' > "$sums"
	# Everything is copied and checked before the first installed file changes
	tar -czf - zImage-6.18 modules | board 'rm -rf /root/new-kernel; mkdir /root/new-kernel && tar -C /root/new-kernel -xzf - --no-same-owner'
	board 'cd /root/new-kernel && md5sum -c --quiet -' < "$sums"
	board "set -e; new=$release"'
		cd /root/new-kernel
		boot=/media/boot
		old=$(cat $boot/zImage-6.18.release 2>/dev/null || uname -r)
		cp zImage-6.18 $boot/zImage-6.18.new; cmp zImage-6.18 $boot/zImage-6.18.new
		rm -rf /lib/modules/$old.old /lib/modules/$new.new
		cp -r modules/$new /lib/modules/$new.new
		mv /lib/modules/$old /lib/modules/$old.old
		[ ! -e /lib/modules/$new ] || rm -rf /lib/modules/$new
		mv /lib/modules/$new.new /lib/modules/$new
		depmod -a $new
		mv $boot/zImage-6.18 $boot/zImage-6.18.old; echo $old > $boot/zImage-6.18.old.release
		mv $boot/zImage-6.18.new $boot/zImage-6.18; echo $new > $boot/zImage-6.18.release
		cd /; rm -rf /root/new-kernel; sync'
fi
echo "Installed, restarting"
board 'systemd-run -q --on-active=1 systemctl reboot'
for i in $(seq 60); do
	sleep 2
	now=$(board cat /proc/sys/kernel/random/boot_id 2>/dev/null) && [ "$now" != "$before" ] && break
	[ "$i" -lt 60 ] || { echo "The board did not come back, look at its serial console" >&2; exit 1; }
done
board bash -s < "$HERE/check-board.sh"
