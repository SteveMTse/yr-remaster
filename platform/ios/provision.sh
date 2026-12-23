#!/bin/bash
# Get the development profile with which platform/ios/build-app.sh signs the app for a device. Xcode makes
# and renews a profile only for a project of its own, so this script writes an empty one with the app's
# bundle id into the git-ignored build/ios/provisioning/ and has Xcode build it for the connected device.
# Xcode then registers the device and the bundle id with the team, and makes the signing certificate and
# the profile where they are missing or have expired. A free team's profile lasts seven days: run this
# again when it has expired, then build the app again.
#
# Usage: platform/ios/provision.sh TEAM DEVICE
#   TEAM    the ten-character ID of the team of the Apple ID in Xcode's Settings > Accounts, which no
#           pane of Xcode shows. The first time, run this script with any ten capitals, open the project
#           it leaves in build/ios/provisioning/ in Xcode and pick the team under Signing & Capabilities:
#           Xcode writes the ID into the project as DEVELOPMENT_TEAM. Later it is the OU that
#           `security find-certificate -c "Apple Development" -p | openssl x509 -noout -subject` shows.
#   DEVICE  the name or identifier of the connected iPhone or iPad, as `xcrun devicectl list devices`
#           shows them
set -euo pipefail

usage() {
	sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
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
project=build/ios/provisioning
rm -rf "$project"
mkdir -p "$project"
write_xcode_project "$project" Placeholder empty-app "$bundle_id" "$team"

xcodebuild -project "$project/Placeholder.xcodeproj" -scheme Placeholder -configuration Release \
	-destination "$(xcode_destination "$device")" -derivedDataPath "$project/DerivedData" -allowProvisioningUpdates \
	-allowProvisioningDeviceRegistration build >"$project/xcodebuild.log" 2>&1 || {
	echo "Xcode couldn't sign for team $team; the end of $project/xcodebuild.log:" >&2
	tail -n 20 "$project/xcodebuild.log" >&2
	exit 1
}

profile=$(grep -o 'Provisioning Profile: "[^"]*"' "$project/xcodebuild.log" | head -n 1 || true)
echo "Signed for $bundle_id with ${profile:-a development profile of team $team}; build the app for the device now."
