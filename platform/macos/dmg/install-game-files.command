#!/bin/bash
# Puts the game's files on this disk image where YR Remaster looks for them, for the account that
# opens it: ~/Library/Application Support/OpenRA/Content. A copy that is there already and differs is
# kept beside it under a dated name, not deleted. Open it once on each account that plays.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
content="$HOME/Library/Application Support/OpenRA/Content"
lock="$content/.install-game-files.lock"

if [[ ! -d "$here/Game Files/yr" ]]; then
	echo "The game's files aren't beside this script. Open it from the YR Remaster disk image."
	exit 1
fi
# The game reads these files while it runs, so they are replaced only while this account's game doesn't.
if pgrep -U "$(id -u)" -f "YR Remaster\.app/Contents/MacOS/(Launcher|game-host)" >/dev/null; then
	echo "YR Remaster is running. Quit it, then open this again."
	exit 1
fi

refuse() {
	echo "This installer is already at work. Wait for it to finish, then open this again."
	exit 1
}

mkdir -p "$content"
# A second run at once would take the first one's copy from under it. The lock is a link to its
# holder's process id, made in a single step.
if ! ln -s "$$" "$lock" 2>/dev/null; then
	holder=$(readlink "$lock" || true)
	holder_command=
	if [[ -n $holder ]]; then
		holder_command=$(ps -p "$holder" -o command= 2>/dev/null || true)
	fi
	# A kill or a power cut can end a run before it lets go, and its process id may since be another
	# program's.
	if [[ $holder_command == *"$(basename "$0")"* ]]; then
		refuse
	fi
	# Of runs that find the same stale lock, only the one that renames that very lock takes over; a
	# fresh one that another run took meanwhile goes back.
	mv "$lock" "$lock.$$" 2>/dev/null || refuse
	if [[ $(readlink "$lock.$$") != "$holder" ]]; then
		mv "$lock.$$" "$lock"
		refuse
	fi
	rm -f "$lock.$$"
	ln -s "$$" "$lock" 2>/dev/null || refuse
fi
installing=
kept=
to=
cleanup() {
	if [[ -n $installing ]]; then
		rm -rf "$installing"
		# A signal between the two renames below would leave no copy in place: the earlier one goes back.
		if [[ -n $kept && ! -e $to && ! -L $to ]]; then
			mv "$kept" "$to"
		fi
	fi
	rm -f "$lock"
}
trap cleanup EXIT
# A signal, such as closing the Terminal window, ends the run once the command at hand has finished, so
# that the cleanup never races it.
trap 'exit 1' HUP INT TERM

for mod in yr yr-hd; do
	from="$here/Game Files/$mod"
	to="$content/$mod"
	kept=
	if [[ ! -d $from ]]; then
		continue
	fi
	# The Finder leaves a .DS_Store in each folder that it shows, which is none of the game's.
	if [[ -d $to ]] && diff -rq -x .DS_Store "$from" "$to" >/dev/null 2>&1; then
		echo "$mod: already installed"
		continue
	fi
	echo "$mod: copying..."
	installing="$to.installing"
	# A copy that a run cut off is that run's own, and is started afresh.
	rm -rf "$installing"
	ditto "$from" "$installing"
	if [[ -e $to || -L $to ]]; then
		kept="$to.before-$(date +%Y%m%d-%H%M%S)"
		mv "$to" "$kept"
	fi
	mv "$installing" "$to"
	installing=
	echo "$mod: installed"
	if [[ -n $kept ]]; then
		echo "$mod: the copy that was there is kept as $kept; delete it once the game runs well"
	fi
done
echo "Done. Open YR Remaster from Applications."
