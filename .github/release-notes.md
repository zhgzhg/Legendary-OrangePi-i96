Debian Bullseye (11) server image for the Orange Pi i96 with kernel `@RELEASE@`. See the [changelog](https://github.com/@REPO@/blob/@TAG@/CHANGELOG.md) for what changed.

### New install

`@IMAGE@` contains `@IMG@`. Extract it and write it to a microSD card, on Windows for example with 7-Zip and balenaEtcher, or on Linux:

```sh
tar -xJf @IMAGE@
sudo dd if=@IMG@ of=/dev/sdX bs=4M conv=fsync status=progress
```

Log in as `orangepi` / `orangepi` or `root` / `orangepi` and change both passwords.

### Kernel only, on a running board

`zImage` and `modules-@RELEASE@.tar.gz` update the kernel of an existing install. Install the modules before the kernel: the WiFi and USB Ethernet drivers load from `/lib/modules/@RELEASE@`, so a kernel without its modules boots with no network.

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
