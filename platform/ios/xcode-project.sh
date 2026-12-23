# shellcheck shell=bash
# For the scripts that have Xcode sign or test for a device (provision.sh, device-test.sh): a small Xcode
# project, written into a build folder, and xcodebuild's destination for a device. Source
# platform/ios/native/common.sh first: the project takes its deployment target from there.

# write_xcode_project DIR NAME KIND BUNDLE_ID TEAM: DIR/NAME.xcodeproj, signed automatically for TEAM. KIND is
# empty-app, for an app NAME with BUNDLE_ID that does nothing, as only its signing matters; or ui-tests, for a
# bundle NAME of UI tests, built from DIR/NAME.swift, of the app with BUNDLE_ID, whose bundle ID is BUNDLE_ID
# and NAME in lower case. Xcode runs UI tests in an app that it makes for them, and installs them on a device
# without an app under test only as Apple's internal devices allow; the app under test isn't Xcode's to build,
# so the project has an empty app NAMEHost with BUNDLE_ID in its place, for a run that installs the real one
# (device-test.sh). The scheme NAME builds the tests.
write_xcode_project() {
	local dir=$1 name=$2 kind=$3 bundle_id=$4 team=$5
	local -a targets
	case $kind in
	empty-app)
		write_empty_app "$dir/$name.swift"
		targets=("01 $name app $bundle_id")
		;;
	ui-tests)
		write_empty_app "$dir/${name}Host.swift"
		targets=("01 ${name}Host app $bundle_id" "02 $name ui-tests $bundle_id.$(tr '[:upper:]' '[:lower:]' <<<"$name") 01 ${name}Host")
		write_test_scheme "$dir/$name.xcodeproj" "$name" 02 01
		;;
	*)
		echo "write_xcode_project: no kind of project called $kind" >&2
		return 2
		;;
	esac
	mkdir -p "$dir/$name.xcodeproj"
	{
		printf '// !$*UTF8*$!\n{\n\tarchiveVersion = 1;\n\tclasses = {\n\t};\n\tobjectVersion = 56;\n\tobjects = {\n'
		local spec
		for spec in "${targets[@]}"; do
			# shellcheck disable=SC2086 # a spec is words without spaces of their own
			target_objects "$team" $spec
		done
		project_objects "${targets[@]}"
		printf '\t};\n\trootObject = %s;\n}\n' "$(object_id 00 1)"
	} >"$dir/$name.xcodeproj/project.pbxproj"
}

# write_test_scheme PROJECT NAME TESTS_NUMBER TESTED_NUMBER: the scheme NAME, which builds the targets TESTED_NUMBER,
# the app under test, and TESTS_NUMBER, the bundle NAME of UI tests, and runs the tests. Xcode makes a scheme of
# its own only for the app, without the tests.
write_test_scheme() {
	local project=$1 name=$2 tests=$3 tested=$4
	local container="container:${project##*/}"
	mkdir -p "$project/xcshareddata/xcschemes"
	cat >"$project/xcshareddata/xcschemes/$name.xcscheme" <<SCHEME
<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion = "1500" version = "1.7">
   <BuildAction parallelizeBuildables = "YES" buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry buildForTesting = "YES" buildForRunning = "YES" buildForProfiling = "NO" buildForArchiving = "NO" buildForAnalyzing = "NO">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "$(object_id "$tested" 5)" BuildableName = "${name}Host.app" BlueprintName = "${name}Host" ReferencedContainer = "$container">
            </BuildableReference>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction buildConfiguration = "Release" selectedDebuggerIdentifier = "" selectedLauncherIdentifier = "Xcode.IDEFoundation.Launcher.PosixSpawn" shouldUseLaunchSchemeArgsEnv = "YES">
      <Testables>
         <TestableReference skipped = "NO">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "$(object_id "$tests" 5)" BuildableName = "$name.xctest" BlueprintName = "$name" ReferencedContainer = "$container">
            </BuildableReference>
         </TestableReference>
      </Testables>
   </TestAction>
</Scheme>
SCHEME
}

# xcode_destination DEVICE: xcodebuild's -destination for the connected device that DEVICE names or identifies.
xcode_destination() {
	# A UDID is hexadecimal, with a dash in newer devices' own; anything else is the device's name.
	if [[ $1 =~ ^[0-9A-Fa-f-]{25,40}$ ]]; then
		echo "platform=iOS,id=$1"
	else
		echo "platform=iOS,name=$1"
	fi
}

write_empty_app() {
	cat >"$1" <<'SWIFT'
// Never run: only its signing matters.
import UIKit

@main
final class EmptyApp: UIResponder, UIApplicationDelegate {}
SWIFT
}

# object_id GROUP INDEX: an object's ID in the project, unique by the group of objects (00 for the project's own,
# then one for each target) and the object's index in that group.
object_id() {
	printf '0A%s%020d' "$1" "$2"
}

