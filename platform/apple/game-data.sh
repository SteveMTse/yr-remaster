# shellcheck shell=bash
# The game's files that the Mac app and the iOS app bundle beside their assemblies, shared by their builds
# (platform/macos/package-app.sh, platform/ios/build-app.sh). Source it: it only defines a function.

# copy_game_data DEST VERSION: copies the engine's and the mods' files into the folder DEST, which exists, as
# the engine's packaging does, and gives the mods the version VERSION. Run it from the repository root, with
# mod.config and the engine's packaging/functions.sh sourced, after `make`, which imports the mod's files.
copy_game_data() {
	local dest=$1 version=$2 path
	# The function's loop over its arguments ends at an empty one. Without it, set -u would stop the build.
	install_data "$ENGINE_DIRECTORY" "$dest" ""
	for path in $PACKAGING_COPY_ENGINE_FILES; do
		cp -R "$ENGINE_DIRECTORY/$path" "$dest/$path"
	done
	# Links become what they point to, or the app would need the checkout. Finder's attributes are left
	# behind, because codesign refuses files that have them.
	cp -LRX mods/* "$dest/mods/"
	sed -i '' "s|{DEV_VERSION}|$version|" "$dest"/mods/*/mod.yaml
	# The player would find the test maps among the missions. The mod mounts their folder only where it is: an
	# iOS app's bundle keeps no empty folder.
	rm -r "$dest/mods/$MOD_ID/maps/test"
}
