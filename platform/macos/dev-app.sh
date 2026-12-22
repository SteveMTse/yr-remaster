#!/bin/bash
# Build build/YR Remaster (dev).app: a thin, ad-hoc signed launcher for the game
# as built in this checkout. The launcher execs dotnet in place, so the game
# process *is* the app: it gets a bundle id, a Dock icon and a window that
# macOS tools (and computer-use verification) can address. It is not the
# self-contained release package (that is M11) and is never distributed.
# The game draws with Metal; Game.Platform=Default among its arguments picks OpenGL.
#
# Usage: platform/macos/dev-app.sh [--dry-run] [--output DIR]
#   --output DIR  build the app in DIR rather than build/
# Then:  open "build/YR Remaster (dev).app" --args Debug.PerfText=true
set -euo pipefail

usage() {
	sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
}

repo=$(cd "$(dirname "$0")/../.." && pwd)
dry_run=false
output="$repo/build"
while (($#)); do
	case "$1" in
		--dry-run) dry_run=true ;;
		--output)
			if (($# < 2)); then
				usage >&2
				exit 2
			fi
			output=$2
			shift
			;;
		-h | --help) usage; exit 0 ;;
		*) usage >&2; exit 2 ;;
	esac
	shift
done
app="$output/YR Remaster (dev).app"

# shellcheck source=mod.config
. "$repo/mod.config"
# The Mod SDK lets a git-ignored user.config override mod.config; honour it the same way.
if [[ -f "$repo/user.config" ]]; then
	# shellcheck source=/dev/null
	. "$repo/user.config"
fi
case "$ENGINE_DIRECTORY" in
	/*) engine_dir=$ENGINE_DIRECTORY ;;
	*) engine_dir="$repo/${ENGINE_DIRECTORY#./}" ;;
esac
if [[ ! -f "$engine_dir/bin/OpenRA.dll" ]]; then
	echo "dev-app: $engine_dir/bin/OpenRA.dll not found; run make first." >&2
	exit 1
fi

if $dry_run; then
	echo "would build: $app"
	echo "launching: $engine_dir/bin/OpenRA.dll Game.Mod=$MOD_ID Game.Platform=Metal"
	exit 0
fi

rm -rf "$app"
mkdir -p "$app/Contents/MacOS"

cat >"$app/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleExecutable</key><string>launch</string>
	<key>CFBundleIdentifier</key><string>local.yr-remaster.dev</string>
	<key>CFBundleName</key><string>YR Remaster (dev)</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleShortVersionString</key><string>0.0.0</string>
	<key>LSApplicationCategoryType</key><string>public.app-category.strategy-games</string>
	<key>LSMinimumSystemVersion</key><string>15.0</string>
	<key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
EOF

# Paths are baked in at build time: the bundle belongs to this checkout. They are
# quoted with %q because the checkout path has a space and could hold any character.
# LaunchServices starts apps with a minimal PATH, hence the ~/.dotnet fallback.
{
	echo '#!/bin/bash'
	printf 'engine_dir=%q\nrepo=%q\nmod_id=%q\n' "$engine_dir" "$repo" "$MOD_ID"
	cat <<'EOF'
set -euo pipefail
dotnet=$(command -v dotnet || echo "$HOME/.dotnet/dotnet")
export DOTNET_ROOT="${DOTNET_ROOT:-$(dirname "$dotnet")}"
# Metal unless the arguments name a renderer (docs/design/metal-renderer.md). It can't be left
# to settings.yaml: the engine leaves out values equal to its default, so OpenGL can't be saved.
renderer=(Game.Platform=Metal)
for argument in "$@"; do
	if [[ $argument == Game.Platform=* ]]; then
		renderer=()
	fi
done
cd "$engine_dir"
# Bash 3.2 calls an empty array unbound under set -u, hence the + form.
exec "$dotnet" bin/OpenRA.dll "Game.Mod=$mod_id" Engine.EngineDir=.. \
	"Engine.LaunchPath=$repo/launch-game.sh" "Engine.ModSearchPaths=$repo/mods,./mods" \
	${renderer[@]+"${renderer[@]}"} "$@"
EOF
} >"$app/Contents/MacOS/launch"
chmod +x "$app/Contents/MacOS/launch"

codesign --force --sign - "$app"
echo "built: $app"
