#!/bin/bash
# Play one of the XCUITests of platform/ios/DeviceTests.swift, whose taps reach the game as a finger's do, on a
# connected iPhone or iPad or on a simulator, with the game that build-app.sh built for it:
#   UnitOrderTests  M12's unit order: a tap selects the player's MCV on a skirmish map and a tap on open ground
#                   sends it there
#   TouchTests      M13b's touch controls on the touch test map (mods/yr/maps/test/touch), which the script puts in
#                   the app's folder of maps for the run and empties after it. The engine saves the settings that
#                   the test's launch arguments change, so the app's settings are kept aside and put back after the
#                   run. The map's verdicts come back from the game's lua.log, and the script fails if one failed
# The game's content must be in its Documents already: run-simulator.sh puts it there on a simulator, and on a
# device see docs/design/ios-spike.md, "On a device". The app that runs the tests is signed for TEAM as the game
# is; on a device Xcode makes its profile on the first run, which needs this Mac unlocked, and the device must be
# unlocked. The screens that the test keeps go to build/screens/ios-device-test/TEST/, each as NAME.png.
#
# Usage: platform/ios/device-test.sh TEAM DEVICE [TEST]
#   TEAM    the ten-character ID of the team that signs the game, as provision.sh takes it
#   DEVICE  the name or identifier of a connected iPhone or iPad, as `xcrun devicectl list devices` shows them,
#           or of a simulator, as `xcrun simctl list devices available` shows them
#   TEST    UnitOrderTests, the default, or TouchTests
set -euo pipefail

usage() {
	sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# < 2 || $# > 3)) || [[ ! $1 =~ ^[A-Z0-9]{10}$ ]]; then
	usage >&2
	exit 2
fi
team=$1
device=$2
test=${3:-UnitOrderTests}
case $test in
UnitOrderTests | TouchTests) ;;
*)
	usage >&2
	exit 2
	;;
esac

cd "$(dirname "$0")/../.."
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh
# shellcheck source=platform/ios/xcode-project.sh
. platform/ios/xcode-project.sh

