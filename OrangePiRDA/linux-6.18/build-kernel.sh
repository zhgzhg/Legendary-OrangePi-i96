#!/bin/bash
#
# Build Linux 6.18 for the Orange Pi i96: the official source, the patches
# listed in "series" and i96_defconfig.
#
#   ./build-kernel.sh [OUTPUT_DIR]      (default: ./kernel)
#
# OUTPUT_DIR gets zImage-6.18 (with the device tree appended, as the vendor
# U-Boot needs it), config-6.18 and modules/<release>/. image/build-image.sh
# takes it as its KERNEL_DIR.
#
# Needs curl, patch, make, gcc, bison, flex, bc, the libssl and libelf headers,
# and an ARM compiler (Debian/Ubuntu: gcc-arm-linux-gnueabihf). The source is
# kept in WORK_DIR (default: ./build-6.18) between runs.

set -euo pipefail

VERSION=6.18.71
SHA256=d11c81147c62c5e79497a5b21c53e157cc76ffca768b677f52d8433664896536

HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(realpath -m "${1:-kernel}")
WORK=$(realpath -m "${WORK_DIR:-build-6.18}")
JOBS=${JOBS:-$(nproc)}
CROSS_COMPILE=${CROSS_COMPILE:-arm-linux-gnueabihf-}
SRC=$WORK/linux-$VERSION

mkdir -p "$WORK"
TAR=$WORK/linux-$VERSION.tar.xz
[ -e "$TAR" ] || curl -fL -o "$TAR" "https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-$VERSION.tar.xz"
echo "$SHA256  $TAR" | sha256sum -c --quiet

rm -rf "$SRC"
tar -C "$WORK" -xf "$TAR"
while read -r p; do
	patch -d "$SRC" -p1 -s --no-backup-if-mismatch < "$HERE/patches/$p"
done < "$HERE/series"
cp "$HERE/i96_defconfig" "$SRC/arch/arm/configs/"

# The names keep the build machine's user and host out of the kernel
kmake() {
	make -C "$SRC" ARCH=arm CROSS_COMPILE="$CROSS_COMPILE" LOCALVERSION= \
	     KBUILD_BUILD_USER=legendary KBUILD_BUILD_HOST=orangepi-i96 "$@"
}

kmake -s i96_defconfig
kmake -s -j"$JOBS" zImage modules dtbs
RELEASE=$(kmake -s --no-print-directory kernelrelease)

STAGE=$WORK/modules
rm -rf "$STAGE"
kmake -s INSTALL_MOD_PATH="$STAGE" INSTALL_MOD_STRIP=1 modules_install
rm -f "$STAGE/lib/modules/$RELEASE/build" "$STAGE/lib/modules/$RELEASE/source"

mkdir -p "$OUT"
rm -rf "$OUT/modules"
mkdir "$OUT/modules"
cp -r "$STAGE/lib/modules/$RELEASE" "$OUT/modules/"
cat "$SRC/arch/arm/boot/zImage" \
    "$SRC/arch/arm/boot/dts/unisoc/rda8810pl-orangepi-i96.dtb" > "$OUT/zImage-6.18"
cp "$SRC/.config" "$OUT/config-6.18"

echo "Built $RELEASE, $(find "$OUT/modules" -name '*.ko' | wc -l) modules:"
ls -l "$OUT"
