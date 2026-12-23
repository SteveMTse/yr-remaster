#!/bin/bash
# Builds the Metal renderer's native layer, the Swift package in platform/apple/metal, for iOS as the
# dynamic framework yrmetal.framework (DllImport "yrmetal", OpenRA.Platforms.Metal) and joins the device's
# and the simulator's slices into yrmetal.xcframework. The shaders are not in it: the app bundles them.
set -euo pipefail

usage() {
	cat <<USAGE
Usage: platform/ios/native/build-yrmetal.sh
  Builds build/ios/native/out/yrmetal.xcframework from platform/apple/metal.
USAGE
}

case "${1:-}" in
	"") ;;
	-h | --help)
		usage
		exit 0
		;;
	*)
		usage >&2
		exit 2
		;;
esac

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"

# The package has no version of its own, and a framework needs one.
YRMETAL_VERSION=1.0
package="$native_repo_root/platform/apple/metal"

# What the engine calls is what the C header declares, the same check that platform/apple/metal/build.sh
# makes of the macOS library.
symbols=()
while IFS= read -r function; do
	symbols+=("_$function")
done < <(grep -o 'yrm_[a-z0-9_]*(' "$package/Sources/CYRMetal/include/yrmetal.h" | tr -d '(' | sort -u)

for platform in "${IOS_PLATFORMS[@]}"; do
	# A scratch folder of its own for each slice, so the Mac's build in the package's .build stays as it is.
	scratch="$NATIVE_ROOT/work/yrmetal/build-$platform"
	build=(swift build -c release --package-path "$package" --product yrmetal --scratch-path "$scratch"
		--triple "$(target_for "$platform")" --sdk "$(sdk_path_for "$platform")"
		-Xlinker -headerpad_max_install_names)
	"${build[@]}"
	make_framework yrmetal "$YRMETAL_VERSION" "$platform" "$("${build[@]}" --show-bin-path)/libyrmetal.dylib"
	require_exports yrmetal "$platform" "${symbols[@]}"
done

make_xcframework yrmetal
