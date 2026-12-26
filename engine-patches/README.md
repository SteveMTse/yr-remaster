# Engine patches

Small changes to the OpenRA engine that the mod can't make from its own code. Each one
is written to upstream standard and has a DECISIONS entry that says why the mod-side
alternatives didn't work.

| Patch | What | Decision |
|-------|------|----------|
| `0001-sdl2-window-graphics-api.patch` | Lets a platform that renders through another graphics API reuse the SDL2 window, input and cursors | D-019 |
| `0002-reproducible-cosmetics.patch` | Adds `Debug.ReproducibleCosmetics`, which seeds a game's unsynced randomness from the game's seed and keeps the game timer's status line from blinking, so that every playback of a replay draws the same frames | D-022, D-026 |
| `0003-launch-editor.patch` | Adds `Launch.Editor=<map>`, which opens a map in the map editor at startup | D-026 |
| `0004-paused-aircraft-land-in-place.patch` | Lands a paused aircraft straight below itself, not at its cell's center, which it can't reach while paused | D-036 |
| `0005-attack-activity-own-trait.patch` | Hands a follow attack's activity the attack trait that queued it, so an actor may have more than one | D-037 |
| `0006-forced-landing-cancellation.patch` | Ends a cancelled flight of a landed, paused aircraft, always finishes a forced landing, and lets an aircraft fly again once unpaused when its forced landing was cancelled before it began | D-039 |
| `0007-hunt-several-attack-traits.patch` | Lets a script's hunt use every attack trait of an actor that has more than one | D-040 |
| `0008-unquantized-body-facing.patch` | Leaves the facing of a body that isn't quantized, such as a voxel model's, as it is, so overlays drawn on it no longer divide by zero | D-042 |
| `0009-release-leap-target.patch` | Ends a leaper's claim on its target when its leap ends, so that other leapers can leap at a target the leap left alive | D-050 |
| `0010-leap-attack-zero-min-range.patch` | Lets a leaper attack a target it stands on, which a minimum range of zero no longer keeps it from | D-051 |
| `0011-paused-harvester-waits.patch` | Keeps a harvester whose movement is paused from harvesting until it is unpaused | D-053 |
| `0012-paused-leap-attack-keeps-target.patch` | Keeps a paused leap attack's target, so that the leaper leaps once its attack is unpaused | D-054 |
| `0013-paused-deploy-waits.patch` | Keeps a deploy queued before its trait was paused waiting until the trait is unpaused | D-055 |
| `0014-refinery-without-sprite-body.patch` | Lets a refinery stand on an actor that has no sprite body, such as a vehicle drawn as a voxel model that takes deliveries | D-070 |
| `0015-resource-claim-recorded.patch` | Records a harvester's claim on the cell it goes to harvest, which upstream stopped doing in 2024, so that allied harvesters, a slave miner's slaves among them, go for different cells | D-075 |
| `0016-harvester-target-enterable.patch` | Keeps a harvester's search from taking a cell it can't enter as its target, such as one under a building that stands on resources, which the harvester would otherwise try to reach for good | D-078 |
| `0050-rest-on-movement-layer.patch` | Keeps a unit on a movement layer above the ground, such as the deck of a high bridge, at that layer's height when it comes to rest or is created there, where upstream drops it to the ground beneath, and has the engine take it for a unit on the ground, so that it crushes and is crushed | D-136 |
| `0051-support-power-fine-scan.patch` | Has a bot look for a support power's target in the square of the map where it has found one, where it looked at another part of an isometric map | D-146 |
| `0052-bot-counts-mobile-refineries.patch` | Lets a bot count a refinery that isn't a building, such as a slave miner on the drive, instead of ordering one after the other | D-148 |
| `0060-world-render-scale.patch` | Lets a mod have the world, and voxel models with it, drawn with a power of two of texels for each pixel of the world, so that artwork above the classic resolution keeps its detail, and adds the setting for which artwork a player wants | D-163 |
| `0061-artwork-of-higher-resolution.patch` | Lets a sequence or terrain class say how many texels its files have for each pixel of the world, and keeps a sprite's own scale where one sprite is made from another | D-164 |
| `0070-support-power-charge.patch` | Lets a mod set what a support power still has to charge and how long it takes, as the triggers of the original's missions do | D-191 |
| `0071-hunt-waits.patch` | Has a hunter that finds no target wait before it looks again, as it does between two targets: a whole house may hunt in a mission, with nothing left that its units can hit | D-202 |
| `0080-forget-explored-cells.patch` | Has a player forget what they explored of a part of the map, as a trigger of the original's missions does, where the engine could only have them forget all of it | D-210 |
| `0081-commanded-players.patch` | Lets a map put a player's units under another player's orders, as some of the original's missions do with a second house | D-216 |
| `0110-macos-host-exit-code.patch` | Has the macOS host return the game's exit code, so that the launcher offers the logs after a fatal error | D-243 |
| `0120-built-in-assemblies.patch` | Lets a host that runs no code loaded from files, such as one on iOS, give the engine the mods' and the renderer's assemblies that it has built in | D-252 |
| `0121-map-folders-without-watcher.patch` | Lets the map cache start on a platform that can't watch a folder for changes, such as iOS, where each map folder shows the maps that it holds at startup | D-255 |
| `0122-gc-without-heap-compaction.patch` | Lets a game start on a runtime that can't compact the large object heap, such as Mono on iOS, where the collection after loading runs without the compaction | D-256 |
| `0123-airborne-model-shadows-below.patch` | Draws the shadow of a voxel model above the ground straight below it, as the original draws an aircraft's, where the engine put it off to one side | D-264 |
| `0124-model-shadow-on-sprite-sheet.patch` | Keeps a voxel model's sprite and its shadow's on one sheet, as the model renderer draws both into the sprite's: a shadow that started a new sheet was drawn over the models drawn first in the old one | D-265 |
| `0125-scroll-distance.patch` | Adds `MouseInput.ScrollDistance`, how far a trackpad's scroll went in the UI's units, which a mouse wheel's steps can't carry | D-266 |
| `0130-sdl-points-on-ios.patch` | Has the engine measure an SDL window in points on iOS as it does on macOS, so that the game is drawn at the screen's own density and input positions stay in points | D-270 |
| `0131-drag-scroll-panels.patch` | Lets a host have a scroll panel's list scrolled by dragging its items, as on a touch screen, with a press held back from the items until it is clearly not such a drag | D-275 |
| `0132-safe-area.patch` | Lets a window keep the UI inside a safe area, clear of what covers a phone's screen, while the world is drawn to its edges: the UI's root at the safe area's corner, `WINDOW_WIDTH` and `WINDOW_HEIGHT` its size, and `SAFE_INSET_*` to reach the window's edges | D-285 |
| `0133-follow-window-size.patch` | Lets the game follow a change of its window's size on iOS, as a foldable phone opens and closes: SDL's window takes its new size, drawable size and scale, and once more as it is made, the viewport the renderer's size, the classic production palette counts its rows again, and the radar places the map again once its widget moves or changes its size | D-286 |
| `0134-resolve-paths-without-listing.patch` | Lets an app that may not list the directories above a folder, such as one on iOS, find a file in the folder without regard to case: a path that is there as written is taken as it is, and any other is resolved below the deepest of its directories that is | D-289 |
| `0135-touch-layout.patch` | Lets a mod lay its UI out for a touch screen: a graphics setting, `TouchLayout`, that a layout reads as `TOUCH_LAYOUT` beside the window's substitutions, and a production palette's `Columns` settable at run time, as a bar as wide as the screen sets it | D-292 |
| `0136-placement-hooks.patch` | Lets a subclass of the building placement's order generator decide where the footprint stands and what a mouse input does, and a production palette make its placement's order generator itself | D-293 |
| `0137-isometric-mouseover-cell.patch` | Finds the cell under a point of an isometric map that lies in the middle of the cell's lower half, which the viewport's search left out | D-296 |
| `0138-undeploying-state.patch` | Has a deploy toggle that is undeploying say so, where its state said Deploying on the way out as on the way in | D-404 |
| `0139-own-shellmap.patch` | Lets a mod that plays another mod's maps show a shellmap of its own: a map's preview keeps the mod that the map requires, and the shellmap is chosen among the running mod's where it has any | D-302 |
| `0140-low-power-modifier.patch` | Lets a player trait set how much low power slows production, where each queue had one flat modifier | D-411 |
| `0141-elevated-bridge-destruction.patch` | Lets an elevated bridge's deck be destroyed and repaired, and a mod's segments join the bridge hut | D-415 |
| `0142-local-game-pace.patch` | Lets a single-player game run at a pace its player changes while playing, where only a replay could | D-417 |
| `0143-shadow-surface.patch` | Lets a world say where shadows fall, so a shadow may fall on something above the ground such as a high bridge's deck | D-422 |
| `0144-interface-languages.patch` | Lets a player pick the interface's language among a mod's translations, draws the characters its fonts lack with fallback fonts, and wraps lines of CJK text | D-423 |

`fetch-engine.sh` applies every `*.patch` here, in name order, right after it extracts
the engine. It then writes their names and checksums to `engine/PATCHES`. When a patch
is added, removed or changed, the next `make` fetches the engine again and applies the
new set, so a patch is never applied twice or half.

With `AUTOMATIC_ENGINE_MANAGEMENT="False"`, apply the patches yourself from the engine
directory (`patch -p1 -i ../engine-patches/<name>.patch`). Then write the list the same
way `fetch-engine.sh` does, one line per patch: `<name> <cksum output>`.

To change a patch, edit a pristine copy of the engine's files, then write the patch
with `diff -ruN` (`a/` and `b/` prefixes, no timestamps, `/dev/null` for new files).
