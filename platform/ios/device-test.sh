#!/bin/bash
# Play one of the XCUITests of platform/ios/DeviceTests.swift, whose taps reach the game as a finger's do, on a
# connected iPhone or iPad or on a simulator, with the game that build-app.sh built for it:
#   UnitOrderTests  M12's unit order: a tap selects the player's MCV on a skirmish map and a tap on open ground
#                   sends it there
#   TouchTests      M13b's touch controls on the touch test map (mods/yr/maps/test/touch), which the script puts in
#                   the app's folder of maps for the run and takes out after it (on a device, by emptying its
#                   map.yaml). The engine saves the settings that the test's launch arguments change, so the app's
#                   settings are kept aside and put back after the run. The map's verdicts come back from the
#                   game's lua.log, and the script fails if one failed
#   KeyboardTests   M13b's on-screen keyboard in the skirmish lobby
#   ListTests       M13b's lists: a finger drags the lobby's faction list, and a tap chooses from it
#   SkirmishTests   M13e's skirmish by touch on its test map (mods/yr/maps/test/touch-skirmish), put in and taken out,
#                   its settings kept and its verdicts read, as for TouchTests (D-261)
#   PerformanceTests
#                   M13e's frame rate and memory on the renderers' benchmark map (mods/yr/maps/test/perf-skirmish),
#                   put in and taken out as for TouchTests, played to its end at the app's own settings, which are
#                   kept and put back (D-260). The run's logs go to build/perf/ios/, named after the test, the
#                   device's model and the run's start, and tools/perf/device_summary.py sums them up there; the
#                   script fails if the game didn't reach its end
#   LifecycleTests  M13a's life cycle on the same map: ten minutes in the background, then, after iOS ends the app,
#                   the restore by the next start's main menu, whose Continue loads the save (D-294). The run's log
#                   goes to build/perf/ios/ as for PerformanceTests, and the script fails if the game stood still
#                   after the return, or if the next start's debug.log lacks the line that the game writes once it
#                   has resumed the save, which also gives the restore's time
#   ImportTests     M13d's import of the game's files from the Files app (D-304). The game's Documents are kept
#                   aside, all but the archives that the import installs (the test files of yr-content's required
#                   packages), and the game gets those back as its whole Documents, so that its installer asks
#                   for its files; on a device that empties the game's whole container first (D-281). Those
#                   archives, from the game's folder (YR_ORIGINAL_DIR, else ~/Games/RA2), and an empty folder go
#                   into the Documents of the app that runs the tests, which is signed again with the two keys
#                   that let the Files app show them. The test answers the installer's folder picker with a
#                   cancel, the empty folder and the archives' folder; the script then checks install.log and that
#                   each archive installed is the game's own byte for byte, copies the game folder's over any that
#                   isn't and empties the app that ran the tests. On a device it then starts the game once, which
#                   keeps its archives out of the device's backups again and says which mod it loads
# A game that a test plays saves itself whenever the app leaves the screen, as for a call, an alert or Control
# Center, over the player's autosave, so each test keeps the autosave and its mark to be resumed aside, with its
# settings, and puts them back; the test ends the app after it, without that save.
# The lobby's two play an iPhone's compact lobby as well as a larger screen's (D-283). They also keep aside the
# skirmish lobby that the engine saves at each change in it, so that they start from the engine's own lobby. The main
# menu offers a game that the player left in the background as its first entry, which moves the entries that they
# tap: they refuse to run while one is marked.
# The game's content must be in its Documents already: run-simulator.sh puts it there on a simulator, and on a
# device see docs/design/ios-spike.md, "On a device". The app that runs the tests is signed for TEAM as the game
# is; on a device Xcode makes its profile on the first run, which needs this Mac unlocked. A device must be
# unlocked, with Auto-Lock set to Never, as the life-cycle test leaves it alone for ten minutes: the script refuses
# a locked one. The screens that the test keeps go to build/screens/ios-device-test/TEST/, each as NAME.png.
# The game's files that a test changes are kept aside in ~/Library/Application Support/yr-remaster/device-test-kept/,
# in a folder for each device, named by its model, or a simulator's name, and a hash of its identifier, outside any
# checkout, each under its path in the game's container, until it is back in its place, or dropped by an ImportTests
# run that stops before it changed anything. A file that a run couldn't put back stays there, the only copy of the
# game's own, and so does every file of a run stopped during the test, whose game may still be running and would save
# itself over what was put back. The run fails, and the next run on that device refuses to start until they have been
# copied back (xcrun devicectl device copy to) and the folder removed. The copies are made in a .partial folder, and
# are on the disk before it becomes the kept one. ImportTests keeps the game's whole Documents there, in import/, all
# but the archives that the import installs, which the game's folder holds; a run that stops once it has begun to
# replace them, before it has them back, says how to put them back.
#
# Usage: platform/ios/device-test.sh TEAM DEVICE [TEST]
#   TEAM    the ten-character ID of the team that signs the game, as provision.sh takes it
#   DEVICE  the name or identifier of a connected iPhone or iPad, as `xcrun devicectl list devices` shows them,
#           or of a simulator, as `xcrun simctl list devices available` shows them
#   TEST    UnitOrderTests, the default, TouchTests, KeyboardTests, ListTests, SkirmishTests, PerformanceTests,
#           LifecycleTests or ImportTests
set -euo pipefail

