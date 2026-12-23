#!/bin/bash
# Sign the device build again with a renewed development profile and install it over the app on the
# device, which keeps the app's data: the game's files, saves and settings. A free team's profile lasts
# seven days, after which the app no longer starts: run this then. It first has platform/ios/provision.sh
# renew the profile, which needs the Mac unlocked.
#
# Usage: platform/ios/resign.sh TEAM DEVICE [VERSION]
#   TEAM     the team's ID, as for platform/ios/provision.sh
#   DEVICE   the name or identifier of the connected iPhone or iPad, as `xcrun devicectl list devices`
#            shows them
#   VERSION  if given, the app is built for devices again first, with platform/ios/build-app.sh device
#            VERSION: for when the code has changed
set -euo pipefail

usage() {
	sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# < 2 || $# > 3)) || [[ ! $1 =~ ^[A-Z0-9]{10}$ ]] || [[ $# == 3 && ! $3 =~ ^[0-9]+(\.[0-9]+){0,2}$ ]]; then
	usage >&2
	exit 2
fi
team=$1
device=$2
version=${3:-}

cd "$(dirname "$0")/../.."
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh
bundle_id=$(app_bundle_id)
app=build/ios/device/YRHost.app

# A build signs the app with the newest valid profile, so the profile is renewed first.
platform/ios/provision.sh "$team" "$device"
if [[ -n $version ]]; then
	platform/ios/build-app.sh device "$version"
fi
if [[ ! -d $app ]]; then
	echo "No $app: build it with platform/ios/build-app.sh device VERSION, or give VERSION here" >&2
	exit 1
fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# The newest of the app's profiles that hasn't expired. A profile's dates are in ISO 8601 and UTC, which
# compare as text.
now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
profile=""
profile_plist=""
expires=""
n=0
for file in "$HOME/Library/Developer/Xcode/UserData/Provisioning Profiles"/*.mobileprovision \
	"$HOME/Library/MobileDevice/Provisioning Profiles"/*.mobileprovision; do
	[[ -f $file ]] || continue
	n=$((n + 1))
	plist="$work/profile-$n.plist"
	security cms -D -i "$file" -o "$plist" 2> /dev/null || continue
	[[ $(plutil -extract Entitlements.application-identifier raw -o - "$plist" 2> /dev/null) == "$team.$bundle_id" ]] || continue
	expiration=$(plutil -extract ExpirationDate raw -o - "$plist" 2> /dev/null) || continue
	if [[ $expiration > $now && $expiration > $expires ]]; then
		profile=$file
		profile_plist=$plist
		expires=$expiration
	fi
done
if [[ -z $profile ]]; then
	echo "No profile for $bundle_id that hasn't expired: see what platform/ios/provision.sh logged" >&2
	exit 1
fi

# The keychain's identity that has one of the profile's certificates, named by the certificate's SHA-1, so
# that nothing here prints whose it is.
identities=$(security find-identity -v -p codesigning)
identity=""
i=0
while certificate=$(plutil -extract "DeveloperCertificates.$i" raw -o - "$profile_plist" 2> /dev/null); do
	hash=$(base64 -D <<< "$certificate" | shasum -a 1 | cut -d " " -f 1 | tr "[:lower:]" "[:upper:]")
	if grep -q "$hash" <<< "$identities"; then
		identity=$hash
		break
	fi
	i=$((i + 1))
done
if [[ -z $identity ]]; then
	echo "The keychain has none of the profile's certificates" >&2
	exit 1
fi

# The app keeps the entitlements that the build signed it with, which the same team's new profile allows.
codesign -d --entitlements - --xml "$app" > "$work/entitlements.plist" 2> /dev/null
cp "$profile" "$app/embedded.mobileprovision"
for framework in "$app"/Frameworks/*.framework; do
	codesign --force --sign "$identity" --timestamp=none "$framework"
done
codesign --force --sign "$identity" --entitlements "$work/entitlements.plist" --timestamp=none "$app"
codesign --verify --strict "$app"

xcrun devicectl device install app --device "$device" "$app"
echo "Installed on $device, signed with a profile that lasts until $expires."
