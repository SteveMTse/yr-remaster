#!/bin/sh
# The packaged app's Contents/MacOS/apphost-arm64: what the engine's launcher starts as the game, also when
# the game restarts itself. The launcher can't be told to ask for our Metal renderer, so this does, and then
# becomes the engine's own host, game-host (docs/design/mac-app.md).
#
# It gets the .NET host library, the game's assembly and the game's arguments. The game keeps the last value
# of a key, so the renderer goes first and the player can still name another.
set -eu

library=$1
assembly=$2
shift 2
exec "${0%/*}/game-host" "$library" "$assembly" Game.Platform=Metal "$@"
