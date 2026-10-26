#!/bin/bash
#
# Build the Orange Pi i96 release image (Debian bullseye server) the way the
# OrangePi build system's "Build Release Image" option does, without its
# menus: the official OrangePiRDA U-Boot, kernel and external files with this
# repository's OrangePiRDA overlay. The kernel is built by build-kernel.sh in
# the background while the root filesystem is assembled under qemu.
#
#   sudo .github/scripts/build-image.sh [OUTPUT_DIR]      (default: ./out)
#
# Needs root, build-kernel.sh's requirements and qemu-user-static,
# binfmt-support, debootstrap and libarchive-tools. Sources and the
# debootstrap base tarball are kept in WORK_DIR (default: ./build).

set -euo pipefail

UBOOT_REPO=https://github.com/orangepi-xunlong/OrangePiRDA_uboot.git
UBOOT_REV=5ee06c1afb7cf1b01c47117b823744e58af1ea74	# master
EXTERNAL_REPO=https://github.com/orangepi-xunlong/OrangePiRDA_external.git
EXTERNAL_REV=21df4248d03072afe626c408ec9246a3a9524c02	# master

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/out}")
WORK=$(realpath -m "${WORK_DIR:-$REPO/build}")

source "$HERE/fetch.sh"

step() { echo "==> $* ($(date +%T))"; }

if [ "$(id -u)" != 0 ]; then
	echo "error: needs root (chroot, mounts)" >&2
	exit 1
fi
if [ ! -e /proc/sys/fs/binfmt_misc/qemu-arm ]; then
	echo "error: no qemu-arm binfmt handler; install qemu-user-static" \
	     "binfmt-support" >&2
	exit 1
fi

mkdir -p "$WORK/cache"

# The kernel takes minutes, the root filesystem much longer
step "kernel build started in the background, log: $WORK/kernel.log"
WORK_DIR=$WORK bash "$HERE/build-kernel.sh" "$WORK/kernel-out" \
	> "$WORK/kernel.log" 2>&1 &
kernel_pid=$!

step "fetching U-Boot and external files"
fetch "$UBOOT_REPO" "$UBOOT_REV" "$WORK/OrangePiRDA_uboot"
fetch "$EXTERNAL_REPO" "$EXTERNAL_REV" "$WORK/OrangePiRDA_external"

# Lay out OrangePiRDA as OrangePi_Build does, with the overlay on top. The
# kernel tree is the one build-kernel.sh builds.
P=$WORK/OrangePiRDA
rm -rf "$P"
mkdir -p "$P/uboot" "$P/external"
git -C "$WORK/OrangePiRDA_uboot" archive HEAD | tar -x -C "$P/uboot"
git -C "$WORK/OrangePiRDA_external" archive HEAD | tar -x -C "$P/external"
cp -R "$REPO/OrangePiRDA/scripts" "$REPO/OrangePiRDA/uboot" \
      "$REPO/OrangePiRDA/external" "$P/"

# What scripts/build.sh and its menus set for OrangePi i96, Build Release
# Image, Debian Bullseye, Server
ROOT=$P
UBOOT=$ROOT/uboot
BUILD=$ROOT/output
LINUX=$WORK/linux
EXTER=$ROOT/external
SCRIPTS=$ROOT/scripts
DEST=$BUILD/rootfs
UBOOT_BIN=$BUILD/uboot
SOURCES=OFCL
METHOD=download
UNTAR="bsdtar -xpf"
CORES=$(nproc --ignore=1)
PLATFORM=OrangePiRDA
BOARD=i96
ARCH=arm
CHIP=RDA
TOOLS=$WORK/toolchain/gcc-linaro-1.13.1-2012.02-x86_64_arm-linux-gnueabi/bin/arm-linux-gnueabi-
KERNEL_NAME=linux3.10.62
DISTRO=bullseye
OS=debian
IMAGETYPE=server
TYPE=0

# The build system's functions expect build.sh's "set -e" only
set +u +o pipefail
source "$SCRIPTS/lib/general.sh"
source "$SCRIPTS/lib/compilation.sh"
source "$SCRIPTS/lib/distributions.sh"
source "$SCRIPTS/lib/build_image.sh"

# Reuse the debootstrap base tarball of an earlier run
cp -l "$WORK"/cache/*.tar.gz "$EXTER/" 2>/dev/null || true

step "preparing the base root filesystem"
prepare_env
[ -e "$WORK/cache/$(basename "$TARBALL")" ] || cp "$TARBALL" "$WORK/cache/"
trap 'cleanup; kill $kernel_pid 2>/dev/null || true' EXIT

step "installing packages under qemu"
# dpkg's fsync calls only slow the emulated install down; not shipped
echo force-unsafe-io > "$DEST/etc/dpkg/dpkg.cfg.d/build-unsafe-io"
prepare_rootfs_server
rm -f "$DEST/etc/dpkg/dpkg.cfg.d/build-unsafe-io"

step "waiting for the kernel"
if ! wait "$kernel_pid"; then
	tail -n 40 "$WORK/kernel.log"
	echo "error: kernel build failed" >&2
	exit 1
fi

step "installing kernel modules and presets"
server_setup

step "building U-Boot"
if [ -e /usr/include/sha1.h ]; then
	# U-Boot's host tools would pick up libmd's sha1.h instead of their own
	mkdir -p "$WORK/hostcc"
	cp "$UBOOT/include/sha1.h" "$WORK/hostcc/"
	printf '#!/bin/sh\nexec gcc -I%s "$@"\n' "$WORK/hostcc" > "$WORK/hostcc/gcc"
	chmod +x "$WORK/hostcc/gcc"
	MAKEFLAGS="HOSTCC=$WORK/hostcc/gcc" compile_uboot
else
	compile_uboot
fi

step "creating the image"
mkdir -p "$BUILD/kernel"
cp "$WORK/kernel-out/zImage" "$BUILD/kernel/"
build_image

rm -rf "$OUT"
mkdir -p "$OUT"
cp "$BUILD"/images/*.tar.xz "$WORK"/kernel-out/zImage "$WORK"/kernel-out/config-* \
   "$WORK"/kernel-out/modules-*.tar.gz "$OUT/"
(cd "$OUT" && sha256sum -- * > SHA256SUMS)
step "done"
ls -l "$OUT"
