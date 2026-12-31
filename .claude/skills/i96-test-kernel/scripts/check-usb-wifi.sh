#!/bin/bash
# Check a USB WiFi adapter. Run it on the board as root:
#
#   check-usb-wifi.sh                 driver, modes, search for networks
#   check-usb-wifi.sh ap [CHANNEL]    start the hotspot "i96-hotspot" (channel 6)
#   check-usb-wifi.sh clients         who is connected, how well, how fast
#   check-usb-wifi.sh limit [DBM]     limit the transmit power (13 dBm), until
#                                     the adapter is plugged in again; only rtw88
#   check-usb-wifi.sh stop            stop the hotspot and delete its profile
#
# Prints no names or addresses of networks and devices, only their number.
# The one exception is the password of the test hotspot.
set -u
NAME=i96-hotspot
mask() { sed -E 's/([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}/<mac>/g; s/wlx[0-9a-f]{12}/wlx.../g'; }

dev=
for d in /sys/class/net/*/phy80211; do
	n=${d%/phy80211}
	case $(readlink -f "$n/device/subsystem") in */usb) dev=${n##*/} ;; esac
done
if [ -z "$dev" ]; then
	echo "no USB WiFi interface; USB devices:"
	lsusb | grep -v 'Linux Foundation' | cut -d' ' -f6-
	dmesg | grep -iE 'usb|firmware' | tail -12 | mask
	exit 1
fi
intf=$(readlink -f "/sys/class/net/$dev/device"); usb=${intf%/*}
phy=$(basename "$(readlink -f "/sys/class/net/$dev/phy80211")")

case ${1:-info} in
info)
	echo "adapter   $(cat "$usb/idVendor"):$(cat "$usb/idProduct") $(cat "$usb/product" 2>/dev/null), $(cat "$usb/speed") Mbit/s, wants $(cat "$usb/bMaxPower")"
	echo "driver    $(basename "$(readlink -f "$intf/driver")")"
	echo "modes     $(iw phy "$phy" info | sed -n '/Supported interface modes/,/^\t[^\t]/{s/^\t\t \* //p}' | paste -sd, | sed 's/,/, /g')"
	echo "channels  $(iw phy "$phy" info | grep -cE '\* 2[0-9.]+ MHz.*dBm') at 2.4 GHz, $(iw phy "$phy" info | grep -cE '\* 5[0-9.]+ MHz.*dBm') at 5 GHz"
	ip link set "$dev" up
	for i in "$dev" wlan0; do
		for try in 1 2 3; do r=$(iw dev "$i" scan 2>&1) && break; sleep 2; done
		echo "networks  $(grep -c '^BSS ' <<< "$r") found by $i, strongest $(sed -nE 's/.*signal: (-[0-9]+).*/\1/p' <<< "$r" | sort -n | tail -1) dBm" | mask
	done
	echo "kernel log:"; dmesg | grep -iE "$(basename "$(readlink -f "$intf/driver")")|$phy|firmware|usb 1-1|musb" | tail -15 | mask ;;
ap)
	# NetworkManager does not answer while it waits for the SD card
	for try in 1 2 3 4 5; do nmcli general status > /dev/null 2>&1 && break; sleep 2; done
	nmcli -g NAME con show | grep -qx "$NAME" && nmcli con delete "$NAME" > /dev/null
	pass=$(tr -dc 'a-z2-9' < /dev/urandom | head -c 10)
	ch=${2:-6}; band=bg; [ "$ch" -le 14 ] || band=a
	nmcli con add type wifi ifname "$dev" con-name "$NAME" autoconnect no ssid "$NAME" \
		802-11-wireless.mode ap 802-11-wireless.band $band 802-11-wireless.channel "$ch" \
		wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.pmf 1 \
		wifi-sec.psk "$pass" ipv4.method shared ipv6.method disabled > /dev/null
	nmcli -w 40 con up "$NAME" 2>&1 | mask
	iw dev "$dev" info | grep -E 'type|channel' | sed 's/^\t/  /'
	echo "network $NAME, password $pass" ;;
clients)
	iw dev "$dev" station dump | grep -E '^Station|signal:|bitrate|failed|retries|connected time' | mask ;;
limit)
	q=$(( ${2:-13} * 4 ))		# in steps of 0.25 dBm, for each range of channels
	iw phy "$phy" set sar_specs 0 0:$q 1:$q 2:$q 3:$q && echo "limited to ${2:-13} dBm" ;;
stop)
	nmcli con delete "$NAME" | mask ;;
*)
	sed -n '2,11s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
