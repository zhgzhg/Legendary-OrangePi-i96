# Sourced by the build scripts.

# fetch REPO REV DIR: shallow checkout of a single commit
fetch() {
	if [ "$(git -C "$3" rev-parse HEAD 2>/dev/null)" != "$2" ]; then
		rm -rf "$3"
		git init -q "$3"
		git -C "$3" fetch -q --depth 1 "$1" "$2"
		git -C "$3" checkout -q FETCH_HEAD
	fi
}
