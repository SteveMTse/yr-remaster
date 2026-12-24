#!/bin/bash
# Build a disk image that installs YR Remaster on its owner's other Macs: the app, and the game's
# files from this account's content folder, the classic archives and the HD art, with a script that
# puts them where the game looks for them. It holds files from his own copy of the game, so it is for
# his own Macs only: it stays out of git and is never put online (D-249).
#
# Usage: platform/macos/make-dmg.sh APP CONTENT DMG
#   APP      a packaged app, such as "build/YR Remaster.app"
#   CONTENT  the account's content folder, ~/Library/Application Support/OpenRA/Content, which
#            must hold yr; yr-hd, the HD art, goes in too where it is there
#   DMG      the disk image to write, which must not exist yet, such as "build/dist/YR Remaster.dmg"
# It needs a Mac whose disk images work, as hdiutil attaches the image to check it.
set -euo pipefail

usage() {
	sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

fail() {
	echo "make-dmg: $*" >&2
	exit 1
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# != 3)); then
	usage >&2
	exit 2
fi
app=${1%/}
content=${2%/}
dmg=$3
here=$(cd "$(dirname "$0")" && pwd)
name=$(basename "$app")

[[ $name == *.app && -d $app/Contents/MacOS ]] || fail "$app is not an app"
# The signatures of the app's .NET libraries lie in their extended attributes, which a copy that
# leaves those out drops: the app would then be "not signed at all" on the next Mac.
codesign --verify --deep --strict "$app" || fail "$app is not signed whole"
[[ -d $content/yr ]] || fail "$content has no yr: install the game's files first"
[[ ! -e $dmg && ! -L $dmg ]] || fail "$dmg exists already"
mkdir -p "$(dirname "$dmg")"

# The image is made and checked in a folder of this run's own beside DMG, on the same volume, with the
# stage it is made from: the copy of the game's files stays beside the image, never in the system's
# temporary folder. The image takes DMG's name only once it has passed, so a run cut off by a kill or
# a power cut leaves no image under that name, only this folder, which it names as it starts.
work=$(mktemp -d "$(dirname "$dmg")/.make-dmg.XXXXXX")
echo "make-dmg: making the image in $work" >&2
stage="$work/stage"
image="$work/image.dmg"
mount="$work/mount"

# A volume is often busy for a moment after it has been read; -force is the last resort.
detach() {
	local attempt
	for attempt in 1 2 3; do
		if hdiutil detach "$mount" >/dev/null; then
			return 0
		fi
		sleep "$attempt"
	done
	hdiutil detach -force "$mount" >/dev/null
}

cleanup() {
	set +e
	rm -rf "$stage"
	# The mount point is empty unless the image is attached there, even if a signal came during the attach.
	if [[ -n $(ls -A "$mount" 2>/dev/null) ]] && ! detach; then
		echo "make-dmg: $mount is still attached: detach it, then remove $work" >&2
		return
	fi
	rm -rf "$work"
}
trap cleanup EXIT
# A signal ends the run once the command at hand has finished, so that the cleanup never races it.
trap 'exit 1' HUP INT TERM

mkdir "$stage"
# ditto keeps the extended attributes, and so the signatures.
ditto "$app" "$stage/$name"
ln -s /Applications "$stage/Applications"
mkdir "$stage/Game Files"
for mod in yr yr-hd; do
	if [[ -d $content/$mod ]]; then
		ditto "$content/$mod" "$stage/Game Files/$mod"
	fi
done
cp "$here/dmg/install-game-files.command" "$stage/Install Game Files.command"
chmod 755 "$stage/Install Game Files.command"
cp "$here/dmg/read-me.txt" "$stage/Read Me.txt"

# On macOS 27 hdiutil warns that create, attach and detach are deprecated in favour of diskutil image. They
# still make and check the image, so they stay until they stop (D-249).
hdiutil create -volname "${name%.app}" -srcfolder "$stage" -fs HFS+ -format ULFO "$image" >/dev/null ||
	fail "hdiutil couldn't make the image"
rm -rf "$stage"

# The image is checked as the next Mac gets it.
mkdir "$mount"
hdiutil attach -readonly -nobrowse -noautoopen -mountpoint "$mount" "$image" >/dev/null ||
	fail "hdiutil couldn't attach the image to check it"
codesign --verify --deep --strict "$mount/$name" || fail "the image's app is not signed whole"
[[ -x "$mount/Install Game Files.command" ]] || fail "the image's installer can't run"
detach || fail "hdiutil couldn't detach the image after its check"

# mv -n leaves alone an image that another run put at DMG meanwhile.
mv -n "$image" "$dmg" || true
[[ ! -e $image ]] || fail "couldn't put the image at $dmg, which another run may have made meanwhile"
echo "$dmg"
