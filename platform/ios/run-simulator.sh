#!/bin/bash
# Install build/ios/simulator/YRHost.app on an iOS simulator, booting it first if need be, put this Mac's
# content of the yr mod into the app's Documents folder, and start the game with its console here. It
# returns when the game ends. The content is the original game's files from the OpenRA content folder,
# which tools/import/install_content.py fills: the copies stay on this Mac.
#
# Usage: platform/ios/run-simulator.sh DEVICE [ARGUMENT...]
#   DEVICE    the name or UDID of a simulator, as `xcrun simctl list devices available` shows them
#   ARGUMENT  the engine's settings and launch arguments, such as Game.UseClassicMouseStyle=True
#
# The simulator plays sound through the Mac's output. A MacBook with its lid closed stops its own
# speakers, and Core Audio then aborts the app nine seconds after it opens its sound: give
# SIMCTL_CHILD_ALSOFT_DRIVERS=null in the environment, and the game gets OpenAL's silent device.
set -euo pipefail

usage() {
	sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# < 1)); then
	usage >&2
	exit 2
fi
device=$1
shift

cd "$(dirname "$0")/../.."
app=build/ios/simulator/YRHost.app
content="$HOME/Library/Application Support/OpenRA/Content"

# Xcode's tools, as the build picks them, and the app's bundle ID.
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh
bundle_id=$(app_bundle_id)

if [[ ! -d $app ]]; then
	echo "No $app: build it with platform/ios/build-app.sh simulator VERSION" >&2
	exit 1
fi
if [[ ! -d $content/yr ]]; then
	echo "$content/yr has no content: install it first, with tools/import/install_content.py" >&2
	exit 1
fi

xcrun simctl bootstatus "$device" -b
xcrun simctl install "$device" "$app"
documents="$(xcrun simctl get_app_container "$device" "$bundle_id" data)/Documents"
if [[ ! -d $documents ]]; then
	echo "the app on $device has no Documents folder at $documents" >&2
	exit 1
fi

# The folders that the mod mounts from the content folder, of which the larger artwork's is optional. Clones
# on APFS: they take no time and no space until one side changes.
mkdir -p "$documents/Content"
for mod in yr yr-hd; do
	rm -rf "${documents:?}/Content/$mod"
	if [[ -d $content/$mod ]]; then
		cp -cR "$content/$mod" "$documents/Content/$mod"
	fi
done

# .NET's iOS runtime gives the app's Main only the arguments that come as --app-arg=VALUE: each argument
# takes that form, in its place.
for argument in "$@"; do
	set -- "$@" "--app-arg=$argument"
	shift
done
xcrun simctl launch --console-pty --terminate-running-process "$device" "$bundle_id" "$@"