# target_objects TEAM NUMBER NAME KIND BUNDLE_ID [TESTED_NUMBER TESTED_NAME]: the objects of target NUMBER, built
# from NAME.swift; KIND is app or ui-tests, which tests the target TESTED_NUMBER, called TESTED_NAME.
target_objects() {
	local team=$1 number=$2 name=$3 kind=$4 bundle_id=$5 tested_number=${6:-} tested_name=${7:-}
	local product_type product_file settings dependencies=""
	if [[ $kind == app ]]; then
		product_type=com.apple.product-type.application
		product_file="explicitFileType = wrapper.application; includeInIndex = 0; path = $name.app"
		settings="INFOPLIST_KEY_UILaunchScreen_Generation = YES;"
	else
		product_type=com.apple.product-type.bundle.ui-testing
		product_file="explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = $name.xctest"
		settings="TEST_TARGET_NAME = $tested_name;"
		dependencies="$(object_id "$number" 9),"
		cat <<OBJECTS
		$(object_id "$number" 8) = {isa = PBXContainerItemProxy; containerPortal = $(object_id 00 1); proxyType = 1; remoteGlobalIDString = $(object_id "$tested_number" 5); remoteInfo = $tested_name; };
		$(object_id "$number" 9) = {isa = PBXTargetDependency; target = $(object_id "$tested_number" 5); targetProxy = $(object_id "$number" 8); };
OBJECTS
	fi
	cat <<OBJECTS
		$(object_id "$number" 1) = {isa = PBXBuildFile; fileRef = $(object_id "$number" 2); };
		$(object_id "$number" 2) = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = $name.swift; sourceTree = "<group>"; };
		$(object_id "$number" 3) = {isa = PBXFileReference; $product_file; sourceTree = BUILT_PRODUCTS_DIR; };
		$(object_id "$number" 4) = {
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
				$(object_id "$number" 1),
			);
			runOnlyForDeploymentPostprocessing = 0;
		};
		$(object_id "$number" 5) = {
			isa = PBXNativeTarget;
			buildConfigurationList = $(object_id "$number" 6);
			buildPhases = (
				$(object_id "$number" 4),
			);
			buildRules = (
			);
			dependencies = (
				$dependencies
			);
			name = $name;
			productName = $name;
			productReference = $(object_id "$number" 3);
			productType = "$product_type";
		};
		$(object_id "$number" 6) = {
			isa = XCConfigurationList;
			buildConfigurations = (
				$(object_id "$number" 7),
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		};
		$(object_id "$number" 7) = {
			isa = XCBuildConfiguration;
			buildSettings = {
				CODE_SIGN_STYLE = Automatic;
				DEVELOPMENT_TEAM = $team;
				GENERATE_INFOPLIST_FILE = YES;
				$settings
				PRODUCT_BUNDLE_IDENTIFIER = $bundle_id;
				PRODUCT_NAME = $name;
				TARGETED_DEVICE_FAMILY = "1,2";
			};
			name = Release;
		};
OBJECTS
}

# project_objects SPEC...: the project's own objects for the targets that the specs, as in write_xcode_project,
# describe: its groups of files, the project, and its build settings.
project_objects() {
	local spec number sources="" products="" target_ids=""
	for spec in "$@"; do
		number=${spec%% *}
		sources+="$(object_id "$number" 2), "
		products+="$(object_id "$number" 3), "
		target_ids+="$(object_id "$number" 5), "
	done
	cat <<OBJECTS
		$(object_id 00 2) = {isa = PBXGroup; children = ($sources$(object_id 00 3), ); sourceTree = "<group>"; };
		$(object_id 00 3) = {isa = PBXGroup; children = ($products); name = Products; sourceTree = "<group>"; };
		$(object_id 00 1) = {
			isa = PBXProject;
			buildConfigurationList = $(object_id 00 4);
			compatibilityVersion = "Xcode 14.0";
			developmentRegion = en;
			hasScannedForEncodings = 0;
			knownRegions = (
				en,
			);
			mainGroup = $(object_id 00 2);
			productRefGroup = $(object_id 00 3);
			projectDirPath = "";
			projectRoot = "";
			targets = ($target_ids);
		};
		$(object_id 00 4) = {
			isa = XCConfigurationList;
			buildConfigurations = (
				$(object_id 00 5),
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		};
		$(object_id 00 5) = {
			isa = XCBuildConfiguration;
			buildSettings = {
				ALWAYS_SEARCH_USER_PATHS = NO;
				IPHONEOS_DEPLOYMENT_TARGET = $IOS_DEPLOYMENT_TARGET;
				SDKROOT = iphoneos;
				SWIFT_VERSION = 5.0;
			};
			name = Release;
		};
OBJECTS
}
