Kernel `@RELEASE@` for the Orange Pi i96 Legendary Debian image: `zImage`, its modules and its config. See the changelog in the README for what changed.

### Install on a running board

Install the modules before the kernel. The WiFi and USB Ethernet drivers load from `/lib/modules/@RELEASE@`, so a kernel without its modules boots with no network.

```sh
base=https://github.com/@REPO@/releases/download/@TAG@
wget $base/zImage $base/modules-@RELEASE@.tar.gz $base/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS

tar -xzf modules-@RELEASE@.tar.gz -C /
depmod -a @RELEASE@

mount /dev/mmcblk0p1 /mnt          # BOOT partition; skip if already mounted
cp /mnt/zImage /mnt/zImage.orig
cp zImage /mnt/zImage
sync && umount /mnt && reboot
```

After the reboot `uname -r` prints `@RELEASE@`. To go back, copy `zImage.orig` over `zImage` on the BOOT partition, from the board or, if it does not boot, from another Linux machine.
