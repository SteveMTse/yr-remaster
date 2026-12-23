#!/bin/bash
# Play M12's unit order on a connected iPhone or iPad by XCUITest's taps (platform/ios/DeviceTests.swift): the
# game starts on a skirmish map, a tap on the player's MCV selects it and a tap on open ground sends it there.
# It installs the game that build-app.sh built for devices, whose content must be in its Documents already
# (docs/design/ios-spike.md, "On a device"), and an app that runs the tests, signed for TEAM as the game is;
# Xcode makes that one's profile on the first run, which needs this Mac unlocked. The device must be unlocked.
# The screens from before and after the order go to build/screens/ios-device-test/, as before.png and after.png.
#
# Usage: platform/ios/device-test.sh TEAM DEVICE
#   TEAM    the ten-character ID of the team that signs the game, as provision.sh takes it
#   DEVICE  the name or identifier of the connected iPhone or iPad, as `xcrun devicectl list devices`
#           shows them
set -euo pipefail

usage() {
	sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# != 2)) || [[ ! $1 =~ ^[A-Z0-9]{10}$ ]]; then
	usage >&2
	exit 2
fi
team=$1
device=$2

cd "$(dirname "$0")/../.."
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh
# shellcheck source=platform/ios/xcode-project.sh
. platform/ios/xcode-project.sh

bundle_id=$(sed -n 's|.*<ApplicationId>\(.*\)</ApplicationId>.*|\1|p' platform/ios/YRHost/YRHost.csproj)
if [[ -z $bundle_id ]]; then
	echo "platform/ios/YRHost/YRHost.csproj names no ApplicationId" >&2
	exit 1
fi
game=build/ios/device/YRHost.app
if [[ ! -d $game ]]; then
	echo "No $game: build it with platform/ios/build-app.sh device VERSION" >&2
	exit 1
fi
project=build/ios/device-test
screens=build/screens/ios-device-test
rm -rf "$project" "$screens"
mkdir -p "$project"
cp platform/ios/DeviceTests.swift "$project/"
write_xcode_project "$project" DeviceTests ui-tests "$bundle_id" "$team"
destination=$(xcode_destination "$device")

# run_xcodebuild ACTION ARGUMENT...: xcodebuild for the device, its log in the project's folder.
run_xcodebuild() {
	local action=$1
	shift
	xcodebuild -destination "$destination" "$@" "$action" >"$project/$action.log" 2>&1 || {
		echo "xcodebuild $action failed; the end of $project/$action.log:" >&2
		tail -n 20 "$project/$action.log" >&2
		exit 1
	}
}

run_xcodebuild build-for-testing -project "$project/DeviceTests.xcodeproj" -scheme DeviceTests \
	-configuration Release -derivedDataPath "$project/DerivedData" -allowProvisioningUpdates \
	-allowProvisioningDeviceRegistration
# The run installs the app under test from where the project's stand-in was built: the game takes its place.
# A clone costs no copy of its files.
products=$project/DerivedData/Build/Products
rm -rf "$products/Release-iphoneos/DeviceTestsHost.app"
cp -Rc "$game" "$products/Release-iphoneos/DeviceTestsHost.app"
run_xcodebuild test-without-building -xctestrun "$(find "$products" -maxdepth 1 -name '*.xctestrun' | head -n 1)" \
	-resultBundlePath "$project/Results.xcresult"

xcrun xcresulttool export attachments --path "$project/Results.xcresult" --output-path "$project/attachments" \
	--filter "*.png" >/dev/null
mkdir -p "$screens"
# The export names each file by an identifier of its own. Its manifest, a list with the one test, gives each
# attachment's suggested name, which starts with the name that the test gave it.
manifest=$project/attachments/manifest.json
index=0
while name=$(plutil -extract "0.attachments.$index.suggestedHumanReadableName" raw "$manifest" 2>/dev/null); do
	case $name in
	before_* | after_*)
		cp "$project/attachments/$(plutil -extract "0.attachments.$index.exportedFileName" raw "$manifest")" \
			"$screens/${name%%_*}.png"
		;;
	esac
	index=$((index + 1))
done
for screen in before after; do
	if [[ ! -f $screens/$screen.png ]]; then
		echo "The test kept no screen named $screen; see $manifest" >&2
		exit 1
	fi
done
echo "Played the order; compare $screens/before.png with $screens/after.png."
