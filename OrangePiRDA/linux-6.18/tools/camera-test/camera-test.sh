#!/bin/bash
# Tests the drivers of the camera port without a camera, on the board, as root:
# a program sends pictures on the pins of the port and another one checks what
# arrives. Takes about two minutes. NEVER run it with a camera connected: both
# would drive the same pins.
cd "$(dirname "$0")" || exit 1
overlays=/sys/kernel/config/device-tree/overlays
examples=/usr/local/share/i96-overlays
fakecam=/sys/kernel/debug/fakecam
tmp=$(mktemp -d -p /run); failed=0
trap 'clean; rm -rf "$tmp"' EXIT

clean() {
	local o; for o in "$overlays"/fake-*; do [ ! -d "$o" ] || i96-overlay unload "$(basename "$o")"; done
	rmmod ov2640 gc2035 fakesensor fakecam rda_camera 2> /dev/null
}
load() { # overlay, then parameters of the module fakesensor
	local i; lsmod | grep -q ^fakecam || insmod ./fakecam.ko
	modprobe rda-camera; [ "$1" = fake-gc2035 ] || [ "$1" = fake-ov2640 ] || insmod ./fakesensor.ko "${@:2}"
	i96-overlay load "$tmp/$1.dts" > /dev/null
	# usually under a second, but once it took 6, right after a kernel installation
	for i in {1..200}; do [ ! -e /dev/video0 ] || break; sleep .1; done; sleep .1
}
report() { # title, 0 if good, details
	if [ "$2" = 0 ]; then echo "ok      $1"; else echo "FAILED  $1: $3"; failed=$((failed + 1)); fi
}
counts() { sed -n 's/^RESULT: \([0-9]*\) good, \([0-9]*\) marked as errors, \([0-9]*\) DAMAGED.*/\1 \2 \3/p' "$tmp/log"; }
streaming() { local i; for i in {1..500}; do ! grep -qs streaming "$tmp/log" || break; sleep .02; done; }
counters() { v4l2-ctl --log-status > /dev/null 2>&1; dmesg | grep -o "pictures: .*" | tail -1; }
run() { # title, expected "good errors damaged", options of cap, options of play
	local i p; rm -f "$tmp/log"
	./camtest play $4 n=0 keep=1 > /dev/null	# a camera between two pictures
	timeout 30 ./camtest cap q=1 timeout=1500 $3 > "$tmp/log" 2>&1 & p=$!
	streaming
	./camtest play $4 > /dev/null; wait $p
	[ "$(counts)" = "$2" ]; report "$1" $? "$(counts) $(tail -1 "$tmp/log") $(counters)"
}
late() { # title, expected, what the interrupts miss ("n first last short lack", see fakecam.c)
	local p; timeout 30 ./camtest cap q=1 timeout=500 n=3 > "$tmp/log" 2>&1 & p=$!; sleep .15
	echo "$3" > $fakecam/play_irqoff; ./camtest play n=3 first=1 > /dev/null; wait $p
	[ "$(counts)" = "$2" ]; report "$1" $? "$(counts)"
}

[ ! -e /dev/video0 ] || { echo "disconnect the webcam or camera first"; exit 1; }
modprobe rda-camera || exit 1
cp fake-sensor.dts "$tmp"
sed 's/\(vsync-active\|hsync-active\|pclk-sample\) = <1>/\1 = <0>/' fake-sensor.dts > "$tmp/fake-inverted.dts"
for i in gc2035 ov2640; do
	sed -e '/^&camera {/i &pinmux_b { fake_pins: fake-pins { pinctrl-single,bits = <0x0 0xffe000 0xfff000>; }; };' \
	    -e 's/^&camera {/&\n\tpinctrl-0 = <\&fake_pins>;/' \
	    -e 's/^&i2c1 {/\&{\/} { fakebus { compatible = "i96-test,camera-bus";/' -e '$a };' "$examples/$i.dts" > "$tmp/fake-$i.dts"
done
dmesg -C

for o in fake-sensor fake-inverted; do
	p=; [ $o = fake-sensor ] || p="vlow=1 hlow=1 pfall=1"
	while read -r code order fmt bpp name; do
		load $o code=$code; run "$name, $o" "3 0 0" "n=3 fmt=$fmt bpp=$bpp" "n=3 fmt=$fmt bpp=$bpp order=$order $p"
		i96-overlay unload $o; rmmod fakesensor
	done <<- END
		0x2008 0 0 2 YUYV
		0x2009 1 0 2 YVYU
		0x2006 2 0 2 UYVY
		0x2007 3 0 2 VYUY
		0x1008 0 1 2 RGB565, low byte first
		0x1007 2 1 2 RGB565, high byte first
		0x2001 0 2 1 GREY
	END
done

load fake-sensor
for s in "640 480" "1600 1200" "100 75" "162 120" "2048 16"; do
	set -- $s; run "$1x$2" "2 0 0" "w=$1 h=$2 n=2" "w=$1 h=$2 n=2"
