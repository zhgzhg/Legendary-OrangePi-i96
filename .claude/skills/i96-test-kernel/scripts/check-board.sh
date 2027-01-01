# Runs on the board and prints what tells a good start from a bad one:
#
#   console.py run - < check-board.sh          (serial console)
#   ssh.sh bash -s < check-board.sh            (network)
#
# It prints no addresses, so its output can be quoted anywhere.
echo "kernel    $(uname -rv)"
echo "arguments $(cat /proc/cmdline)"
echo "system    $(timeout 60 systemctl is-system-running --wait), up $(cut -d. -f1 /proc/uptime) s"
systemctl --failed --no-legend --plain
echo "modules   $(lsmod | tail -n +2 | wc -l) loaded, $(dmesg | grep -c 'Unknown symbol\|disagrees about version') errors"
for d in /sys/bus/usb/devices/*-*; do
	[ -e "$d/idVendor" ] && echo "usb       $(cat "$d/idVendor"):$(cat "$d/idProduct") at $(cat "$d/speed") Mbit/s"
done
for d in /sys/class/udc/*; do
	[ -e "$d" ] && echo "usb       device mode, $(cat "$d/state"), $(cat "$d/current_speed")"
done
for d in /sys/class/net/[ew]*; do
	[ -e "$d" ] || continue
	n=$(basename "$d"); echo "network   ${n%%[0-9a-f][0-9a-f]:*} $(cat "$d/operstate")" | sed 's/enx[0-9a-f]*/enx.../'
done
echo "bluetooth $(rfkill list bluetooth 2>/dev/null | sed -n 's/.*Soft blocked: //p' | sed 's/yes/off/; s/no/on/')"
echo "cpu       $(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq 2>/dev/null) kHz"
for d in /sys/class/hwmon/hwmon*; do
	case $(cat "$d/name") in
	rda8810pl) echo "voltages  $(cat "$d/in0_input") mV input, $(cat "$d/in1_input") mV battery rail" ;;
	cpu_thermal)
		t=$(cat "$d/temp1_input" 2>/dev/null)
		if [ "$t" ]; then t="$((t / 1000)) C"; else t="no temperature yet, it comes 2 minutes after the start"; fi
		echo "chip      $t" ;;
	esac
done
echo "swap      $(swapon --show=NAME,SIZE,USED --noheadings | xargs), zswap $(cat /sys/module/zswap/parameters/enabled 2>/dev/null)"
echo "problems in the kernel log:"
dmesg | grep -iE 'oops|BUG:|WARNING:|panic|call trace|I/O error|EXT4-fs error|mmc.*(error|timeout)|VBUS_ERROR|three-strikes|reset full|tx timeout|Unknown symbol|modem (handshake|down)|v_usb|Failed to initialize' |
	grep -v 'Command line\|panic=' | cut -c1-160 | sort -k2 | uniq -c -f1 | head -20
exit 0
