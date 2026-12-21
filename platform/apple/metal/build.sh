#!/bin/sh
# Builds the native layer of the Metal renderer, libyrmetal (the Swift package in this folder),
# and installs it with its shaders into the engine's bin folder: OpenRA.Platforms.Metal loads the
# library from there and compiles the shaders at startup. See usage() for the arguments.
set -eu

usage() {
	cat <<USAGE
Usage: platform/apple/metal/build.sh [debug|release|test]

  debug, release  build libyrmetal (default: release) and install it and its shaders into
                  ENGINE_BIN (default: engine/bin at the repository root)
  test            run the package's tests on the GPU, under Metal's API validation
USAGE
}

if [ $# -gt 1 ]; then
	usage >&2
	exit 2
fi
case "${1:-release}" in
	-h | --help)
		usage
		exit 0
		;;
	debug | release | test) mode="${1:-release}" ;;
	*)
		usage >&2
		exit 2
		;;
esac

# Linux CI builds the C# side only; the renderer needs Metal.
if [ "$(uname -s)" != Darwin ]; then
	echo "Metal renderer: skipped (not macOS)"
	exit 0
fi

# A relative ENGINE_BIN is the caller's, so resolve it before leaving their folder.
root=$(cd "$(dirname "$0")/../../.." && pwd)
ENGINE_BIN="${ENGINE_BIN:-$root/engine/bin}"
case "$ENGINE_BIN" in
	/*) ;;
	*) ENGINE_BIN="$PWD/$ENGINE_BIN" ;;
esac

# The package needs Xcode's Swift toolchain: pick it for this run, never system-wide (xcode-select).
if [ -z "${DEVELOPER_DIR:-}" ] && [ -d /Applications/Xcode.app/Contents/Developer ]; then
	export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
fi

cd "$(dirname "$0")"
if [ "$mode" = test ]; then
	# An error or a warning of the validation layer stops the run, so a redundant state change or
	# a binding no draw reads fails the tests as a misuse does (man MetalValidation).
	export MTL_DEBUG_LAYER=1 MTL_DEBUG_LAYER_ERROR_MODE=assert MTL_DEBUG_LAYER_WARNING_MODE=assert
	exec swift test
fi

swift build -c "$mode" --arch arm64 --product yrmetal
bin=$(swift build -c "$mode" --arch arm64 --show-bin-path)

# The C# tests hold the P/Invoke declarations to the header; this holds the library to it.
exports=$(mktemp)
declarations=$(mktemp)
trap 'rm -f "$exports" "$declarations"' EXIT
nm -gU "$bin/libyrmetal.dylib" | sed -n 's/^.* _\(yrm_[a-z0-9_]*\)$/\1/p' | sort >"$exports"
grep -o 'yrm_[a-z0-9_]*(' Sources/CYRMetal/include/yrmetal.h | tr -d '(' | sort -u >"$declarations"
if ! diff "$declarations" "$exports" >&2; then
	echo "Metal renderer: libyrmetal's exports don't match yrmetal.h" >&2
	exit 1
fi

# Replace the shaders rather than add to them: one removed from the package must not linger.
mkdir -p "$ENGINE_BIN/yrmetal"
# A new file each time: macOS remembers the signature of the one it loaded, and kills a program that loads
# other contents from the same file.
rm -f "$ENGINE_BIN/libyrmetal.dylib"
cp "$bin/libyrmetal.dylib" "$ENGINE_BIN/"
rm -f "$ENGINE_BIN"/yrmetal/*.metal
cp Shaders/*.metal "$ENGINE_BIN/yrmetal/"

set -- Shaders/*.metal
echo "Metal renderer: installed libyrmetal.dylib and $# shaders into $ENGINE_BIN"
