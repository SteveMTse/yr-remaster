#!/bin/bash
# Builds Lua 5.1.5, the Lua that the engine's binding Eluant is written for, for iOS as the dynamic
# framework lua51.framework (DllImport "lua51") and joins the device's and the simulator's slices into
# lua51.xcframework. Lua's makefile builds its programs too, so the library is compiled here directly.
set -euo pipefail

# shellcheck source=platform/ios/native/common.sh
. "$(dirname "$0")/common.sh"
only_help_argument "Usage: platform/ios/native/build-lua.sh
  Builds build/ios/native/out/lua51.xcframework from Lua's source release." "$@"

LUA_VERSION=5.1.5
fetch_source lua51 "https://www.lua.org/ftp/lua-$LUA_VERSION.tar.gz" \
	2640fc56a795f29d28ef15e13c34a47e223960b0240e8cb0a82d9b0738695333

# The library is every source file but the interpreter's and the compiler's, and print.c, which only the
# compiler uses.
sources=()
for file in "$SOURCE_DIR"/src/*.c; do
	case "${file##*/}" in
		lua.c | luac.c | print.c) ;;
		*) sources+=("$file") ;;
	esac
done

# iOS's SDK declares system() unavailable, and os.execute calls it. In its place, after stdlib.h has
# declared the real one, comes a system() without a command processor, as the C standard allows: os.execute()
# says that there is none, and any command fails.
no_system="$NATIVE_ROOT/work/lua51/no_system.h"
cat >"$no_system" <<'C'
#include <stdlib.h>

static inline int yr_lua_no_system(const char *command)
{
	return command == NULL ? 0 : -1;
}

#define system(command) yr_lua_no_system(command)
C

for platform in "${IOS_PLATFORMS[@]}"; do
	build="$NATIVE_ROOT/work/lua51/build-$platform"
	rm -rf "$build"
	mkdir -p "$build"
	# What LUA_USE_POSIX turns on but io.popen, which iOS lacks too.
	xcrun clang -target "$(target_for "$platform")" -isysroot "$(sdk_path_for "$platform")" -O2 -dynamiclib \
		-Wl,-headerpad_max_install_names -DLUA_USE_MKSTEMP -DLUA_USE_ISATTY -DLUA_USE_ULONGJMP \
		-include "$no_system" "${sources[@]}" -o "$build/liblua51.dylib"
	make_framework lua51 "$LUA_VERSION" "$platform" "$build/liblua51.dylib"
	require_exports lua51 "$platform" _luaL_newstate _luaL_openlibs _luaL_loadbuffer _lua_pcall \
		_lua_pushcclosure _lua_close
done

make_xcframework lua51