bundle_id=$(app_bundle_id)
# A simulator is known by its name or UDID among the available ones; anything else is a device.
simulator=$(xcrun simctl list devices available | awk -v device="$device" '
	match($0, /\([0-9A-F-]{36}\)/) {
		name = substr($0, 1, RSTART - 1)
		gsub(/^ +| +$/, "", name)
		udid = substr($0, RSTART + 1, RLENGTH - 2)
		if (name == device || udid == device) {
			print udid
			exit
		}
	}')
if [[ -n $simulator ]]; then
	platform=simulator
	sdk=iphonesimulator
	destination="platform=iOS Simulator,id=$simulator"
else
	platform=device
	sdk=iphoneos
	destination=$(xcode_destination "$device")
fi
game=build/ios/$platform/YRHost.app
if [[ ! -d $game ]]; then
	echo "No $game: build it with platform/ios/build-app.sh $platform VERSION" >&2
	exit 1
fi
project=build/ios/device-test
screens=build/screens/ios-device-test/$test
rm -rf "$project" "$screens"
mkdir -p "$project" "$screens"
cp platform/ios/DeviceTests.swift "$project/"
write_xcode_project "$project" DeviceTests ui-tests "$bundle_id" "$team"

# run_xcodebuild ACTION ARGUMENT...: xcodebuild for the device or simulator, its log in the project's folder.
run_xcodebuild() {
	local action=$1
	shift
	xcodebuild -destination "$destination" "$@" "$action" >"$project/$action.log" 2>&1 && return
	echo "xcodebuild $action failed; the end of $project/$action.log:" >&2
	tail -n 20 "$project/$action.log" >&2
	return 1
}

# The files of the game's data container, by their paths in it. On a simulator the container is a folder of
# this Mac's, which moves when the test installs the game again, so it is looked up at each use; on a device
# devicectl copies to and from it and removes nothing, so a folder is emptied instead.
if [[ $platform == simulator ]]; then
	xcrun simctl bootstatus "$simulator" -b >/dev/null
	xcrun simctl install "$simulator" "$game"
	app_container() {
		xcrun simctl get_app_container "$simulator" "$bundle_id" data
	}
	if [[ ! -d $(app_container)/Documents/Content/yr ]]; then
		echo "The game on $device has no content: install it with platform/ios/run-simulator.sh" >&2
		exit 1
	fi
	put_app_file() {
		local container
		container=$(app_container)
		rm -rf "${container:?}/$1"
		mkdir -p "$(dirname "$container/$1")"
		cp -cR "$2" "$container/$1"
	}
	get_app_file() {
		cp "$(app_container)/$1" "$2" 2>/dev/null
	}
	remove_app_file() {
		local container
		container=$(app_container)
		rm -rf "${container:?}/$1"
	}
else
	copy_app_file() {
		xcrun devicectl device copy "$1" --quiet --device "$device" --domain-type appDataContainer \
			--domain-identifier "$bundle_id" "${@:2}"
	}
	put_app_file() {
		copy_app_file to --source "$2" --destination "$1" --remove-existing-content true
	}
	get_app_file() {
		copy_app_file from --source "$1" --destination "$2" >/dev/null 2>&1
	}
	remove_app_file() {
		mkdir -p "$project/empty"
		put_app_file "$1" "$project/empty"
	}
fi

# The touch test's map goes into the game's folder of maps in its Documents, which has one for each version.
version=$(sed -n -E 's/^[[:space:]]+Version: (.+)$/\1/p' "$game/mods/yr/mod.yaml" | head -n 1)
map=Documents/maps/yr/$version/touch
settings=Documents/settings.yaml
saved_settings=$project/settings.yaml

# Puts the game's files back as they were before the touch test, then reads its map's verdicts.
finish_touch_test() {
	local status=$?
	if [[ -f $saved_settings ]]; then
		put_app_file "$settings" "$saved_settings"
	elif [[ $platform == simulator ]]; then
		remove_app_file "$settings"
	fi
	remove_app_file "$map"
	if ! get_app_file Documents/Logs/lua.log "$project/lua.log"; then
		echo "The game left no lua.log" >&2
		exit 1
	fi
	grep "^TEST touch " "$project/lua.log" || true
	if grep -q "^TEST touch .*: FAIL" "$project/lua.log" || ! grep -q "^TEST touch done" "$project/lua.log"; then
		echo "The touch test map failed; see $project/lua.log" >&2
		exit 1
	fi
	exit "$status"
}

run_xcodebuild build-for-testing -project "$project/DeviceTests.xcodeproj" -scheme DeviceTests \
	-configuration Release -derivedDataPath "$project/DerivedData" -allowProvisioningUpdates \
	-allowProvisioningDeviceRegistration || exit 1
# The run installs the app under test from where the project's stand-in was built: the game takes its place.
# A clone costs no copy of its files.
products=$project/DerivedData/Build/Products
rm -rf "$products/Release-$sdk/DeviceTestsHost.app"
cp -Rc "$game" "$products/Release-$sdk/DeviceTestsHost.app"
if [[ $test == TouchTests ]]; then
	if ! get_app_file "$settings" "$saved_settings"; then
		rm -f "$saved_settings"
	fi
	put_app_file "$map" mods/yr/maps/test/touch
	trap finish_touch_test EXIT
fi
# The screens that a failed test kept show how far it came, so they are kept too.
played=true
run_xcodebuild test-without-building -xctestrun "$(find "$products" -maxdepth 1 -name '*.xctestrun' | head -n 1)" \
	-only-testing "DeviceTests/$test" -resultBundlePath "$project/Results.xcresult" || played=false
[[ -d $project/Results.xcresult ]] || exit 1

xcrun xcresulttool export attachments --path "$project/Results.xcresult" --output-path "$project/attachments" \
	--filter "*.png" >/dev/null
# The export names each file by an identifier of its own. Its manifest, a list with the one test, gives each
# attachment's suggested name, which starts with the name that the test gave it.
manifest=$project/attachments/manifest.json
index=0
while name=$(plutil -extract "0.attachments.$index.suggestedHumanReadableName" raw "$manifest" 2>/dev/null); do
	cp "$project/attachments/$(plutil -extract "0.attachments.$index.exportedFileName" raw "$manifest")" \
		"$screens/${name%%_*}.png"
	index=$((index + 1))
done
if ((index == 0)); then
	echo "The test kept no screen; see $manifest" >&2
	exit 1
fi
if [[ $played == false ]]; then
	echo "$test failed; the screens it kept are in $screens." >&2
	exit 1
fi
echo "Played $test; its screens are in $screens."
