#!/bin/bash
# Check the connection to the board, in under a minute:
#
#   I96_HOST=<address> check-network.sh
#
# Normal with an SR9700 / QF9700 adapter: no loss, 1 ms, about 500 kB/s in
# both directions (0.75 MB/s without SSH), no errors, the data unchanged.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
board() { bash "$HERE/ssh.sh" "$@"; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
size=$((8 * 1024 * 1024))
errors='cd /sys/class/net; for i in e* usb*; do [ -e $i ] || continue; cat $i/statistics/{rx_errors,tx_errors,rx_dropped}; done | paste -sd" "'

board true
before=$(board "$errors")
case $(uname -s) in
MINGW* | MSYS*) ping -n 20 "$I96_HOST" | tail -4 ;;
*) ping -c 20 "$I96_HOST" | tail -2 ;;
esac
head -c $size /dev/urandom > "$tmp/up"
want=$(md5sum < "$tmp/up" | cut -c1-32)
report() { # NAME START SUM
	ms=$((($(date +%s%N) - $2) / 1000000))
	[ "$3" = "$want" ] && r=unchanged || r=DAMAGED
	echo "$1: $((size / ms)) kB/s, data $r"
}
s=$(date +%s%N); sum=$(board 'cat > /dev/shm/check; md5sum < /dev/shm/check | cut -c1-32' < "$tmp/up"); report "to the board" "$s" "$sum"
s=$(date +%s%N); board 'cat /dev/shm/check; rm /dev/shm/check' > "$tmp/down"; report "from the board" "$s" "$(md5sum < "$tmp/down" | cut -c1-32)"
echo "rx errors, tx errors, rx dropped: before $before, after $(board "$errors")"
