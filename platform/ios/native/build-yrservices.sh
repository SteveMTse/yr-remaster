#!/bin/bash
# Builds the iOS app's own Swift layer, the package in platform/apple/services, as the dynamic framework
# yrservices.framework (DllImport "yrservices", platform/ios/YRHost) and joins the device's and the
# simulator's slices into yrservices.xcframework. It links OpenAL Soft's framework, which
# build-openal.sh makes, to keep the game's sound going across interruptions (docs/design/ios-port.md).
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"

only_help_argument "Usage: platform/ios/native/build-yrservices.sh
  Builds build/ios/native/out/yrservices.xcframework from platform/apple/services, after
  platform/ios/native/build-openal.sh." "$@"

if [[ ! -d $NATIVE_ROOT/out/soft_oal.xcframework ]]; then
	echo "No $NATIVE_ROOT/out/soft_oal.xcframework: run platform/ios/native/build-openal.sh first" >&2
	exit 1
fi

# The package has no version of its own, and a framework needs one.
swift_framework yrservices 1.0 "$native_repo_root/platform/apple/services" yrs_ soft_oal
