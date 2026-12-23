#!/bin/bash
# Builds the SDL 2 API for iOS: SDL 3.4.22 as SDL3.framework, and on it sdl2-compat 2.32.76, SDL's own
# implementation of the SDL 2 API on SDL 3, as SDL2.framework (DllImport "SDL2", SDL2-CS). Each one's
# device and simulator slices make an .xcframework. SDL 3 runs UIKit's scene life cycle, which an app built
# with the iOS 27 SDK needs and SDL 2 lacks (docs/design/ios-spike.md). The app hands itself to SDL with
# SDL_UIKitRunApp, so it needs no SDL2main.
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"
only_help_argument "Usage: platform/ios/native/build-sdl2.sh
  Builds build/ios/native/out/SDL3.xcframework and SDL2.xcframework from the source releases of SDL and
  sdl2-compat." "$@"

SDL3_VERSION=3.4.22
SDL2_COMPAT_VERSION=2.32.76
releases=https://github.com/libsdl-org

fetch_source SDL3 \
	"$releases/SDL/releases/download/release-$SDL3_VERSION/SDL3-$SDL3_VERSION.tar.gz" \
	60311d7eb782ba4db8dcf29c01c25e04071973a464a31dd96016dcdbe3ec9427
sdl3_source=$SOURCE_DIR
for platform in "${IOS_PLATFORMS[@]}"; do
	cmake_build SDL3 "$platform" -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TEST_LIBRARY=OFF -DSDL_TESTS=OFF \
		-DSDL_EXAMPLES=OFF -DSDL_INSTALL=OFF
	make_framework SDL3 "$SDL3_VERSION" "$platform" "$BUILD_DIR/libSDL3.dylib"
	require_exports SDL3 "$platform" _SDL_RunApp _SDL_Init _SDL_CreateWindow _SDL_Metal_CreateView
done
make_xcframework SDL3

fetch_source SDL2 \
	"$releases/sdl2-compat/releases/download/release-$SDL2_COMPAT_VERSION/sdl2-compat-$SDL2_COMPAT_VERSION.tar.gz" \
	36494b2094f0db24abdc8881c00ac584dc2e2b610d32cb2ffcd6aeac61eea936
patch -d "$SOURCE_DIR" -p1 -N -s -t -i "$native_repo_root/platform/ios/native/patches/sdl2-compat-ios.patch"
for platform in "${IOS_PLATFORMS[@]}"; do
	# Built against the headers of the SDL 3 beside it, which it loads when it is loaded itself.
	cmake_build SDL2 "$platform" "-DSDL3_INCLUDE_DIRS=$sdl3_source/include" -DSDL2COMPAT_TESTS=OFF \
		-DSDL2COMPAT_INSTALL=OFF
	make_framework SDL2 "$SDL2_COMPAT_VERSION" "$platform" "$BUILD_DIR/libSDL2-2.0.dylib"
	# The engine's first calls, and those that only the iOS app and the Metal renderer make.
	require_exports SDL2 "$platform" _SDL_Init _SDL_CreateWindow _SDL_PollEvent _SDL_GetError \
		_SDL_UIKitRunApp _SDL_Metal_CreateView _SDL_Metal_GetDrawableSize
done
make_xcframework SDL2
