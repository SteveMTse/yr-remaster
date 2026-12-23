#!/bin/bash
# Builds OpenAL Soft 1.23.1, the Mac's version, for iOS as the dynamic framework soft_oal.framework
# (DllImport "soft_oal", OpenAL-CS) and joins the device's and the simulator's slices into
# soft_oal.xcframework.
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"
only_help_argument "Usage: platform/ios/native/build-openal.sh
  Builds build/ios/native/out/soft_oal.xcframework from OpenAL Soft's source release." "$@"

OPENAL_VERSION=1.23.1
fetch_source soft_oal "https://openal-soft.org/openal-releases/openal-soft-$OPENAL_VERSION.tar.bz2" \
	796f4b89134c4e57270b7f0d755f0fa3435b90da437b745160a49bd41c845b21

for platform in "${IOS_PLATFORMS[@]}"; do
	# The library alone, without HRTF data, which the game doesn't use. Without Core Audio, iOS's only
	# backend, it would play nothing, so the build fails instead.
	cmake_build soft_oal "$platform" -DLIBTYPE=SHARED -DALSOFT_UTILS=OFF -DALSOFT_NO_CONFIG_UTIL=ON \
		-DALSOFT_EXAMPLES=OFF -DALSOFT_INSTALL=OFF -DALSOFT_EMBED_HRTF_DATA=OFF -DALSOFT_REQUIRE_COREAUDIO=ON
	make_framework soft_oal "$OPENAL_VERSION" "$platform" "$BUILD_DIR/libopenal.dylib"
	require_exports soft_oal "$platform" _alcOpenDevice _alcCreateContext _alcMakeContextCurrent \
		_alGenSources _alBufferData _alSourcePlay
done

make_xcframework soft_oal
