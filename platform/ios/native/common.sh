# shellcheck shell=bash
# Shared by the build-*.sh scripts beside it, which build the iOS app's native libraries as dynamic
# frameworks, one for each name that the engine's DllImports ask for (docs/design/ios-spike.md, D-253), and
# by the scripts in platform/ios that build, run, sign and test the app, which take Xcode, the frameworks'
# folder, the oldest iOS and the app's bundle ID from it.
# Source it: it only defines settings and functions. Everything it makes goes into $NATIVE_ROOT, under
# the git-ignored build/.

# The oldest iOS the app runs on: the Metal renderer's Swift package asks for iOS 18.
IOS_DEPLOYMENT_TARGET=18.0
# Every framework has two slices: devices, and the simulator on Apple silicon.
IOS_PLATFORMS=(ios-arm64 ios-arm64-simulator)

native_repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)
# The app's project, platform/ios/YRHost/YRHost.csproj, takes the frameworks from out/ in it.
NATIVE_ROOT="$native_repo_root/build/ios/native"

# app_bundle_id: prints the app's bundle ID, which its project names.
app_bundle_id() {
	local id
	id=$(sed -n 's|.*<ApplicationId>\(.*\)</ApplicationId>.*|\1|p' "$native_repo_root/platform/ios/YRHost/YRHost.csproj")
	if [[ -z $id ]]; then
		echo "platform/ios/YRHost/YRHost.csproj names no ApplicationId" >&2
		return 1
	fi
	echo "$id"
}

# only_help_argument USAGE ARGUMENT...: the scripts take no argument but -h or --help, which prints USAGE.
only_help_argument() {
	local usage=$1
	shift
	case "$#:${1:-}" in
		0:) ;;
		1:-h | 1:--help)
			echo "$usage"
			exit 0
			;;
		*)
			echo "$usage" >&2
			exit 2
			;;
	esac
}

# Xcode's tools for these scripts only, never system-wide (xcode-select).
if [ -z "${DEVELOPER_DIR:-}" ] && [ -d /Applications/Xcode.app/Contents/Developer ]; then
	export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
fi

# sdk_for PLATFORM: the name of the SDK that a slice is built against.
sdk_for() {
	case "$1" in
		ios-arm64) echo iphoneos ;;
		ios-arm64-simulator) echo iphonesimulator ;;
		*)
			echo "unknown platform: $1" >&2
			return 1
			;;
	esac
}

# sdk_path_for PLATFORM: the path of that SDK.
sdk_path_for() {
	xcrun --sdk "$(sdk_for "$1")" --show-sdk-path
}

# target_for PLATFORM: clang's target triple for a slice.
target_for() {
	case "$1" in
		ios-arm64) echo "arm64-apple-ios$IOS_DEPLOYMENT_TARGET" ;;
		ios-arm64-simulator) echo "arm64-apple-ios$IOS_DEPLOYMENT_TARGET-simulator" ;;
		*)
			echo "unknown platform: $1" >&2
			return 1
			;;
	esac
}

# cmake_build NAME PLATFORM OPTION...: configures and builds the source release in $SOURCE_DIR for one slice
# with CMake, in $NATIVE_ROOT/work/NAME/build-PLATFORM, with the library's own OPTIONs. Sets BUILD_DIR to that
# folder. CMake's output goes to build.log there, whose end a failure shows. The header padding lets
# make_framework give the library its framework's install name. CMake 4 refuses projects that ask for a CMake
# older than 3.5, as the releases of FreeType and OpenAL Soft that the Mac runs do, unless told the oldest
# policies to take.
cmake_build() {
	local name=$1 platform=$2 sdk_path
	shift 2
	if ! command -v cmake >/dev/null; then
		echo "$name: CMake is needed (brew install cmake)" >&2
		return 1
	fi
	sdk_path=$(sdk_path_for "$platform")
	BUILD_DIR="$NATIVE_ROOT/work/$name/build-$platform"
	rm -rf "$BUILD_DIR"
	mkdir -p "$BUILD_DIR"
	if ! {
		cmake -S "$SOURCE_DIR" -B "$BUILD_DIR" -DCMAKE_SYSTEM_NAME=iOS "-DCMAKE_OSX_SYSROOT=$sdk_path" \
			-DCMAKE_OSX_ARCHITECTURES=arm64 "-DCMAKE_OSX_DEPLOYMENT_TARGET=$IOS_DEPLOYMENT_TARGET" \
			-DCMAKE_BUILD_TYPE=Release "-DCMAKE_SHARED_LINKER_FLAGS=-Wl,-headerpad_max_install_names" \
			-DCMAKE_POLICY_VERSION_MINIMUM=3.5 "$@" &&
			cmake --build "$BUILD_DIR" --parallel "$(sysctl -n hw.ncpu)"
	} >"$BUILD_DIR/build.log" 2>&1; then
		echo "$name: CMake failed for $platform; the end of $BUILD_DIR/build.log:" >&2
		tail -n 30 "$BUILD_DIR/build.log" >&2
		return 1
	fi
}

# fetch_source NAME URL SHA256: the source release of a library, downloaded once into $NATIVE_ROOT/src and
# checked against its pinned SHA-256, then unpacked afresh into $NATIVE_ROOT/work/NAME/source. Sets
# SOURCE_DIR to that folder.
fetch_source() {
	local name=$1 url=$2 sha256=$3 archive actual
	archive="$NATIVE_ROOT/src/$name-${url##*/}"
	mkdir -p "$NATIVE_ROOT/src"
	if [ ! -f "$archive" ]; then
		curl --fail --silent --show-error --location --output "$archive.part" "$url"
		mv "$archive.part" "$archive"
	fi
	actual=$(shasum -a 256 "$archive" | cut -d ' ' -f 1)
	if [ "$actual" != "$sha256" ]; then
		echo "$archive has the SHA-256 $actual, not the pinned $sha256: delete it to download it again" >&2
		return 1
	fi
	SOURCE_DIR="$NATIVE_ROOT/work/$name/source"
	rm -rf "$SOURCE_DIR"
	mkdir -p "$SOURCE_DIR"
	tar -xf "$archive" -C "$SOURCE_DIR" --strip-components 1
}

