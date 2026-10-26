#!/bin/bash
#
# Build the Orange Pi i96 kernel (zImage + modules) the way the OrangePi
# build system does: the official OrangePiRDA kernel with this repository's
# OrangePiRDA/kernel overlay, i96_linux_defconfig and the original Linaro
# 2012.02 toolchain.
#
#   .github/scripts/build-kernel.sh [OUTPUT_DIR]      (default: ./out)
#
# Needs git, make, gcc, bc, perl and the 32-bit runtime the toolchain was
# built for (Debian/Ubuntu: lib32z1 libc6-i386 lib32stdc++6). Sources are
# kept in WORK_DIR (default: ./build) between runs.

set -euo pipefail

KERNEL_REPO=https://github.com/orangepi-xunlong/OrangePiRDA_kernel.git
KERNEL_REV=0844fd6fb5851d644b7af8380975f425c64428e6	# master
TOOLCHAIN_REPO=https://github.com/orangepi-xunlong/toolchain.git
TOOLCHAIN_REV=0e3c31bc8d01553e2bec8adb926d65f1b29ae8a1	# arm-linux-gnueabi-1.13.1

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$(realpath -m "${1:-$ROOT/out}")
WORK=$(realpath -m "${WORK_DIR:-$ROOT/build}")
JOBS=${JOBS:-$(nproc)}

# fetch REPO REV DIR: shallow checkout of a single commit
fetch() {
	if [ "$(git -C "$3" rev-parse HEAD 2>/dev/null)" != "$2" ]; then
		rm -rf "$3"
		git init -q "$3"
		git -C "$3" fetch -q --depth 1 "$1" "$2"
		git -C "$3" checkout -q FETCH_HEAD
	fi
}

fetch "$KERNEL_REPO" "$KERNEL_REV" "$WORK/OrangePiRDA_kernel"
fetch "$TOOLCHAIN_REPO" "$TOOLCHAIN_REV" "$WORK/toolchain"
CROSS_COMPILE=$WORK/toolchain/gcc-linaro-1.13.1-2012.02-x86_64_arm-linux-gnueabi/bin/arm-linux-gnueabi-

if ! "${CROSS_COMPILE}gcc" --version >/dev/null 2>&1; then
	echo "error: the i386 toolchain does not run;" \
	     "install lib32z1 libc6-i386 lib32stdc++6" >&2
	exit 1
fi

# A tree without .git, otherwise the release string gets a "+" suffix
KSRC=$WORK/linux
rm -rf "$KSRC"
mkdir -p "$KSRC"
git -C "$WORK/OrangePiRDA_kernel" archive HEAD | tar -x -C "$KSRC"
cp -R "$ROOT/OrangePiRDA/kernel/." "$KSRC/"

kmake() {
	make -C "$KSRC" ARCH=arm CROSS_COMPILE="$CROSS_COMPILE" \
	     HOSTCFLAGS=-fcommon "$@"
}

kmake i96_linux_defconfig
kmake -j"$JOBS" zImage modules
RELEASE=$(kmake -s --no-print-directory kernelrelease)
case $RELEASE in
*+) echo "error: unexpected release string $RELEASE" >&2; exit 1 ;;
esac

STAGE=$WORK/modules
rm -rf "$STAGE"
kmake INSTALL_MOD_PATH="$STAGE" modules_install
rm -f "$STAGE/lib/modules/$RELEASE/build" "$STAGE/lib/modules/$RELEASE/source"

rm -rf "$OUT"
mkdir -p "$OUT"
cp "$KSRC/arch/arm/boot/zImage" "$OUT/zImage"
cp "$KSRC/.config" "$OUT/config-$RELEASE"
tar -C "$STAGE" --owner=0 --group=0 -czf "$OUT/modules-$RELEASE.tar.gz" lib
(cd "$OUT" && sha256sum zImage "config-$RELEASE" "modules-$RELEASE.tar.gz" > SHA256SUMS)

echo "Built $RELEASE:"
ls -l "$OUT"
