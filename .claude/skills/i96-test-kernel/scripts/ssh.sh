#!/bin/bash
# Run a command on the board over SSH, with the image's default password:
#
#   I96_HOST=<address> ssh.sh COMMAND
#
# I96_USER and I96_PASSWORD replace root / orangepi. Host keys are not checked:
# every freshly flashed card creates new ones. Use it only in your own network.
[ -n "${I96_ASKPASS:-}" ] && { echo "${I96_PASSWORD:-orangepi}"; exit; }
: "${I96_HOST:?set it to the address of the board}"
export I96_ASKPASS=1 SSH_ASKPASS SSH_ASKPASS_REQUIRE=force DISPLAY="${DISPLAY:-x}"
SSH_ASKPASS=$(realpath "$0")
exec ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
	-o PubkeyAuthentication=no -o ConnectTimeout=10 "${I96_USER:-root}@$I96_HOST" "$@"