# make_framework NAME VERSION PLATFORM DYLIB: NAME.framework for one slice, in
# $NATIVE_ROOT/work/NAME/PLATFORM, from the dynamic library that the library's own build made. Its binary
# takes the name that the DllImport asks for, and the install name under which the app finds it in its
# Frameworks folder.
make_framework() {
	local name=$1 version=$2 platform=$3 dylib=$4 framework supported
	case "$platform" in
		ios-arm64) supported=iPhoneOS ;;
		ios-arm64-simulator) supported=iPhoneSimulator ;;
		*)
			echo "unknown platform: $platform" >&2
			return 1
			;;
	esac
	framework="$NATIVE_ROOT/work/$name/$platform/$name.framework"
	rm -rf "$framework"
	mkdir -p "$framework"
	cp "$dylib" "$framework/$name"
	install_name_tool -id "@rpath/$name.framework/$name" "$framework/$name"
	# A bundle identifier allows no underscore.
	cat >"$framework/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleDevelopmentRegion</key>
	<string>en</string>
	<key>CFBundleExecutable</key>
	<string>$name</string>
	<key>CFBundleIdentifier</key>
	<string>dev.yrremaster.native.${name//_/-}</string>
	<key>CFBundleInfoDictionaryVersion</key>
	<string>6.0</string>
	<key>CFBundleName</key>
	<string>$name</string>
	<key>CFBundlePackageType</key>
	<string>FMWK</string>
	<key>CFBundleShortVersionString</key>
	<string>$version</string>
	<key>CFBundleVersion</key>
	<string>$version</string>
	<key>CFBundleSupportedPlatforms</key>
	<array>
		<string>$supported</string>
	</array>
	<key>MinimumOSVersion</key>
	<string>$IOS_DEPLOYMENT_TARGET</string>
</dict>
</plist>
PLIST
	# Changing the install name voids the linker's signature. The app's build signs the framework again with
	# the app's identity; this ad hoc signature only keeps the slice valid until then.
	codesign --force --sign - "$framework/$name"
}

# require_exports NAME PLATFORM SYMBOL...: fails unless the slice's binary exports every symbol named (with
# its leading underscore): what the engine's DllImports call must be there to find.
require_exports() {
	local name=$1 platform=$2 binary exports symbol missing=0
	shift 2
	# A list that a caller read from somewhere and found empty would check nothing.
	if (($# == 0)); then
		echo "require_exports $name: no symbols to look for" >&2
		return 1
	fi
	binary="$NATIVE_ROOT/work/$name/$platform/$name.framework/$name"
	exports=$(nm -gU "$binary" | awk '{ print $NF }')
	for symbol in "$@"; do
		if ! grep -qx -- "$symbol" <<<"$exports"; then
			echo "$binary doesn't export $symbol" >&2
			missing=1
		fi
	done
	return "$missing"
}

# swift_framework NAME VERSION PACKAGE PREFIX [FRAMEWORK...]: builds the dynamic library product NAME of the
# Swift package in PACKAGE for each slice as NAME.framework of version VERSION, and joins them into
# NAME.xcframework. Each slice must export every function whose name starts with PREFIX that the package's C
# header include/NAME.h declares, since C# calls them by name. The linker finds the FRAMEWORKs that the package
# links, which must be built already, in $NATIVE_ROOT/out.
swift_framework() {
	local name=$1 version=$2 package=$3 prefix=$4 platform scratch framework function
	shift 4
	local symbols=() swift_build=()
	while IFS= read -r function; do
		symbols+=("_$function")
	done < <(grep -oh "${prefix}[a-z0-9_]*(" "$package"/Sources/*/include/"$name.h" | tr -d '(' | sort -u)
	for platform in "${IOS_PLATFORMS[@]}"; do
		# A scratch folder of its own for each slice, so the Mac's build in the package's .build stays as it is.
		scratch="$NATIVE_ROOT/work/$name/build-$platform"
		swift_build=(swift build -c release --package-path "$package" --product "$name" --scratch-path "$scratch"
			--triple "$(target_for "$platform")" --sdk "$(sdk_path_for "$platform")"
			-Xlinker -headerpad_max_install_names)
		for framework in "$@"; do
			swift_build+=(-Xlinker -F -Xlinker "$NATIVE_ROOT/out/$framework.xcframework/$platform")
		done
		"${swift_build[@]}"
		make_framework "$name" "$version" "$platform" "$("${swift_build[@]}" --show-bin-path)/lib$name.dylib"
		require_exports "$name" "$platform" "${symbols[@]}"
	done
	make_xcframework "$name"
}

# make_xcframework NAME: $NATIVE_ROOT/out/NAME.xcframework from the slices that make_framework made.
make_xcframework() {
	local name=$1 output platform
	local slices=()
	output="$NATIVE_ROOT/out/$name.xcframework"
	for platform in "${IOS_PLATFORMS[@]}"; do
		slices+=(-framework "$NATIVE_ROOT/work/$name/$platform/$name.framework")
	done
	rm -rf "$output"
	mkdir -p "$NATIVE_ROOT/out"
	xcodebuild -create-xcframework "${slices[@]}" -output "$output" >/dev/null
	echo "$name: built $output"
}
