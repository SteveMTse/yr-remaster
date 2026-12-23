#!/bin/bash
# Builds FreeType 2.13.0, the Mac's version, for iOS as the dynamic framework freetype6.framework
# (DllImport "freetype6", OpenRA.Platforms.Default's FreeTypeFont) and joins the device's and the
# simulator's slices into freetype6.xcframework.
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"
only_help_argument "Usage: platform/ios/native/build-freetype.sh
  Builds build/ios/native/out/freetype6.xcframework from FreeType's source release." "$@"

FREETYPE_VERSION=2.13.0
fetch_source freetype6 \
	"https://download.savannah.gnu.org/releases/freetype/freetype-$FREETYPE_VERSION.tar.xz" \
	5ee23abd047636c24b2d43c6625dcafc66661d1aca64dec9e0d05df29592624c

for platform in "${IOS_PLATFORMS[@]}"; do
	# FreeType's own copy of zlib, and none of the libraries that the engine's fonts don't need: bzip2, PNG
	# glyphs, HarfBuzz and Brotli.
	cmake_build freetype6 "$platform" -DBUILD_SHARED_LIBS=ON -DFT_DISABLE_ZLIB=ON -DFT_DISABLE_BZIP2=ON \
		-DFT_DISABLE_PNG=ON -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_BROTLI=ON
	make_framework freetype6 "$FREETYPE_VERSION" "$platform" "$BUILD_DIR/libfreetype.dylib"
	require_exports freetype6 "$platform" _FT_Init_FreeType _FT_New_Memory_Face _FT_Set_Pixel_Sizes \
		_FT_Load_Char _FT_Done_Face
done

make_xcframework freetype6
