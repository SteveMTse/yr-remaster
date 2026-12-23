#!/bin/bash
# Builds the Metal renderer's native layer, the Swift package in platform/apple/metal, for iOS as the
# dynamic framework yrmetal.framework (DllImport "yrmetal", OpenRA.Platforms.Metal) and joins the device's
# and the simulator's slices into yrmetal.xcframework. The shaders are not in it: the app bundles them.
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"

only_help_argument "Usage: platform/ios/native/build-yrmetal.sh
  Builds build/ios/native/out/yrmetal.xcframework from platform/apple/metal." "$@"

# The package has no version of its own, and a framework needs one. What the engine calls is what the C
# header declares, the same check that platform/apple/metal/build.sh makes of the macOS library.
swift_framework yrmetal 1.0 "$native_repo_root/platform/apple/metal" yrm_
