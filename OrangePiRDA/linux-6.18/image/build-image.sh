#!/bin/bash
#
# Build a Debian 13 (trixie) SD card image for the Orange Pi i96 with Linux 6.18.
#
#   sudo ./build-image.sh KERNEL_DIR BASE_IMAGE OUTPUT_IMAGE
#
# KERNEL_DIR   holds zImage-6.18, config-6.18 and modules/<release>/
# BASE_IMAGE   an unpacked release image of this project; its bootloader and
#              modem firmware are reused
#
# Needs root, debootstrap, qemu-user-static with binfmt support and Debian's
# archive keys (KEYRING). The Debian base is kept in WORK_DIR for later runs.

set -euo pipefail

SUITE=trixie
MIRROR=${MIRROR:-http://deb.debian.org/debian}
KEYRING=${KEYRING:-/usr/share/keyrings/debian-archive-keyring.gpg}
# WiringPi and a Python GPIO library for this board. Paths of local copies work too.
WIRINGOP=${WIRINGOP:-https://github.com/zhgzhg/WiringOP-i96}
WIRINGOP_COMMIT=3eb58f744c8606eccbaf87b4996907b8be94c95a
OPIGPIO=${OPIGPIO:-https://github.com/Farnsworth9qc/OPi.GPIO}
OPIGPIO_COMMIT=cf89713bf16656ac7769905ca4baf6037e77634a
HERE=$(cd "$(dirname "$0")" && pwd)
[ $# = 3 ] || { sed -n '3,13s/^# \{0,1\}//p' "$0"; exit 2; }
KERNEL=$(realpath "$1"); BASE=$(realpath "$2"); OUT=$(realpath -m "$3")
WORK=$(realpath -m "${WORK_DIR:-build-$SUITE}")
ROOT=$WORK/rootfs

step() { echo "==> $* ($(date +%T))"; }

[ "$(id -u)" = 0 ] || { echo "error: needs root (chroot, mounts)" >&2; exit 1; }
[ -e /proc/sys/fs/binfmt_misc/qemu-arm ] || { echo "error: no qemu-arm binfmt handler" >&2; exit 1; }
# Mounts made below go away with this namespace, whatever happens
[ -n "${IN_NS:-}" ] || IN_NS=1 exec unshare --mount --propagation private bash "$0" "$@"

mkdir -p "$WORK"
if [ ! -e "$WORK/base.tar" ]; then
	step "Debian base system"
	rm -rf "$ROOT"
	debootstrap --arch=armhf --keyring="$KEYRING" $SUITE "$ROOT" "$MIRROR"
	tar -C "$ROOT" --xattrs --xattrs-include='*' -cf "$WORK/base.tar.part" .
	mv "$WORK/base.tar.part" "$WORK/base.tar"
fi
rm -rf "$ROOT"; mkdir -p "$ROOT"
tar -C "$ROOT" --xattrs --xattrs-include='*' -xpf "$WORK/base.tar"

step "settings"
rm -f "$ROOT/etc/apt/sources.list"
(cd "$HERE/overlay" && find . -type f) | while read -r f; do
	case $f in */sbin/*) mode=755 ;; *) mode=644 ;; esac
	install -D -m $mode "$HERE/overlay/$f" "$ROOT/$f"
done

step "packages"
mount -t proc proc "$ROOT/proc"
mount -t sysfs sys "$ROOT/sys"
mount -t devpts pts "$ROOT/dev/pts"
mount -t tmpfs tmp "$ROOT/tmp"
rm -f "$ROOT/etc/resolv.conf"; cp -L /etc/resolv.conf "$ROOT/etc/resolv.conf"
# Do not start services, and do not wait for the disk after each file
printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"; chmod 755 "$ROOT/usr/sbin/policy-rc.d"
echo force-unsafe-io > "$ROOT/etc/dpkg/dpkg.cfg.d/build"
sed 's/#.*//' "$HERE/packages" > "$ROOT/tmp/packages"
source_of() { # URL COMMIT NAME
	rm -rf "$WORK/$3"; git clone -q "$1" "$WORK/$3"; mkdir "$ROOT/tmp/$3"
	git -C "$WORK/$3" archive "$2" | tar -C "$ROOT/tmp/$3" -xf -
}
source_of "$WIRINGOP" "$WIRINGOP_COMMIT" wiringop
source_of "$OPIGPIO" "$OPIGPIO_COMMIT" opigpio
cat > "$ROOT/tmp/setup" <<'SETUP'
#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
echo "locales locales/locales_to_be_generated multiselect en_US.UTF-8 UTF-8" | debconf-set-selections
echo "locales locales/default_environment_locale select en_US.UTF-8" | debconf-set-selections
apt-get -q update
apt-get -qy dist-upgrade
apt-get -qy install --no-install-recommends $(cat /tmp/packages)
apt-get -qy autoremove --purge
apt-get clean
(cd /tmp/wiringop && ./build OrangePi_i96) > /tmp/wiringop.log 2>&1 || { tail -20 /tmp/wiringop.log; exit 1; }
pip install -q --use-pep517 --no-index --no-deps --no-build-isolation --break-system-packages --root-user-action=ignore /tmp/opigpio

groupadd -rf gpio
groupadd -rf spi
useradd -m -u 1000 -s /bin/bash orangepi
for g in sudo adm audio video plugdev netdev dialout gpio i2c spi; do
	if getent group $g > /dev/null; then usermod -aG $g orangepi; fi
done
echo 'root:orangepi' | chpasswd
echo 'orangepi:orangepi' | chpasswd
# Only Debian's own kernels accept the signature of the other file
update-alternatives --set regulatory.db /lib/firmware/regulatory.db-upstream
systemctl enable grow-rootfs.service ssh-hostkeys.service swapfile.service i96-overlays.service i96-log-in-ram.service i96-initial-setup-ap.service
SETUP
chroot "$ROOT" /bin/bash /tmp/setup
rm -f "$ROOT/usr/sbin/policy-rc.d" "$ROOT/etc/dpkg/dpkg.cfg.d/build"
umount "$ROOT/tmp" "$ROOT/dev/pts" "$ROOT/sys" "$ROOT/proc"

step "clean up what belongs to the build machine"
rm -f "$ROOT/etc/resolv.conf" "$ROOT"/etc/ssh/ssh_host_* "$ROOT"/var/log/{bootstrap,dpkg,alternatives}.log
rm -rf "$ROOT"/var/log/apt/* "$ROOT"/var/cache/debconf/*-old
find "$ROOT/var/lib/apt/lists" -type f -delete
# Empty, not missing: every board then makes its own at the first boot
: > "$ROOT/etc/machine-id"; rm -f "$ROOT/var/lib/dbus/machine-id"
mkdir -p "$ROOT/media/boot" "$ROOT/etc/i96-overlays"

step "kernel"
REL=$(ls "$KERNEL/modules")
mkdir -p "$ROOT/usr/lib/modules"
cp -r --no-preserve=ownership "$KERNEL/modules/$REL" "$ROOT/usr/lib/modules/"
chroot "$ROOT" depmod "$REL"

step "boot partition"
B=$WORK/boot; rm -rf "$B"; mkdir -p "$B"
install -m 644 "$KERNEL/zImage-6.18" "$KERNEL/config-6.18" "$HERE/../boot/boot.cmd" "$B/"
# The vendor U-Boot's script parser is simple: keep comments out of the script
grep -vE '^[[:space:]]*(#|$)' "$B/boot.cmd" > "$ROOT/tmp/boot.cmd"
chroot "$ROOT" mkimage -C none -A arm -T script -d /tmp/boot.cmd /tmp/boot.scr > /dev/null
install -m 644 "$ROOT/tmp/boot.scr" "$B/"; rm "$ROOT/tmp/boot.cmd" "$ROOT/tmp/boot.scr"
dd if="$BASE" of="$WORK/p1.base" bs=512 skip=4096 count=102400 status=none
debugfs -R "dump /modem.bin $B/modem.bin" "$WORK/p1.base" 2> /dev/null
[ -s "$B/modem.bin" ] || { echo "error: no modem.bin in $BASE" >&2; exit 1; }
rm -f "$WORK/p1.img" "$WORK/p2.img" "$WORK/new.img"
# Only features that the vendor U-Boot's ext2 code was tested with
mke2fs -q -t ext2 -b 4096 -I 256 -N 12800 -L BOOT \
	-O none,ext_attr,resize_inode,dir_index,filetype,sparse_super,large_file \
	-d "$B" "$WORK/p1.img" 50M

step "root partition"
SIZE=$(($(du -sm --apparent-size "$ROOT" | cut -f1) * 11 / 10 + 400))
mke2fs -q -t ext4 -b 4096 -L rootfs -E stride=2,stripe-width=1024 -d "$ROOT" "$WORK/p2.img" ${SIZE}M
e2fsck -fn "$WORK/p1.img" > /dev/null
e2fsck -fn "$WORK/p2.img" > /dev/null

step "image"
truncate -s $((52 + SIZE))M "$WORK/new.img"
printf 'label: dos\nstart=4096, size=102400, type=83\nstart=106496, type=83\n' | sfdisk -q "$WORK/new.img"
# The bootloader sits between the partition table and the first partition
dd if="$BASE" of="$WORK/new.img" bs=512 skip=1 seek=1 count=4095 conv=notrunc status=none
dd if="$WORK/p1.img" of="$WORK/new.img" bs=1M seek=2 conv=notrunc status=none
dd if="$WORK/p2.img" of="$WORK/new.img" bs=1M seek=52 conv=notrunc,sparse status=none
mkdir -p "$(dirname "$OUT")"; mv "$WORK/new.img" "$OUT"
rm -f "$WORK/p1.base" "$WORK/p1.img" "$WORK/p2.img"
step "done"
echo "$SUITE $(cat "$ROOT/etc/debian_version"), kernel $REL, $(du -sm "$ROOT" | cut -f1) MB of files, $(chroot "$ROOT" dpkg-query -W | wc -l) packages"
ls -l "$OUT"