# The comment above, up to the first line that isn't one.
usage() {
	awk 'NR == 1 { next } !/^#/ { exit } { sub(/^# ?/, ""); print }' "$0"
}

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
	usage
	exit 0
fi
if (($# < 2 || $# > 3)) || [[ ! $1 =~ ^[A-Z0-9]{10}$ ]]; then
	usage >&2
	exit 2
fi
team=$1
device=$2
test=${3:-UnitOrderTests}
# The test map that each test plays, and whether it plays in the skirmish lobby or the installer.
map_name=
lobby_test=false
import_test=false
case $test in
UnitOrderTests) ;;
TouchTests) map_name='touch' ;;
SkirmishTests) map_name='touch-skirmish' ;;
PerformanceTests | LifecycleTests) map_name='perf-skirmish' ;;
KeyboardTests | ListTests) lobby_test=true ;;
ImportTests) import_test=true ;;
*)
	usage >&2
	exit 2
	;;
esac

cd "$(dirname "$0")/../.."
# shellcheck source=platform/ios/native/common.sh
. platform/ios/native/common.sh
# shellcheck source=platform/ios/xcode-project.sh
. platform/ios/xcode-project.sh

bundle_id=$(app_bundle_id)
# A simulator is known by its name or UDID among the available ones; anything else is a device. The list is read
# to its end, as an early exit could fail simctl's write and with it the pipeline. The UDID comes first, as the name
# may have spaces.
simulator=$(xcrun simctl list devices available | awk -v device="$device" '
	!found && match($0, /\([0-9A-F-]{36}\)/) {
		name = substr($0, 1, RSTART - 1)
		gsub(/^ +| +$/, "", name)
		udid = substr($0, RSTART + 1, RLENGTH - 2)
		if (name == device || udid == device) {
			print udid " " name
			found = 1
		}
	}')
simulator_name=${simulator#* }
simulator=${simulator%% *}
if [[ -n $simulator ]]; then
	platform=simulator
	sdk=iphonesimulator
	destination="platform=iOS Simulator,id=$simulator"
else
	platform=device
	sdk=iphoneos
	destination=$(xcode_destination "$device")
fi
game=build/ios/$platform/YRHost.app
if [[ ! -d $game ]]; then
	echo "No $game: build it with platform/ios/build-app.sh $platform VERSION" >&2
	exit 1
fi
project=build/ios/device-test
screens=build/screens/ios-device-test/$test
rm -rf "$project" "$screens"
mkdir -p "$project" "$screens"
cp platform/ios/DeviceTests.swift "$project/"
write_xcode_project "$project" DeviceTests ui-tests "$bundle_id" "$team"

# run_xcodebuild ACTION ARGUMENT...: xcodebuild for the device or simulator, its log in the project's folder.
run_xcodebuild() {
	local action=$1
	shift
	xcodebuild -destination "$destination" "$@" "$action" >"$project/$action.log" 2>&1 && return
	echo "xcodebuild $action failed; the end of $project/$action.log:" >&2
	tail -n 20 "$project/$action.log" >&2
	return 1
}

# The files of the game's data container, by their paths in it. On a simulator the container is a folder of
# this Mac's, which moves when the test installs the game again, so it is looked up at each use; on a device
# devicectl copies to and from it, over the files that are there. It removes nothing: its option that removes
# files (--remove-existing-content) empties the whole container wherever it is pointed, the game's files and
# saves with it.
if [[ $platform == simulator ]]; then
	xcrun simctl bootstatus "$simulator" -b >/dev/null
	xcrun simctl install "$simulator" "$game"
	app_container() {
		xcrun simctl get_app_container "$simulator" "$bundle_id" data
	}
	if [[ ! -d $(app_container)/Documents/Content/yr ]]; then
		echo "The game on $device has no content: install it with platform/ios/run-simulator.sh" >&2
		exit 1
	fi
	put_app_file() {
		local container
		container=$(app_container) || return 1
		rm -rf "${container:?}/$1"
		mkdir -p "$(dirname "$container/$1")"
		cp -cR "$2" "$container/$1"
	}
	get_app_file() {
		cp "$(app_container)/$1" "$2" 2>/dev/null
	}
	remove_app_file() {
		local container
		container=$(app_container) || return 1
		rm -rf "${container:?}/$1"
	}
else
	copy_app_file() {
		xcrun devicectl device copy "$1" --quiet --device "$device" --domain-type appDataContainer \
			--domain-identifier "$bundle_id" "${@:2}"
	}
	put_app_file() {
		copy_app_file to --source "$2" --destination "$1"
	}
	get_app_file() {
		copy_app_file from --source "$1" --destination "$2" >/dev/null 2>&1
	}
fi

# Whether the game's container holds a file. On a device, by the listing of its Documents that list_documents read,
# as a copy that fails can't tell a file that isn't there from a device that didn't answer.
if [[ $platform == simulator ]]; then
	list_documents() {
		:
	}
	app_file_exists() {
		local container
		container=$(app_container) || {
			echo "The game's container on $device can't be found" >&2
			exit 1
		}
		[[ -e $container/$1 ]]
	}
else
	# The listing names each file by its path below Documents, its folders' files too, as on Wenbo's iPhone on
	# 24 December: "settings.yaml", "Content/yr/<archive>". The game's content, which every run needs, proves that
	# shape before anything of the game's is kept by it, as a file that the listing misses would go unkept.
	# read_listing FILE: the listing of the game's Documents into FILE.
	read_listing() {
		xcrun devicectl device info files --quiet --device "$device" --domain-type appDataContainer \
			--domain-identifier "$bundle_id" --subdirectory Documents --json-output "$1"
	}
	list_documents() {
		read_listing "$project/documents.json"
		python3 -c 'import json, sys
files = json.load(open(sys.argv[1], encoding="utf-8"))["result"]["files"]
sys.exit(0 if any(entry["relativePath"].startswith("Content/yr/") for entry in files) else 1)' \
			"$project/documents.json" || {
			echo "The listing of the game's files on $device doesn't show Content/yr; nothing was changed" >&2
			exit 1
		}
	}
	app_file_exists() {
		local answer
		answer=$(python3 -c 'import json, sys
files = json.load(open(sys.argv[1], encoding="utf-8"))["result"]["files"]
print("yes" if any(entry["relativePath"] == sys.argv[2] for entry in files) else "no")' \
			"$project/documents.json" "${1#Documents/}") || {
			echo "The listing of the game's files in $project/documents.json can't be read" >&2
			exit 1
		}
		[[ $answer == yes ]]
	}
fi

# ImportTests' stage (D-304). The import installs the archives that yr-content's required packages test for, by their
# paths below Documents: the installer asks for the game's files where one of them is missing. They come from the
# game's folder, which the test finds by its name in the Documents of the app that runs it, beside an empty folder.
original=${YR_ORIGINAL_DIR:-$HOME/Games/RA2}
game_folder="YR game files"
empty_folder="YR empty folder"
import_files=()
runner=
runner_id=
# Whether the test's folders went into the app that runs the tests, which then has to be emptied.
runner_staged=false
# Whether the game has to start once at the end, to mark its Content again (start_game_once).
game_to_start=false
# How far the run has changed the game's files: kept, its Documents kept aside and nothing changed yet; replacing,
# its Documents being replaced by those, all but the archives; replaced, that done.
import_state=
# Whether every archive is back in the game's Documents after the run.
archives_back=true

# The archives that the import installs, as the game's own yr-content names them (tools/ios/import_stage.py).
read_import_files() {
	local file listed
	((${#import_files[@]} == 0)) || return 0
	listed=$(python3 tools/ios/import_stage.py archives "$game/mods/yr-content/mod.yaml") || exit 1
	while IFS= read -r file; do
		import_files+=("$file")
	done <<<"$listed"
}

if [[ $platform == simulator ]]; then
	# keep_documents FOLDER: the game's Documents into FOLDER, all but the archives.
	keep_documents() {
		local container file
		container=$(app_container) || return 1
		mkdir -p "$(dirname "$1")" && cp -cR "$container/Documents" "$1" || return 1
		for file in "${import_files[@]}"; do
			rm -f "${1:?}/$file"
		done
	}
	# replace_documents FOLDER: the game's Documents become FOLDER's files.
	replace_documents() {
		local container
		container=$(app_container) || return 1
		rm -rf "${container:?}/Documents"
		cp -cR "$1" "$container/Documents"
	}
	install_runner() {
		xcrun simctl install "$simulator" "$runner"
	}
	# put_runner_documents FOLDER: the Documents of the app that runs the tests become FOLDER's files.
	put_runner_documents() {
		local container
		container=$(xcrun simctl get_app_container "$simulator" "$runner_id" data) || return 1
		rm -rf "${container:?}/Documents"
		cp -cR "$1" "$container/Documents"
	}
	# The run installed the game on the simulator again, which ended it if it ran: until the test starts it, nothing
	# changes its files.
	documents_unchanged() {
		:
	}
else
	# same_files LISTING FOLDER [PATH...]: whether a listing of the game's Documents, but for the paths given, has the
	# files that FOLDER has, each of the same size, and no others; prints those that differ.
	same_files() {
		python3 tools/ios/import_stage.py compare "$@"
	}
	# Copies each entry of the game's Documents, all but the archives, in one copy unless an archive lies below it,
	# and checks the copies against the listing that list_documents read.
	keep_documents() {
		local entry entries
		entries=$(python3 tools/ios/import_stage.py keep "$project/documents.json" "${import_files[@]}") || return 1
		mkdir -p "$1"
		while IFS= read -r entry; do
			[[ -n $entry ]] || continue
			mkdir -p "$(dirname "$1/$entry")"
			copy_app_file from --source "Documents/$entry" --destination "$1/$entry" >/dev/null || return 1
		done <<<"$entries"
		same_files "$project/documents.json" "$1" "${import_files[@]}" >"$project/unkept.txt" || {
			echo "These files of the game's on $device weren't kept whole:" \
				"$(tr '\n' ' ' <"$project/unkept.txt")" >&2
			return 1
		}
	}
	# documents_unchanged FOLDER: whether the game's Documents still hold what FOLDER kept of them, the archives aside,
	# just before the copy that empties them: a game left running there may have saved since they were kept.
	documents_unchanged() {
		read_listing "$project/rechecked.json" || return 1
		same_files "$project/rechecked.json" "$1" "${import_files[@]}" >"$project/changed.txt" && return
		echo "These files of the game's on $device changed after they were kept aside, as if the game ran there:" \
			"$(tr '\n' ' ' <"$project/changed.txt")- end the game there and run the test again" >&2
		return 1
	}
	# devicectl's removal empties the game's whole container (D-281); a listing then shows what came back.
	replace_documents() {
		copy_app_file to --source "$1" --destination Documents --remove-existing-content true || return 1
		read_listing "$project/replaced.json" || return 1
		same_files "$project/replaced.json" "$1" >"$project/unreplaced.txt" || {
			echo "These files of the game's on $device didn't come back whole:" \
				"$(tr '\n' ' ' <"$project/unreplaced.txt")" >&2
			return 1
		}
	}
	install_runner() {
		xcrun devicectl device install app --quiet --device "$device" "$runner" >/dev/null
	}
	put_runner_documents() {
		xcrun devicectl device copy to --quiet --device "$device" --domain-type appDataContainer \
			--domain-identifier "$runner_id" --source "$1" --destination Documents --remove-existing-content true
	}
fi

# Puts the test's two folders into the Documents of the app that runs the tests, which the Files app shows with two
# keys of its Info.plist. Xcode makes that app from a copy of its own and gives it none of the project's keys, so
# they go into the built app, which is signed again as Xcode signed it: by the same identity, with the same
# entitlements, or on a simulator ad hoc. Nothing of the game's changes here.
stage_runner() {
	local identity=- stage=$project/import-stage file
	runner=$products/Release-$sdk/DeviceTests-Runner.app
	# Called in a condition, a function runs on past a command that fails, whatever set -e says: each step is checked.
	if ! runner_id=$(plutil -extract CFBundleIdentifier raw "$runner/Info.plist") ||
		! plutil -replace UIFileSharingEnabled -bool YES "$runner/Info.plist" ||
		! plutil -replace LSSupportsOpeningDocumentsInPlace -bool YES "$runner/Info.plist"; then
		echo "No $runner to let the Files app show the test's folders" >&2
		return 1
	fi
	if [[ $platform == device ]]; then
		if ! codesign -d --extract-certificates="$project/runner-certificate" "$runner" 2>/dev/null ||
			! identity=$(shasum -a 1 <"$project/runner-certificate0" | cut -d ' ' -f 1); then
			echo "$runner has no certificate to sign it with again" >&2
			return 1
		fi
	fi
	if ! codesign --force --sign "$identity" --preserve-metadata=entitlements --timestamp=none "$runner" \
		>"$project/runner-signing.log" 2>&1 ||
		! codesign --verify --strict "$runner" >>"$project/runner-signing.log" 2>&1; then
		echo "The app that runs the tests can't be signed again; see $project/runner-signing.log" >&2
		return 1
	fi
	# devicectl refuses to copy an empty folder to where nothing is yet, so the empty folder holds a hidden file, which
	# the Files app doesn't show. The game's folder holds what the import reads of it: the archives, among them the one
	# by which the installer knows the folder (mods/yr-content/installer/origin.yaml).
	if ! mkdir -p "$stage/$empty_folder" "$stage/$game_folder" || ! : >"$stage/$empty_folder/.stage"; then
		echo "The test's folders can't be made in $stage" >&2
		return 1
	fi
	for file in "${import_files[@]}"; do
		if ! cp -c "$original/${file##*/}" "$stage/$game_folder/"; then
			echo "The test's folders can't be made in $stage" >&2
			return 1
		fi
	done
	if ! install_runner; then
		echo "The app that runs the tests can't be installed on $device" >&2
		return 1
	fi
	runner_staged=true
	if ! put_runner_documents "$stage"; then
		echo "The test's folders can't be put in the app that runs the tests on $device" >&2
		return 1
	fi
}

# Takes the test's folders out of the app that runs the tests, once they went in: an empty folder copied over its
# Documents with the removal empties its container, as devicectl refuses an empty folder only where nothing is yet.
unstage_runner() {
	[[ $runner_staged == true ]] || return 0
	mkdir -p "$project/import-unstage"
	put_runner_documents "$project/import-unstage" && return
	echo "The test's folders stay in $runner_id on $device" >&2
	[[ $platform == simulator ]] ||
		echo "The device's backups would take them: empty that app with mkdir -p '$PWD/$project/import-unstage'" \
			"&& xcrun devicectl device copy to --device '$device' --domain-type appDataContainer" \
			"--domain-identifier $runner_id --source '$PWD/$project/import-unstage' --destination Documents" \
			"--remove-existing-content true" >&2
	return 1
}

# Whether the game's folder holds each archive as the game on the device has it, as the archives come back from there
# alone after the test.
check_sources() {
	local documents=$project/documents.json unmatched
	[[ $platform == device ]] || documents=$(app_container)/Documents
	unmatched=$(python3 tools/ios/import_stage.py sources "$documents" "$original" "${import_files[@]}") && return
	[[ -z $unmatched ]] ||
		echo "$original doesn't hold these archives as the game on $device has them, and they come back from there" \
			"after the test: $(tr '\n' ' ' <<<"$unmatched")" >&2
	return 1
}

# log_has TEXT COUNT: whether ImportTests' install.log has COUNT lines with TEXT, as GameFolderSourceResolver writes
# them.
log_has() {
	local found
	found=$(grep -cF -- "$1" "$project/install.log")
	[[ $found == "$2" ]] && return
	echo "install.log has $found lines with \"$1\" where the test gives $2; see $project/install.log" >&2
	return 1
}

# Judges the import: each archive must be the game's own byte for byte, and install.log must have a line for the
# test's cancel and for each folder that it opened. Each archive that isn't is copied from the game's folder.
judge_import() {
	local file name installed=0 verdict=0
	mkdir -p "$project/installed"
	for file in "${import_files[@]}"; do
		name=${file##*/}
		if get_app_file "Documents/$file" "$project/installed/$name" &&
			cmp -s "$project/installed/$name" "$original/$name"; then
			installed=$((installed + 1))
		elif ! put_app_file "Documents/$file" "$original/$name"; then
			archives_back=false
		fi
	done
	echo "The import installed $installed of the ${#import_files[@]} archives, each the game's own"
	((installed == ${#import_files[@]})) || verdict=1
	get_app_file Documents/Logs/install.log "$project/install.log" || : >"$project/install.log"
	log_has "The player gave no folder." 1 || verdict=1
	log_has "folder picker gave no folder" 0 || verdict=1
	log_has "Looking for " 2 || verdict=1
	log_has " doesn't hold " 1 || verdict=1
	log_has "can't be asked for or read" 0 || verdict=1
	return "$verdict"
}

put_archives_back() {
	local file
	for file in "${import_files[@]}"; do
		put_app_file "Documents/$file" "$original/${file##*/}" || archives_back=false
	done
}

# Says how to put back by hand what ImportTests kept of the game's files.
print_import_restore() {
	local file
	echo "The game's Documents on $device, all but the archives that the import installs, are kept in" \
		"$kept/import/Documents. End the game there if it is still running, copy them back as its whole Documents," \
		"copy the archives from $original, and remove $kept:" >&2
	if [[ $platform == device ]]; then
		echo "The first copy empties the game's whole container (D-281), and with it what the game saved after this" \
			"run began:" >&2
		echo "  xcrun devicectl device copy to --device '$device' --domain-type appDataContainer" \
			"--domain-identifier $bundle_id --source '$kept/import/Documents' --destination Documents" \
			"--remove-existing-content true" >&2
		for file in "${import_files[@]}"; do
			echo "  xcrun devicectl device copy to --device '$device' --domain-type appDataContainer" \
				"--domain-identifier $bundle_id --source '$original/${file##*/}' --destination 'Documents/$file'" >&2
		done
		echo "Then start the game once there: as it starts, it keeps its files out of the device's backups again." >&2
	else
		echo "  into the folder that \`xcrun simctl get_app_container '$simulator' $bundle_id data\` gives" >&2
	fi
}

# Puts the game's files back after ImportTests, as far as the run changed them, judging the import if the test ran.
# What can't be put back stays kept, and the next run refuses to start.
finish_import() {
	local verdict=0
	archives_back=true
	case $import_state in
	replacing)
		if replace_documents "$kept/import/Documents"; then
			put_archives_back
		else
			archives_back=false
		fi
		;;
	replaced)
		if [[ $ran != true ]]; then
			put_archives_back
		elif ! judge_import; then
			echo "The import failed; its screens are in $screens" >&2
			verdict=1
		fi
		;;
	esac
	if [[ $archives_back == true ]]; then
		rm -rf "$kept/import"
	else
		print_import_restore
		verdict=1
	fi
	[[ $platform == simulator || $import_state == kept || $archives_back == false ]] || game_to_start=true
	return "$verdict"
}

# Starts the game once, after ImportTests brought its Content back without the mark that keeps it out of the device's
# backups, which the game sets as it starts (Program.cs, StartServices). Its console says which mod it loads: yr
# alone, with all of its files, or then yr-content's installer.
start_game_once() {
	local launcher console
	xcrun devicectl device process launch --quiet --device "$device" --terminate-existing --console "$bundle_id" \
		>"$project/started.log" 2>&1 &
	launcher=$!
	sleep 15
	# devicectl hands the signal on to the game, and ends once the game has.
	kill -TERM "$launcher" 2>/dev/null
	for _ in 1 2 3 4 5 6 7 8 9 10; do
		kill -0 "$launcher" 2>/dev/null || break
		sleep 1
	done
	kill -KILL "$launcher" 2>/dev/null && echo "The game may still be running on $device" >&2
	wait "$launcher" 2>/dev/null
	console=$(tr -d '\r' <"$project/started.log")
	if ! grep -Eq '(^| )Loading mod: yr$' <<<"$console" || grep -Eq '(^| )Loading mod: yr-content$' <<<"$console"; then
		echo "The game on $device didn't start with all of its files; its console is in $project/started.log" >&2
		return 1
	fi
}

if [[ $import_test == true ]]; then
	read_import_files
	if [[ ! -d $original ]]; then
		echo "No game folder at $original: set YR_ORIGINAL_DIR to it" >&2
		exit 1
	fi
fi

# A test map goes into the game's folder of maps in its Documents, which has one for each version.
version=$(sed -n -E 's/^[[:space:]]+Version: (.+)$/\1/p' "$game/mods/yr/mod.yaml" | head -n 1)
if [[ -z $version ]]; then
	echo "$game/mods/yr/mod.yaml names no version, which the game's folders of maps and saves go by" >&2
	exit 1
fi
map=Documents/maps/yr/$version/$map_name
# The benchmark's run is named for the test, the device's model and the run's start, so that the logs of runs on
# several devices sit side by side and each run's are its own: the engine writes its series only at the game's end,
# and a run that iOS ended early leaves none to mistake for an earlier run's. A device's own name, which its owner
# gave it, stays out; a simulator goes by its name, whether DEVICE gives that or its UDID. The name ends with the "-"
# that the summary's tools expect.
if [[ $platform == device ]]; then
	xcrun devicectl device info details --quiet --device "$device" --json-output "$project/device.json"
	model=$(plutil -extract result.hardwareProperties.marketingName raw "$project/device.json")
	identifier=$(plutil -extract result.hardwareProperties.udid raw "$project/device.json")
else
	model=$simulator_name
	identifier=$simulator
fi
model=${model//[^[:alnum:]]/}
prefix=${test%Tests}-$model-$(date +%Y%m%d%H%M%S)-
perf=build/perf/ios
# Whatever name or identifier DEVICE gives, the kept folder is the same, and a hash keeps the identifier out.
kept="$HOME/Library/Application Support/yr-remaster/device-test-kept/$platform-$model-$(printf '%s' "$identifier" |
	shasum | cut -c1-8)"
settings=Documents/settings.yaml
# The engine opens the skirmish lobby as it last saved it (SkirmishLogic). To the engine an empty file is no lobby
# saved, and it stands in for a missing one on a device, whose files can only be copied over.
lobby=Documents/skirmish.yr.yaml
empty=$project/empty
# A game saves itself as the app leaves the screen, over the player's autosave, and marks the save to be resumed
# until the app comes back (InterruptedGame). Without an autosave of the player's to put back, a device keeps the
# test's: the Load menu lists it and passes over it, as its map is gone (GameSaveBrowserLogic). An empty file in its
# place would be a save that can't load. A mark that a test which failed in the background leaves on a device stays,
# and the main menu offers the autosave then in place until it is continued.
autosave=Documents/Saves/yr/$version/autosave.orasav
autosave_mark=Documents/Saves/yr/$version/autosave.resume
kept_files=("$settings" "$autosave" "$autosave_mark")
[[ $lobby_test == false ]] || kept_files+=("$lobby")
# A .partial folder is one that a run left as it stopped before it had changed any of the game's files.
if [[ -d $kept.partial ]]; then
	echo "Removing $kept.partial, left by a run that stopped before it changed any of the game's files"
	rm -rf "$kept.partial"
fi
if [[ -d $kept/import ]]; then
	echo "An earlier ImportTests run on $device stopped before it had put back the game's files." >&2
	read_import_files
	print_import_restore
	exit 1
fi
if [[ -n $(find "$kept" -type f 2>/dev/null) ]]; then
	echo "An earlier run didn't put back these files of the game's on $device, whose only copies are in $kept:" >&2
	(cd "$kept" && find . -type f | sed 's|^\./|  |') >&2
	echo "End the game on $device if it is still running, then copy each back to its path in the game's container" \
		"and remove $kept." >&2
	exit 1
fi
rm -rf "$kept"

# Takes the test map out of the game's folder of maps. A device's files can't be removed (put_app_file):
# there the map's map.yaml is emptied, and the engine passes over a map that doesn't load, so it shows nowhere.
remove_test_map() {
	if [[ $platform == simulator ]]; then
		remove_app_file "$map"
	else
		: >"$project/empty-map.yaml"
		put_app_file "$map/map.yaml" "$project/empty-map.yaml"
	fi
}

# Copies the benchmark's logs back and sums them up, passing the summary's options: the device's log, which the app
# writes as the game goes, and the engine's render and tick times, which the engine writes at the game's end.
read_benchmark() {
	local series
	mkdir -p "$perf"
	for series in device render tick_time; do
		get_app_file "Documents/Logs/$prefix$series.csv" "$perf/$prefix$series.csv" || rm -f "$perf/$prefix$series.csv"
	done
	if [[ ! -f $perf/${prefix}device.csv ]]; then
		echo "The game left no device log for $prefix" >&2
		return 1
	fi
	python3 tools/perf/device_summary.py "$prefix" --logs "$perf" "$@" >"$perf/${prefix}summary.txt" || {
		cat "$perf/${prefix}summary.txt"
		return 1
	}
	cat "$perf/${prefix}summary.txt"
}

# Whether the life-cycle test's next start resumed the game, and when: once the save that it resumed has loaded, the
# game writes a line in the debug.log of that start, which every start writes anew (PendingResume).
read_restore() {
	local line
	if ! get_app_file Documents/Logs/debug.log "$project/debug.log"; then
		echo "The next start's debug.log can't be copied from $device" >&2
		return 1
	fi
	if line=$(grep -m 1 "^The interrupted game's save .* is resumed" "$project/debug.log"); then
		echo "The next start resumed the game ${line##* is resumed }"
		return
	fi
	if grep -q "^The interrupted game's save .* is being resumed" "$project/debug.log"; then
		echo "The next start began to resume the game and hadn't finished when the test ended" >&2
	else
		echo "The next start didn't resume the game" >&2
		grep "^The interrupted game's" "$project/debug.log" >&2 || echo "Its debug.log is in $project" >&2
	fi
	return 1
}

# Keeps a file of the game's aside in the .partial folder, if it has one. Nothing of the game's has changed yet, so
# a copy that fails leaves nothing to put back.
keep_aside() {
	if app_file_exists "$1"; then
		mkdir -p "$(dirname "$kept.partial/$1")"
		if ! get_app_file "$1" "$kept.partial/$1"; then
			echo "The game's $1 can't be kept aside" >&2
			rm -rf "$kept.partial"
			exit 1
		fi
	fi
}

# Puts a kept file back and lets its copy go, or takes the test's away where the game had none: on a device, which
# can't remove a file, by copying the stand-in that the second argument names, if any, over it.
put_back() {
	if [[ -f $kept/$1 ]]; then
		if put_app_file "$1" "$kept/$1"; then
			rm "$kept/$1"
		else
			echo "The game on $device keeps the test's $1; its own is in $kept/$1" >&2
			return 1
		fi
	elif [[ $platform == simulator ]]; then
		remove_app_file "$1" || {
			echo "The test's $1 can't be taken out of the game on $device" >&2
			return 1
		}
	elif [[ -n ${2:-} ]]; then
		put_app_file "$1" "$2" || {
			echo "The game on $device keeps the test's $1" >&2
			return 1
		}
	fi
}

# Reads the test map's verdicts from the game's lua.log.
read_verdicts() {
	if ! get_app_file Documents/Logs/lua.log "$project/lua.log"; then
		echo "The game left no lua.log" >&2
		return 1
	fi
	grep "^TEST $map_name " "$project/lua.log"
	if ! grep -q "^TEST $map_name started" "$project/lua.log"; then
		echo "The $map_name test map never started; see $project/test-without-building.log" >&2
		return 1
	fi
	if grep -q "^TEST $map_name .*: FAIL" "$project/lua.log" ||
		! grep -q "^TEST $map_name done" "$project/lua.log"; then
		echo "The $map_name test map failed; see $project/lua.log" >&2
		return 1
	fi
}

# Ends the run with the status given, saying that the test was played if nothing failed. A run that Ctrl-C ended
# ends by it, so that a shell running it in a loop stops too.
end_run() {
	if (($1 == 0)) && [[ $ran == true && $skipped == false ]]; then
		echo "Played $test; its screens are in $screens."
	fi
	if [[ $interrupted == true ]]; then
		trap - INT
		kill -INT $$
	fi
	exit "$1"
}

# Puts the game's files back as they were before the test, each whether or not the one before could be, then reads
# what the test map left: its verdicts, or the benchmark's logs.
finish_test() {
	local status=$? file
	# A Ctrl-C from here on only marks the run, which sees to the game's files first.
	trap 'interrupted=true' INT
	set +e
	# The game of a test that was stopped may still be running, and would save itself over the files put back.
	if [[ $testing == true ]]; then
		if [[ -n $import_state ]]; then
			echo "The run stopped during $test, whose game may still be running on $device." >&2
			print_import_restore
			unstage_runner
		else
			echo "The run stopped during $test, whose game may still be running on $device: the game's own files" \
				"stay in $kept. End the game there, then copy each back to its path in the game's container and" \
				"remove $kept." >&2
		fi
		# Its map goes all the same: a save or a mark that the test's game leaves loads nothing without it.
		if [[ -n $map_name ]] && ! remove_test_map; then
			echo "The $map_name test map is still in the game's folder of maps" >&2
		fi
		end_run 1
	fi
	if [[ -n $import_state ]]; then
		finish_import || status=1
		unstage_runner || status=1
		rm -rf "$project/import-stage" "$project/installed"
	fi
	if [[ $import_state == kept ]]; then
		# Until ImportTests replaces the game's Documents, the run changes none of the game's files, which are newer
		# than the kept ones if a game left running there saved after they were kept.
		for file in "${kept_files[@]}"; do
			rm -f "$kept/$file"
		done
		echo "Nothing of the game's on $device was changed" >&2
	else
		for file in "${kept_files[@]}"; do
			if [[ $file == "$lobby" ]]; then
				put_back "$file" "$empty" || status=1
			else
				put_back "$file" || status=1
			fi
		done
	fi
	[[ $game_to_start == false ]] || start_game_once || status=1
	[[ ! -d $kept ]] || find "$kept" -depth -type d -empty -delete
	[[ -n $map_name ]] || end_run "$status"
	if ! remove_test_map; then
		echo "The $map_name test map is still in the game's folder of maps" >&2
		status=1
	fi
	# Before the test ran, or when it skipped itself, the device holds no results of this run's.
	[[ $ran == true && $skipped == false ]] || end_run "$status"
	case $test in
	PerformanceTests)
		read_benchmark || status=1
		if [[ ! -f $perf/${prefix}render.csv ]]; then
			echo "The game didn't reach its end; what the device logged is in $perf" >&2
			status=1
		fi
		;;
	LifecycleTests)
		read_benchmark --require-return || status=1
		read_restore || status=1
		;;
	*) read_verdicts || status=1 ;;
	esac
	end_run "$status"
}

# The tests leave a device alone for minutes at a time, so a locked one would fail only after the build.
if [[ $platform == device ]]; then
	xcrun devicectl device info lockState --quiet --device "$device" --json-output "$project/lock.json"
	if [[ $(plutil -extract result.passcodeRequired raw "$project/lock.json") == true ]]; then
		echo "$device is locked: unlock it, with Auto-Lock set to Never, and run this again" >&2
		exit 1
	fi
fi

run_xcodebuild build-for-testing -project "$project/DeviceTests.xcodeproj" -scheme DeviceTests \
	-configuration Release -derivedDataPath "$project/DerivedData" -allowProvisioningUpdates \
	-allowProvisioningDeviceRegistration || exit 1
# The run installs the app under test from where the project's stand-in was built: the game takes its place.
# A clone costs no copy of its files.
products=$project/DerivedData/Build/Products
rm -rf "$products/Release-$sdk/DeviceTestsHost.app"
cp -Rc "$game" "$products/Release-$sdk/DeviceTestsHost.app"
# Nothing of the game's changes before the trap that puts it back is set. By then the copies are on the disk, before
# their folder takes the kept one's name, and so is the name.
skipped=false
ran=false
testing=false
interrupted=false
list_documents
if [[ $import_test == true ]] && ! check_sources; then
	echo "Nothing of the game's on $device was changed" >&2
	exit 1
fi
# A game that waits stands first in the menu, as Continue (D-294), above the entries that a lobby test taps at
# their places; on a device nothing can take the mark away for the test.
if [[ $lobby_test == true ]] && app_file_exists "$autosave_mark"; then
	echo "$device has a game waiting, which the menu offers as Continue above the entries that $test taps: open" \
		"the game there, tap Continue and end that game from its menu, then run the test again. Nothing was" \
		"changed" >&2
	exit 1
fi
mkdir -p "$kept.partial"
for file in "${kept_files[@]}"; do
	keep_aside "$file"
done
if [[ $import_test == true ]] && ! keep_documents "$kept.partial/import/Documents"; then
	echo "The game's Documents on $device can't be kept aside; nothing was changed" >&2
	rm -rf "$kept.partial"
	exit 1
fi
sync
mv "$kept.partial" "$kept"
sync
[[ $import_test == false ]] || import_state=kept
: >"$empty"
trap finish_test EXIT
# Ctrl-C reaches xcodebuild too, which may end without a failure of its own: the run ends all the same.
trap 'interrupted=true; exit 130' INT
if [[ -n $map_name ]]; then
	put_app_file "$map" "mods/yr/maps/test/$map_name"
	# A start that never loads the map would leave an earlier run's lua.log, and its verdicts, in place.
	put_app_file Documents/Logs/lua.log "$empty"
elif [[ $lobby_test == true ]]; then
	put_app_file "$lobby" "$empty"
elif [[ $import_test == true ]]; then
	stage_runner || exit 1
	documents_unchanged "$kept/import/Documents" || exit 1
	import_state=replacing
	replace_documents "$kept/import/Documents" || exit 1
	import_state=replaced
fi
# The screens that a failed test kept show how far it came, so they are kept too.
played=true
ran=true
testing=true
# xcodebuild hands the test runner each TEST_RUNNER_ variable without its prefix.
TEST_RUNNER_YR_BENCHMARK_PREFIX=$prefix run_xcodebuild test-without-building \
	-xctestrun "$(find "$products" -maxdepth 1 -name '*.xctestrun' | head -n 1)" -only-testing "DeviceTests/$test" \
	-resultBundlePath "$project/Results.xcresult" || played=false
testing=false
[[ -d $project/Results.xcresult ]] || exit 1

# A test that skips itself, as the lobby's do on a screen whose layout they don't know (D-287), keeps no screen.
xcrun xcresulttool get test-results summary --path "$project/Results.xcresult" >"$project/summary.json"
if [[ $(plutil -extract result raw "$project/summary.json") == Skipped ]]; then
	echo "$test skipped itself on this device; its reason is in $project/Results.xcresult."
	skipped=true
	exit 0
fi

xcrun xcresulttool export attachments --path "$project/Results.xcresult" --output-path "$project/attachments" \
	--filter "*.png" >/dev/null
# The export names each file by an identifier of its own. Its manifest, a list with the one test, gives each
# attachment's suggested name, which starts with the name that the test gave it.
manifest=$project/attachments/manifest.json
index=0
while name=$(plutil -extract "0.attachments.$index.suggestedHumanReadableName" raw "$manifest" 2>/dev/null); do
	cp "$project/attachments/$(plutil -extract "0.attachments.$index.exportedFileName" raw "$manifest")" \
		"$screens/${name%%_*}.png"
	index=$((index + 1))
done
if ((index == 0)); then
	echo "The test kept no screen; see $manifest" >&2
	exit 1
fi
if [[ $played == false ]]; then
	echo "$test failed; the screens it kept are in $screens." >&2
	exit 1
fi
