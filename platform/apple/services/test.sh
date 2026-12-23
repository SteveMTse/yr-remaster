#!/bin/sh
# Runs the tests of the iOS app's Swift layer, the Swift package in this folder, on this Mac: of what
# isn't iOS's alone, the audio session's state machine and the backups' mark.
set -eu

# Linux CI builds the C# side only.
if [ "$(uname -s)" != Darwin ]; then
	echo "The iOS app's Swift layer: skipped (not macOS)"
	exit 0
fi

# The package needs Xcode's Swift toolchain: pick it for this run, never system-wide (xcode-select).
if [ -z "${DEVELOPER_DIR:-}" ] && [ -d /Applications/Xcode.app/Contents/Developer ]; then
	export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
fi

cd "$(dirname "$0")"
exec swift test
