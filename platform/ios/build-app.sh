#!/bin/bash
# Build the iOS app build/ios/TARGET/YRHost.app: the engine and the yr mod, compiled for iOS by .NET 10, with
# the native frameworks that platform/ios/native/ builds and the game's files as the Mac app has them. It is
# for its owner's own devices only and is never distributed. The original game's archives are not in it:
# they go into the app's Documents folder. docs/design/ios-spike.md describes its parts.
#
# It builds the checkout first, as `make` does, and needs the network for what isn't there yet: the native
# libraries' source releases, .NET's packages for iOS, and the engine's country database each time that one
# is older than 30 days.
#
# Usage: platform/ios/build-app.sh TARGET VERSION
#   TARGET   simulator, for the iOS simulators on this Mac, or device, for iPhones and iPads, signed with
#            the development profile that Xcode made for the app's bundle id
#   VERSION  one to three numbers joined by dots, such as 1.0
# Then:    platform/ios/run-simulator.sh DEVICE
set -euo pipefail

usage() {
	sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# != 2)) || [[ ! $1 =~ ^(simulator|device)$ || ! $2 =~ ^[0-9]+(\.[0-9]+){0,2}$ ]]; then
	usage >&2
	exit 2
fi
target=$1
version=$2

cd "$(dirname "$0")/../.."
# shellcheck source=mod.config
. ./mod.config
# The Mod SDK lets a git-ignored user.config override mod.config; honour it the same way.
if [[ -f user.config ]]; then
	# shellcheck source=/dev/null
	. ./user.config
fi
# Xcode and the frameworks' folder, as the native libraries' scripts have them. .NET's iOS SDK also takes
# Xcode from DEVELOPER_DIR.
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh

data=build/ios/data
# An absolute path: dotnet runs from platform/ios.
output="$PWD/build/ios/$target"

# A library's framework is built once: delete it from build/ios/native/out to build it again. The Metal
# layer's and the app's own Swift layer's are built each time, from this checkout's Swift code; the latter
# links OpenAL Soft's. build-sdl2.sh makes both SDL frameworks.
build_frameworks() {
	local library
	for library in sdl2:SDL3 sdl2:SDL2 openal:soft_oal freetype:freetype6 lua:lua51; do
		if [[ ! -d $NATIVE_ROOT/out/${library#*:}.xcframework ]]; then
			"platform/ios/native/build-${library%%:*}.sh"
		fi
	done
	platform/ios/native/build-yrmetal.sh
	platform/ios/native/build-yrservices.sh
}

stage_data() {
	rm -rf "$data"
	mkdir -p "$data"
	copy_game_data "$data" "$version"
}

# Each library in the app needs a valid signature of its own: an app is killed as it loads one without, and
# `codesign --deep` doesn't check the libraries in the app's own folder.
verify_signatures() (
	shopt -s nullglob
	local code
	for code in "$1/YRHost" "$1"/*.dylib "$1"/Frameworks/*.framework; do
		if ! codesign --verify --strict "$code"; then
			echo "$code: no valid signature" >&2
			exit 1
		fi
	done
)

build_app() {
	local runtime=ios-arm64
	if [[ $target == simulator ]]; then
		runtime=iossimulator-arm64
	fi
	# Each build starts from scratch (D-258). .NET's iOS SDK judges by file dates what it needn't build again,
	# but `make` puts the engine's Release assemblies back into engine/bin with older dates than the Debug ones
	# that `make check` leaves there. An app built on top of an earlier one then held modules compiled ahead of
	# time against both builds of an assembly, and the runtime aborts as it starts. The SDK's stamps of what it
	# has signed, in the runtime's folder of YRHost/obj, go with the output: kept alone, they would pass the
	# libraries that it copies again as signed.
	rm -rf "$output" "platform/ios/YRHost/obj/Release/net10.0-ios/$runtime"
	# From platform/ios, whose global.json picks .NET 10. The checkout's own picks .NET 6, for the engine.
	(cd platform/ios && dotnet build YRHost/YRHost.csproj -c Release -r "$runtime" -nologo \
		-p:YRVersion="$version" -o "$output/")
	verify_signatures "$output/YRHost.app"
}

# This fetches the engine when it lacks one of this checkout's patches, and checks the imported files last.
# Given here, the setting overrides one from the environment, which could let placeholders into the app.
make ALLOW_IMPORT_PLACEHOLDERS=0
# shellcheck source=/dev/null
. "$ENGINE_DIRECTORY/packaging/functions.sh"
# shellcheck source=platform/apple/game-data.sh
. platform/apple/game-data.sh
build_frameworks
stage_data
build_app
echo "built: $output/YRHost.app"
