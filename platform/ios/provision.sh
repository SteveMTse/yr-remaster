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

bundle_id=$(sed -n 's|.*<ApplicationId>\(.*\)</ApplicationId>.*|\1|p' platform/ios/YRHost/YRHost.csproj)
if [[ -z $bundle_id ]]; then
	echo "platform/ios/YRHost/YRHost.csproj names no ApplicationId" >&2
	exit 1
fi
project=build/ios/provisioning
rm -rf "$project"
mkdir -p "$project/Placeholder.xcodeproj"

cat >"$project/Placeholder.swift" <<'SWIFT'
// Never installed: only its signing matters.
import UIKit

@main
final class Placeholder: UIResponder, UIApplicationDelegate {}
SWIFT

cat >"$project/Placeholder.xcodeproj/project.pbxproj" <<PBXPROJ
// !\$*UTF8*\$!
{
	archiveVersion = 1;
	classes = {
	};
	objectVersion = 56;
	objects = {
		0A0000000000000000000001 = {isa = PBXBuildFile; fileRef = 0A0000000000000000000002; };
		0A0000000000000000000002 = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = Placeholder.swift; sourceTree = "<group>"; };
		0A0000000000000000000003 = {isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = Placeholder.app; sourceTree = BUILT_PRODUCTS_DIR; };
		0A0000000000000000000004 = {
			isa = PBXGroup;
			children = (
				0A0000000000000000000002,
				0A0000000000000000000005,
			);
			sourceTree = "<group>";
		};
		0A0000000000000000000005 = {
			isa = PBXGroup;
			children = (
				0A0000000000000000000003,
			);
			name = Products;
			sourceTree = "<group>";
		};
		0A0000000000000000000006 = {
			isa = PBXNativeTarget;
			buildConfigurationList = 0A0000000000000000000007;
			buildPhases = (
				0A0000000000000000000008,
			);
			buildRules = (
			);
			dependencies = (
			);
			name = Placeholder;
			productName = Placeholder;
			productReference = 0A0000000000000000000003;
			productType = "com.apple.product-type.application";
		};
		0A0000000000000000000008 = {
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
				0A0000000000000000000001,
			);
			runOnlyForDeploymentPostprocessing = 0;
		};
		0A0000000000000000000009 = {
			isa = PBXProject;
			buildConfigurationList = 0A000000000000000000000A;
			compatibilityVersion = "Xcode 14.0";
			developmentRegion = en;
			hasScannedForEncodings = 0;
			knownRegions = (
				en,
			);
			mainGroup = 0A0000000000000000000004;
			productRefGroup = 0A0000000000000000000005;
			projectDirPath = "";
			projectRoot = "";
			targets = (
				0A0000000000000000000006,
			);
		};
		0A0000000000000000000007 = {
			isa = XCConfigurationList;
			buildConfigurations = (
				0A000000000000000000000B,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		};
		0A000000000000000000000A = {
			isa = XCConfigurationList;
			buildConfigurations = (
				0A000000000000000000000C,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		};
		0A000000000000000000000B = {
			isa = XCBuildConfiguration;
			buildSettings = {
				CODE_SIGN_STYLE = Automatic;
				DEVELOPMENT_TEAM = $team;
				GENERATE_INFOPLIST_FILE = YES;
				INFOPLIST_KEY_UILaunchScreen_Generation = YES;
				PRODUCT_BUNDLE_IDENTIFIER = $bundle_id;
				PRODUCT_NAME = Placeholder;
				TARGETED_DEVICE_FAMILY = "1,2";
			};
			name = Release;
		};
		0A000000000000000000000C = {
			isa = XCBuildConfiguration;
			buildSettings = {
				ALWAYS_SEARCH_USER_PATHS = NO;
				IPHONEOS_DEPLOYMENT_TARGET = $IOS_DEPLOYMENT_TARGET;
				SDKROOT = iphoneos;
				SWIFT_VERSION = 5.0;
			};
			name = Release;
		};
	};
	rootObject = 0A0000000000000000000009;
}
PBXPROJ

# A UDID is hexadecimal, with a dash in newer devices' own; anything else is the device's name.
if [[ $device =~ ^[0-9A-Fa-f-]{25,40}$ ]]; then
	destination="platform=iOS,id=$device"
else
	destination="platform=iOS,name=$device"
fi

xcodebuild -project "$project/Placeholder.xcodeproj" -scheme Placeholder -configuration Release \
	-destination "$destination" -derivedDataPath "$project/DerivedData" -allowProvisioningUpdates \
	-allowProvisioningDeviceRegistration build >"$project/xcodebuild.log" 2>&1 || {
	echo "Xcode couldn't sign for team $team; the end of $project/xcodebuild.log:" >&2
	tail -n 20 "$project/xcodebuild.log" >&2
	exit 1
}

profile=$(grep -o 'Provisioning Profile: "[^"]*"' "$project/xcodebuild.log" | head -n 1 || true)
echo "Signed for $bundle_id with ${profile:-a development profile of team $team}; build the app for the device now."