done
# The memory for the pictures belongs to other programs until a recording starts
touch "$tmp/hold"; python3 -uc '
import os, sys, time
free = int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) >> 10
r = os.urandom(1 << 20); data = lambda i: r[i * 4096:] + r[:i * 4096]
ram = [data(i) for i in range(free - 30)]; print("full")
while os.path.exists(sys.argv[1]): time.sleep(.1)
print(sum(b != data(i) for i, b in enumerate(ram)), "damaged")' "$tmp/hold" > "$tmp/ram" 2>&1 & p=$!
for i in {1..300}; do ! grep -q full "$tmp/ram" || break; sleep .1; done
i=$(awk '/^CmaFree/ { print int($2 / 1024) }' /proc/meminfo); [ "$i" -lt 10 ]; report "other programs use the memory for the pictures" $? "$i MB are free"
run "1600x1200 with full RAM" "2 0 0" "w=1600 h=1200 n=2 timeout=9000" "w=1600 h=1200 n=2"
rm "$tmp/hold"; wait $p; grep -q "^0 damaged" "$tmp/ram"; report "their data is still right" $? "$(tail -1 "$tmp/ram")"
run "one picture too short" "4 1 0" "n=5" "n=5 short=2"
run "one picture too long" "4 1 0" "n=5" "n=5 long=2"
run "one picture empty" "4 0 0" "n=4" "n=5 short=2 lines=120"
run "a program that is too slow" "4 0 0" "n=4 bufs=2 hold=100" "n=50 blank=5000"
run "unplugged during the third one" "2 0 0" "n=3" "n=3 cut=2"
run "plugged in again" "3 0 0" "n=3" "n=3"
./camtest play n=100000 blank=3000 > /dev/null & player=$!; sleep .2
timeout 30 ./camtest cap n=1 restart=150 rnd=20000 q=1 timeout=500 > "$tmp/log" 2>&1
[ "$(counts)" = "151 0 0" ]; report "151 starts at random moments" $? "$(counts)"
./camtest cap n=4 rd=1 > "$tmp/log"; [ "$(grep -c ", 0 wrong bytes" "$tmp/log")" = 4 ]; report "read()" $? "$(tail -1 "$tmp/log")"
v4l2-ctl --set-fmt-video=width=160,height=120,pixelformat=YUYV --stream-mmap --stream-count=3 --stream-to="$tmp/out" > /dev/null 2>&1
[ "$(stat -c %s "$tmp/out")" = $((3 * 160 * 120 * 2)) ]; report "v4l2-ctl" $? "wrong size"
{ kill $player; wait $player; } 2> /dev/null
late "an interrupt comes late" "3 0 0" "3 1 1"
for i in 1 3 64 960; do late "an interrupt comes late after a picture without its last $i bytes" "2 1 0" "2 1 1 0 $i"; done
echo 1 > /sys/module/fakesensor/parameters/fail
./camtest cap n=1 2>&1 | grep -q "STREAMON: Input/output error"; report "the sensor does not start" $?
echo 0 > /sys/module/fakesensor/parameters/fail; clean

for i in fake-sensor fake-gc2035 fake-ov2640; do for j in 1 2 3; do
	load $i; rm -f "$tmp/log"; ./camtest cap w=640 h=480 n=1000 timeout=3000 > "$tmp/log" 2>&1 & p=$!; streaming
	i96-overlay unload $i; wait $p; clean; grep -q "STREAMOFF: No such device" "$tmp/log" && [ ! -e /dev/video0 ] && ! lsmod | grep -q ^rda_camera
	report "$i is unloaded during a recording, $j" $? "$(tail -1 "$tmp/log")"
done; done

load fake-gc2035; run "GC2035, 640x480" "3 0 0" "w=640 h=480 n=3" "w=640 h=480 n=3"
i=$(timeout 60 v4l2-compliance 2> /dev/null | grep "^Total"); [[ $i = *"Failed: 0, Warnings: 0" ]]; report "v4l2-compliance" $? "$i"; clean
load fake-ov2640; run "OV2640, 176x144" "3 0 0" "w=176 h=144 n=3" "w=176 h=144 n=5 vlow=1"; clean
for i in gc2035 ov2640; do
	i96-overlay load "$examples/$i.dts" > /dev/null; sleep 1; i96-overlay unload $i
	dmesg | grep -q "$i 0-00.*\(no answer\|Product ID error\)"; report "$i without a camera" $?
done
clean
i=$(grep -lx v_cam /sys/class/regulator/*/name); [ "$(cat "${i%name}state")" = disabled ]; report "the supply is off afterwards" $?
# The kernel prints this harmless one if a driver starts while an overlay is loaded
! dmesg | grep -EA1 "WARNING: CPU|Oops|BUG|lockdep" | grep -v "^--\|Don't multithread\|fw_devlink_refresh_fwnode"; report "no kernel warning" $?
echo "$failed failed"; [ $failed = 0 ]
