#!/bin/bash
# Build build/YR Remaster.app: the whole game for Macs with Apple silicon, with its .NET runtime
# and the files that `make import` made, so it runs without this checkout. It is signed ad hoc, for
# its owner's own Macs only, and is never distributed. docs/design/mac-app.md describes its parts.
#
# It builds the checkout first, as `make` does, and needs the network for what isn't there yet: the
# .NET runtime that goes into the app, from NuGet, and the engine's country database, from GitHub,
# each time that one is older than 30 days.
#
# Usage: platform/macos/package-app.sh VERSION
#   VERSION  one to three numbers joined by dots, such as 1.0
# Then:  open "build/YR Remaster.app"
set -euo pipefail

usage() {
	sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# != 1)) || [[ ! $1 =~ ^[0-9]+(\.[0-9]+){0,2}$ ]]; then
	usage >&2
	exit 2
fi
version=$1

cd "$(dirname "$0")/../.."
# shellcheck source=mod.config
. ./mod.config
# The Mod SDK lets a git-ignored user.config override mod.config; honour it the same way.
if [[ -f user.config ]]; then
	# shellcheck source=/dev/null
	. ./user.config
fi

app="build/$PACKAGING_DISPLAY_NAME.app"
# The app is put together here, so that an earlier one stays until the new one is complete. A build
# that fails leaves the folder to be looked at, and the next one starts it afresh.
staging=build/package-app
staged="$staging/new.app"
earlier="$staging/earlier.app"
programs="$staged/Contents/MacOS"
# An absolute path: each .NET project reads a relative one from its own folder.
assemblies="$PWD/$programs/arm64"
resources="$staged/Contents/Resources"

# Puts the earlier app back when replace_app took it away and no new one came: the second rename failed, or
# the run was cut off before it. The new one still lies in the staging folder then. When it doesn't, the
# earlier one was about to be deleted and may be half gone, even if the new one has left its place since.
restore_earlier_app() {
	if [[ -e $earlier && -e $staged && ! -e $app ]]; then
		mv "$earlier" "$app"
	fi
}

# Deletes what an earlier run left and, at the end of this one, the earlier app. A file that is locked in the
# Finder stops it.
clear_staging() {
	if ! rm -rf "$staging"; then
		echo "package-app: couldn't delete $PWD/$staging. Nothing in it is needed: delete it by hand." >&2
		return 1
	fi
}

write_info_plist() {
	local plist="$staged/Contents/Info.plist"
	cp -X "$ENGINE_DIRECTORY/packaging/macos/Info.plist.in" "$plist"
	plutil -replace CFBundleDisplayName -string "$PACKAGING_DISPLAY_NAME" "$plist"
	plutil -replace CFBundleName -string "$PACKAGING_DISPLAY_NAME" "$plist"
	plutil -replace CFBundleIdentifier -string local.yr-remaster "$plist"
	plutil -replace CFBundleIconFile -string "$MOD_ID.icns" "$plist"
	plutil -replace CFBundleShortVersionString -string "$version" "$plist"
	plutil -replace CFBundleVersion -string "$version" "$plist"
	plutil -replace ModId -string "$MOD_ID" "$plist"
	plutil -replace FaqUrl -string "$PACKAGING_FAQ_URL" "$plist"
	# The oldest that the renderer's library loads on.
	plutil -replace LSMinimumSystemVersion -string 15.0 "$plist"
	plutil -replace LSApplicationCategoryType -string public.app-category.strategy-games "$plist"
	plutil -replace GCSupportsGameMode -bool YES "$plist"
	plutil -replace NSHighResolutionCapable -bool YES "$plist"
	# With these the launcher would make the app the account's handler of links to public servers.
	plutil -remove CFBundleURLTypes "$plist"
	plutil -remove JoinServerUrlScheme "$plist"
}

build_launcher() {
	local source="$ENGINE_DIRECTORY/packaging/macos"
	clang "$source/launcher.m" -o "$programs/Launcher" -framework AppKit -target arm64-apple-macos10.15
	clang "$source/apphost.c" -o "$programs/game-host" -framework AppKit -target arm64-apple-macos10.15
	# By this name the launcher starts its host. Ours comes first, to ask for the Metal renderer (D-240).
	cp -X platform/macos/start-game.sh "$programs/apphost-arm64"
}

build_icon() {
	local iconset="$staging/app.iconset" size
	mkdir "$iconset"
	for size in 16 32 128 256 512; do
		cp "packaging/artwork/icon_${size}x$size.png" "$iconset/"
		cp "packaging/artwork/icon_$((2 * size))x$((2 * size)).png" "$iconset/icon_${size}x$size@2x.png"
	done
	iconutil --convert icns "$iconset" -o "$resources/$MOD_ID.icns"
}

build_assemblies() {
	install_assemblies "$ENGINE_DIRECTORY" "$assemblies" osx-arm64 net6 True \
		"$PACKAGING_COPY_CNC_DLL" "$PACKAGING_COPY_D2K_DLL"
	# What the SDK's install_mod_assemblies runs, but that carries on when the build fails.
	dotnet publish -c Release -p:TargetPlatform=osx-arm64 -r osx-arm64 -p:PublishDir="$assemblies" \
		--self-contained true
	ENGINE_BIN="$assemblies" platform/apple/metal/build.sh release
}

copy_data() {
	local path
	# The function's loop over its arguments ends at an empty one. Without it, set -u would stop the build.
	install_data "$ENGINE_DIRECTORY" "$resources" ""
	for path in $PACKAGING_COPY_ENGINE_FILES; do
		cp -R "$ENGINE_DIRECTORY/$path" "$resources/$path"
	done
	# Links become what they point to, or the app would need the checkout. Finder's attributes are left
	# behind, because codesign refuses files that have them.
	cp -LRX mods/* "$resources/mods/"
	sed -i '' "s|{DEV_VERSION}|$version|" "$resources"/mods/*/mod.yaml
	# The player would find the test maps among the missions. The mod mounts their folder, so it stays.
	rm -r "$resources/mods/$MOD_ID/maps/test"
	mkdir "$resources/mods/$MOD_ID/maps/test"
}

sign() {
	# The app is for every account, and codesign adds a file to it with the permissions that the umask leaves.
	umask 022
	codesign --force --deep --sign - "$staged"
	codesign --verify --deep --strict "$staged"
}

# Only renames stand between the earlier app and the new one. The earlier one is deleted after them.
replace_app() {
	if [[ -e $app ]]; then
		mv "$app" "$earlier"
	fi
	if ! mv "$staged" "$app"; then
		restore_earlier_app
		return 1
	fi
}

restore_earlier_app
clear_staging
# This fetches the engine when it lacks one of this checkout's patches, and checks the imported files last.
# Given here, the setting overrides one from the environment, which could let placeholders into the app.
make ALLOW_IMPORT_PLACEHOLDERS=0
# shellcheck source=/dev/null
. "$ENGINE_DIRECTORY/packaging/functions.sh"
mkdir -p "$assemblies" "$resources"
write_info_plist
build_launcher
build_icon
build_assemblies
copy_data
# The importers write their files for this account alone, and a copy keeps that. An account whose umask lets others
# write would let them change the app.
chmod -R a+rX,go-w "$staged"
python3 tools/macos/check_app.py "$staged"
sign
replace_app
echo "built: $PWD/$app"
clear_staging
