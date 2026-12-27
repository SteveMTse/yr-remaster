# Decisions

Short ADR-style records. Newest at the bottom. Format:

```
## D-NNN — Title (YYYY-MM-DD, M<N>)
Context: … Decision: … Consequences: …
```

## D-001 — Personal use only; no game data in git (2026-12-11, M0)
Context: The remaster is for Wenbo's own Mac, iPhone and iPad. The original game's
data belongs to EA. Decision: The repo holds only our code, scripts and docs. All
game data and anything derived from it (extracted, converted, upscaled) lives in the
OpenRA content folder or in git-ignored paths, enforced by a pre-commit hook.
Consequences: A fresh clone needs `make import` with Wenbo's game folder before the
`yr` mod is fully playable.

## D-002 — Base on OpenRA + OpenRA/ra2 (2026-12-11, M0)
Context: EA has not released Red Alert 2 or Yuri's Revenge source code. OpenRA is a
maintained, cross-platform engine with an RA2 mod. Decision: Build on the OpenRA/ra2
mod and add a `yr` mod; use the older community YR mods only as references.
Consequences: Engine upgrades follow OpenRA releases; we keep engine patches small.

## D-003 — Mac is the dev host; local models draft code (2026-12-11, M0)
Context: The Mac (M5 Max, 64 GB) builds both macOS and iOS and runs LM Studio.
Decision: All development on the Mac; Claude Code delegates bounded tasks to LM
Studio models per docs/LOCAL_LLM.md. Consequences: Memory is shared between models,
builds and the game; one model at a time.

## D-004 — Free Apple ID signing (2026-12-11, M0)
Context: The iOS build is only for Wenbo's devices. Decision: Development signing
with a free Apple ID; a re-sign script handles the 7-day profile expiry.
Consequences: No entitlements that need a paid account (iCloud, Game Center, push).

## D-005 — Both campaigns, YR first (2026-12-11, M0)
Decision: Rebuild the Yuri's Revenge campaigns (7 Allied + 7 Soviet) first, then the
original Red Alert 2 campaigns (12 + 12).

## D-006 — Mac first, then iOS (2026-12-11, M0)
Context: Wenbo wants the game running well on the Mac before anything else.
Decision: Milestones M0–M11 deliver the complete Mac version; the iOS spike (M12)
and port (M13) come after. Game code stays portable from the start.
Consequences: iOS risk is retired later; portability is enforced by review.

## D-007 — The local model writes most code; Claude Code guarantees quality (2026-12-11, M0)
Context: Wenbo runs a ~35B Qwen model in LM Studio and wants it to do the heavy
lifting. Decision: Claude Code designs, specifies, tests, reviews and integrates; the
local model drafts most implementation (target ≥ 70 % of new lines) under the review
loop in docs/LOCAL_LLM.md. An independent `code-reviewer` subagent and CI gate every PR.
Consequences: More review effort per line; quality bar unchanged.

## D-008 — Python tooling in a repo-local venv on Python 3.12 (2026-12-11, M0)
Context: macOS ships Python 3.9; the tools need 3.11+. Homebrew's Python refuses
`pip install --user` (PEP 668, "externally managed"), so the setup step in
GETTING_STARTED.md can't work as written. Decision: Homebrew `python@3.12` (the
version CI uses) runs a git-ignored `.venv/` holding requirements-dev.txt; run the
linters and tests as `.venv/bin/ruff`, `.venv/bin/mypy`, `.venv/bin/pytest`.
`.mcp.json` starts the MCP server with `.venv/bin/python3`, because it needs the
`mcp` package. Standard-library tools such as `delegate.py` still run with any
`python3` ≥ 3.11 (Homebrew's default is on PATH). Consequences: a fresh clone
needs `python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`.

## D-009 — .NET 6 SDK installed per user, without sudo (2026-12-11, M0)
Context: The pinned engine (`release-20231010`) targets .NET 6. The official .pkg
installer needs sudo. Decision: install SDK 6.0.428 (arm64) with Microsoft's
`dotnet-install.sh --channel 6.0` into `~/.dotnet`. With Wenbo's approval,
`~/.zprofile` exports `DOTNET_ROOT=$HOME/.dotnet` and puts it first on PATH.
.NET 6 is out of support, but M1 builds the pinned engine as-is; M2 upgrades the
engine and asks Wenbo before any .NET retarget. Consequences: login shells find
`dotnet`; shells opened before the change need `source ~/.zprofile`.

## D-010 — LM Studio loads the Qwen model at 128k context, 1 slot (2026-12-11, M0)
Context: The model was loaded with a 1,048,576-token context and 4 parallel slots.
The first real request ran the GPU out of memory
(`kIOGPUCommandBufferCallbackErrorOutOfMemory`) and left the Metal backend
unusable until reload. Decision: load it with
`lms load qwen4-35b-a3b-uncensored -c 131072 --parallel 1 --gpu max`: twice the
64k the delegation rules need, one delegation at a time as LOCAL_LLM.md requires.
Consequences: about 37 GiB resident while loaded, which leaves room for builds;
unload it for long play-tests.

## D-011 — Hand-made yr test maps are committed (2026-12-11, M0)
Context: The plan ignores `mods/yr/maps/` (maps assembled from Wenbo's files) but
M3 puts our own test maps in `mods/yr/maps/test/`. Decision: `.gitignore` and the
pre-commit hook block `mods/yr/maps/` except `mods/yr/maps/test/`. Test maps must
be built only from our own YAML and the engine's map format, never from imported
original maps. Consequences: review checks each new test map's origin.

## D-012 — global.json pins the .NET SDK to the engine's version (2026-12-11, M0)
Context: CI's `make check` failed with 211 analyzer errors (IDE0090, CA1854, …)
in the engine's own code. The ubuntu-24.04 runner has newer .NET SDKs
preinstalled, and without a pin `dotnet` picks the newest one, whose analyzers
are stricter than the ones the pinned engine was written against. Upstream ra2
works around this by uninstalling the system .NET in CI. Decision: a root
`global.json` asks for SDK 6.0.100 with `rollForward: latestFeature` (any 6.0.x).
It applies to every `dotnet` command under the repo, the fetched `engine/`
included, so CI and the Mac build with the same SDK even when newer ones are
installed. Consequences: the engine upgrade in M2 must update `global.json`, the CI
`dotnet-version` and the STATUS toolchain row together.

## D-013 — Render through Metal on Apple platforms (2026-12-11, M1)
Context: Wenbo wants the remaster to use Apple's own graphics and game APIs for the
best performance. OpenRA renders with OpenGL through SDL2; Apple deprecated OpenGL
on macOS and OpenGL ES on iOS. The engine loads its renderer as a plug-in
(`Game.Platform=<Name>` → `OpenRA.Platforms.<Name>.dll`), behind a small set of
interfaces, and has only four shaders. Decision: write our own
`OpenRA.Platforms.Metal` (C#) over a thin native Metal layer (Swift since D-014), in a new
milestone M2b right after the M2 engine upgrade. Window, input and audio stay on
SDL2 and OpenAL; frames are paced with CADisplayLink (ProMotion). The OpenGL
platform stays as a fallback. M1 measures the OpenGL baseline; M2b must match its
pictures and beat or equal its frame times. The same native layer is Plan A for iOS (M12),
replacing OpenGL ES. Other Apple APIs go where they fit: MetalFX as a run-time HD
candidate (M6), Game Mode and the Game Controller framework (M11). GameKit is out
because it needs a paid account (D-004). Consequences: one more milestone. No
engine fork: the renderer is our own assembly, and only engine patches for gaps in
the platform interfaces are allowed (each with a DECISIONS entry).

## D-014 — Swift for Apple-native code; game logic stays in OpenRA's C# (2026-12-12, M1)
Context: Wenbo asked for Swift and Metal, and chose between moving only the Apple-native
code to Swift and rewriting the game in Swift without OpenRA. Decision: every piece of
Apple-native code is Swift: the M2b Metal layer (`libyrmetal.dylib`, a Swift package
exporting a C API (`@c @implementation`, D-028) for the C# renderer to P/Invoke),
CADisplayLink pacing, Game Controller and Game Mode integration (M11), and the iOS host
app (M12). Objective-C is used only where a system API has no Swift form. The game
simulation, rules, AI and UI stay in the OpenRA engine's C#, and the offline developer
tools stay in Python (they never ship). Rejected: a full Swift rewrite of the engine
(lockstep simulation, pathfinding, networking, replays, map editor, UI): many times the
size of the current plan, for no gain the player would see. Consequences: M2b's native
layer is written in Swift; the C# side marshals only plain C types across the boundary.

## D-015 — Reach release-20250330 by merging upstream OpenRA/ra2#814 (2026-12-12, M2)
Context: M2 moves the mod to the newest stable engine, `release-20250330` (the
newer tags are playtests). Porting our copy by hand hit more than six C# API
breaks (harvester notifications, voxel preview rendering, model cache, nudging,
actor definitions) plus the new mod-defined file system and content-installer
mod. Upstream's open PR #814 (penev92, 21 commits, GPL-3.0, the project we
forked) already does that port, including the engine's update rules and string
extraction. Decision: merge the PR's head into our branch as one merge commit,
then fix on top what review found: the PR left the Chrono Miner teleport dead
(its `MovingToRefinery` hook was commented out) and nudged spawned survivors
through the world actor; both are fixed in our C#. The engine still targets
.NET 6 (`net6.0`), so no retarget was needed; Wenbo approved one if it had been.
Rejected: finishing our own port (duplicates reviewed upstream work and drifts
from upstream); waiting for the PR to merge (open since 2025-05 with no
activity). Consequences: when upstream merges #814, or a later version of it,
our history already contains its commits, so syncing stays a normal merge. The
content definitions now live in the `ra2-content` mod, and
`tools/import/install_content.py` follows the game mod's `ContentInstallerMod`
to them.


## D-016 — Layer the `yr` mod on `ra2` instead of copying it (2026-12-12, M2)
Context: the plan said to create `mods/yr` by copying `mods/ra2`. A copy would
fork every upstream rule, sequence and chrome file on day one, and each later
upstream fix would have to be ported by hand into two trees. Decision: `yr`'s
manifest mounts the `ra2` mod (`$ra2: ra2`) and lists its files by `ra2|…` paths,
then adds our own files and the YR archives on top; `yr|…` files loaded later
override `ra2|…` ones. `mods/ra2` stays upstream's, edited only for real bugs (see
D-018). Rejected: a full copy (drift, double maintenance); a fork of upstream's
repo layout (the mod SDK expects one mod per folder). Consequences: `yr` changes
upstream's behaviour only through files it loads after `ra2`'s, which keeps every
deviation visible in `mods/yr`; `SupportsMapsFrom: ra2` lets it run upstream's
maps.

## D-017 — How INI values become OpenRA rules (2026-12-12, M2)
Context: the rules importer turns `rulesmd.ini` values into OpenRA fields, and the
plan asks for the unit conversions to be derived and written down. Decision, with
the full table in `docs/design/importers.md`:
- *Distances* (`Range`, `Sight`, in cells) are read as the original reads them,
  from EA's GPL Red Alert source (`CCINI.CPP` `Get_Lepton`, `FIXED.CPP`): 16.16
  fixed point with the fraction truncated to 1/65536, times 256 leptons, rounded
  half up to whole leptons; then 4 WDist per lepton (1024 per cell, OpenRA's
  `1c0`). That is integer arithmetic, so the import is exact and repeatable.
- *Turn rate* (`ROT`): ×4, from RA2's 256 facings to OpenRA's 1024 `WAngle` steps.
- *Time* (`ROF`): one RA2 frame is one OpenRA tick, as upstream ra2 balances it.
  The real-time speed is the mod's `Timestep`, a feel decision for Wenbo later.
- *Speed*: ×15, **calibrated, not derived**. It is the factor upstream's
  play-tested rules use for 30 of 31 ground units. The original's movement
  formula couldn't be confirmed from a primary source, so M5's fidelity pass must
  check it. *Superseded by D-153*, which derives it.
- *Percentages* (`Verses`): `N%` is N; a plain decimal is a fraction (`FIXED.CPP`).
- *Armor*: the 11 `Verses` entries map to upstream's armor names in the order
  none … concrete, then `special_1` → Drone and `special_2` → Rocket. Both were
  checked against every upstream weapon that has them.

The importer writes values only into traits and warheads that the engine's
resolved hand-written rules already have (`--rules-json`), because a merged
override for a missing trait would add the trait. The mapping table is TOML
(`tools/import/ini_mapping.toml`), not the YAML the plan named, because Python's
standard library reads TOML and our tools stay dependency-free. Prerequisites,
tech levels and owners are relations between names, so they wait for M4's
faction design. Rejected: converting through floating point (rounding would
differ by platform); deriving speed from forum formulas (not primary sources);
writing every mapped field to every matching actor (adds traits). Consequences:
449 of the 2,479 imported values differ from upstream's hand-tuned rules, and the
game now uses the original's.

## D-018 — Fix upstream's repeated keys in `mods/ra2` (2026-12-12, M2)
Context: `carrier` repeats `RevealsShroud` and `camiam04` repeats `MapEditorData`
in upstream's rules. The engine unions the copies while nothing overrides the
actor, but refuses to merge an override into a node with a repeated key, and the
rules import overrides both actors. Decision: merge each pair into its first
block, which is what the engine already used, and keep a test that the rules and
weapons files repeat no sibling key. Rejected: skipping those actors in the
import (hides the bug and loses their values); a yr-side override (can't remove a
repeated key). Consequences: a three-line diff against upstream, worth offering
upstream (that needs Wenbo's permission to post). Upstream's commando sequences
repeat four keys too; we don't override sequences yet, so they stay as they are
for now.

## D-019 — Share the SDL2 window between graphics APIs through an engine patch (2026-12-12, M2b)
Context: the Metal renderer needs the engine's SDL2 window, input, cursors and
clipboard, but `Sdl2PlatformWindow` is internal and creates an OpenGL context itself.
Decision: `engine-patches/0001-sdl2-window-graphics-api.patch` moves the OpenGL parts
(profile probing, window flag, attributes, drawable size, a macOS hint, context
creation) behind a public `ISdl2GraphicsApi`, with three small changes the patch's
header lists, and adds `DefaultPlatform.CreateSdl2Window`; the Default platform
creates the same context as before. A window whose context can't be created is left
as upstream leaves it: the OpenGL platform the game falls back to quits SDL while it
probes profiles, which destroys every window SDL still has.
`fetch-engine.sh` applies `engine-patches/` after extracting the engine and records
the set in `engine/PATCHES`, so a changed set fetches the engine again. Rejected:
- copying the window, input and cursor classes (about 900 lines) into our assembly:
  duplication, and every upstream input fix would need porting;
- reflection over the internal class: breaks silently on engine updates;
- a Metal view over the GL window: SDL refuses Metal views on windows created
  without `SDL_WINDOW_METAL`, and a GL context would still run.

Consequences: about 250 changed lines, most of them moved, to rebase whenever
`ENGINE_VERSION` moves. The patch could go upstream as is (posting it needs Wenbo's
permission). With Metal the window reports no GL profiles, so the display settings
grey out the profile choice.

## D-020 — Compile the Metal shaders from source when the game starts (2026-12-12, M2b)
Context: PLAN.md M2b asks for the shaders compiled into a `.metallib` at build time.
Compiling `.metal` files ahead of time needs Apple's Metal Toolchain, a separate
download of several hundred MB that this Mac doesn't have. The OS compiles Metal
source at run time without it. Decision: ship the `.metal` sources next to
`libyrmetal.dylib` and compile them with `makeLibrary(source:options:)` when the
renderer starts, with fast math off for GL-like precision. `swift test` compiles
every shader and checks its reflection, so a broken shader fails the tests, not the
game. Measured on the M5 Max: 0.6 s the first time, then 0 ms from the system's shader
cache on later launches. Rejected: asking for the toolchain download now, which
would save that 0.6 s once per shader change. Consequences: the build needs nothing
beyond the Command Line Tools. M12 revisits this for the iOS app's launch time.

## D-021 — Pace frames through the Metal layer, not a display link (2026-12-12, M2b)
Context: D-013 planned CADisplayLink pacing. A display link drives rendering from its
callback, but on the Mac OpenRA's `Game.Loop` owns frame timing on the main thread,
so a display link would mean changing the engine's loop. Decision: on macOS the
drawable queue paces frames, as GL's buffer swap did. `CAMetalLayer.nextDrawable()`
waits while all three drawables are queued, so the game runs at the display's rate,
120 Hz on ProMotion. A hidden window presents nothing and sleeps one refresh, and a
frame cap uses `present(afterMinimumDuration:)` so capped frames are evenly spaced
(amended by D-029: the engine's loop caps the frame rate, and nothing presents after a
minimum duration).
Rejected: a `CAMetalDisplayLink` that drives `Game.Loop` (an engine change for no
gain we could measure on the Mac). Consequences: D-013's display link moves to M12,
where SDL already runs the iOS loop from one. Presentation stays in one Swift type,
so that change stays local.

## D-022 — Make a replay's cosmetic randomness reproducible through an engine patch (2026-12-12, M2b)
Context: comparing renderers needs both to draw the same frames, but the engine seeds
its unsynced generators from the clock. Terrain tile variants (`DefaultTileCache`),
resource variants (`World.LocalRandom`) and cosmetic effects (`Game.CosmeticRandom`)
change on every playback of a replay: two OpenGL playbacks of one replay differed in 73%
of their pixels. Decision: `engine-patches/0002-reproducible-cosmetics.patch` seeds
`World.LocalRandom` and the tile cache from `Game.CosmeticRandom`, and adds
`Debug.ReproducibleCosmetics`, with which a new world reseeds `Game.CosmeticRandom` from
the game's seed, which the replay records. The loading screen gets a generator of its
own: it drew one message from `Game.CosmeticRandom` per redraw, a count that depends on
how fast the game loads. With the setting on, every OpenGL and Metal playback of the
parity replay is identical to the pixel. It is off by default; off, the generators are
still seeded from the clock, if indirectly: the two take their seeds from a draw of
`Game.CosmeticRandom`, and the loading screen no longer draws from it.
Rejected:
- reseeding from a mod trait: `LocalRandom` is readonly and created before any trait,
  and the tile cache's generator is private, so only reflection reaches them;
- always reseeding from the game's seed: every client would share one cosmetic
  sequence, which would hide synced code drawing from it until the sequences drift;
- a tolerance wide enough to absorb the noise: it would hide real regressions too.

Consequences: about 30 changed lines to rebase when `ENGINE_VERSION` moves. The patch
could go upstream as is (posting it needs Wenbo's permission).

## D-023 — Distort the Electric Bolt once per tick (2026-12-12, M2b)
Context: upstream ra2's `ElectricBolt` projectile (Tesla Coil, Tesla Trooper) moved its
zigzag by a random step in `Render`, once per frame drawn, and kept every step. So the
bolt wandered further at higher frame rates, kept moving while the game was paused, and
no two playbacks of a replay drew it alike. Decision: the same step moves to `Tick`,
once per game tick, and `Render` only draws. Rejected: leaving upstream's code alone and
keeping bolts out of the captured frames, which is fragile and leaves the bolt's drawing
untested. Consequences: a bolt looks the same at any frame rate and stays still while
paused. Above 25 frames per second it is calmer than before, as it is at the original
game's speed. A small change to `OpenRA.Mods.RA2` worth offering upstream.

## D-024 — Compare renderers on a fresh replay, in a support folder of the tool's own (2026-12-12, M2b)
Context: M2b's parity check needs the same frames from two renderers. Each game draws a
new random seed, and a replay recorded by one engine version stops playing on the next,
as the M1 replay did after M2's upgrade. Decision: the `render-parity` test map stages a
fixed scene from Lua. Played as a game, its `CaptureFrames` trait quits soon after the
last capture tick. Played as a replay, the trait freezes it (`ReplayTimestep = 0`) at
each capture tick and saves the renderer's frame buffer, which works while the screen
is locked. `tools/testmaps/render_parity.py` records a fresh replay on every run, plays
it with each renderer and compares the screenshots. The games run in a support folder
under `build/` that links the installed content and starts from a copy of the player's
settings. The engine saves launch arguments such as `Game.Platform` to `settings.yaml`,
and test runs had been changing the player's own settings. `run_test_map.py` now does
the same. Rejected:
- a committed replay: breaks with every engine update;
- live games compared with a tolerance: they differ far beyond any useful tolerance;
- the engine's screenshot command: its chat line makes the next frame differ.

Consequences: a comparison takes about two minutes, three game launches.

## D-025 — Metal by default through the dev app's launcher (2026-12-12, M2b)
Context: M2b makes Metal the renderer on macOS and keeps OpenGL (`Default`) as the
fallback. The engine reads the renderer from `Game.Platform`, whose default is `Default`,
and it leaves every value equal to its default out of `settings.yaml`, so that file cannot
record a choice of OpenGL. Decision: the dev app's launcher passes `Game.Platform=Metal`
unless its own arguments name a renderer (`Game.Platform=Default` picks OpenGL); the engine
falls back to OpenGL by itself when Metal cannot start. `launch-game.sh` stays as the Mod SDK
has it. Rejected:
- an engine patch changing the setting's default: not upstreamable;
- reading `settings.yaml` in the launcher to respect a saved choice: OpenGL can't be saved.

Consequences: an OpenGL run needs the argument every time. After a Metal run the engine
saves `Platform: Metal`, so `./launch-game.sh` follows Metal from then on.

## D-026 — Open the editor from the command line, and a steady timer status in captures (2026-12-12, M2b)
Context: M2b's acceptance includes the map editor, so the parity check must compare the
editor's frames as it compares a replay's. Nothing opened a map in the editor at startup,
and the parity captures showed a second flaw: while CaptureFrames holds a replay still, the
game timer's status line blinks "Paused" on and off with the clock, so whether a screenshot
shows it depended on the moment it was taken. Decision: engine patch 0003 adds
`Launch.Editor=<map>`, which opens the map that `Launch.Map` would play, and patch 0002 keeps
the status line lit under `Debug.ReproducibleCosmetics`. CaptureFrames also captures the
editor's world, pausing it rather than a replay's timestep, and `render_parity.py --editor`
compares those screenshots. Rejected:
- our own load screen that reads the argument: `LogoStripeLoadScreen` is sealed, so it would
  be a copy of it;
- a shellmap trait that opens the editor: it would read the process's arguments itself and
  depend on the shellmap loading first;
- masking the timer out of the comparison: it would hide a renderer's own mistakes there.

Consequences: three engine patches. All of them are small enough to offer upstream.

## D-027 — Benchmark the renderers on an AI skirmish of our own (2026-12-12, M2b)
Context: M2b must report frame time (CPU and GPU) and memory for both renderers, on M1's
baseline scene and on a large late-game skirmish. M1's benchmark replay no longer plays:
replays are tied to the engine version, and M2 upgraded the engine (D-024). M1's scene was a
3-minute game against one AI on a multiplayer map, played by hand.
Decision: a test map, `perf-skirmish`, on the parity map's ground (130×146, two ore fields).
Four AIs (`Bot: test`), all enemies, each start from a construction yard in a corner with
50,000 credits; the local player only watches, with the whole map revealed. A script tours the
camera over the middle and the four bases, 30 seconds each. The map's rules end the game at
tick 18000 (12 minutes). One recorded game is played back by `renderer_bench.py` with OpenGL,
then Metal. The first 3 minutes (ticks 1-4500) stand in for M1's scene, the last 3
(13501-18000) for the late game; `bench_summary.py --ticks` summarises each window.
Rejected:
- replaying M1's game again by hand on the current engine: slow, and no two hand-played games
  load the renderers alike;
- building the map from M1's multiplayer map: that map is imported from the original game, so
  it can't be committed;
- giving the AIs MCVs: they drive them toward the middle of the map before deploying, away from
  where the camera looks;
- a scene staged by the script alone: a still scene has no AI armies, production or fights.

Consequences: M1's numbers stay in the report for reference, but only the two renderers on the
same replay are compared. The map's files must not change between recording and playback, since
a replay names its map by a hash of them.

## D-028 — Export the C API with `@c @implementation` (2026-12-12, M2b)
Context: D-014 had the native layer export its C API with `@_cdecl`. That attribute is
underscored, so not a supported part of the language, and it checks nothing against
`yrmetal.h`: a Swift function and its prototype could disagree on a parameter's type or
order, and the C# tests, which check the P/Invoke declarations against the same header,
would still pass while the calls read garbage. Decision: `CAPI.swift` implements the
header's prototypes with `@c @implementation`, so the compiler checks each function's
signature against its declaration in the header. Both sides of the boundary are then
held to one declaration: Swift by the compiler, C# by its tests. D-014 stands otherwise.
Rejected: `@_cdecl` with a test comparing the exported symbols with the header, which
finds a missing function but not a wrong parameter.

## D-029 — Leave a capped frame rate to the engine's loop (2026-12-12, M2b)
Context: the Metal design planned to present each frame with
`present(afterMinimumDuration: 1 / MaxFramerate)` when `CapFramerate` is on, so that a
60 fps cap shows evenly on a 120 Hz panel. The native side was written, but nothing on
the C# side ever set the interval. A minimum duration is rounded up to whole refreshes
on a display with a fixed rate, so a cap that doesn't divide the rate would run below
the cap: a 50 fps cap on a 60 Hz screen would show 30 fps. Only variable-refresh panels
avoid that, and the engine's `Game.Loop` already holds both renderers to the cap by
sleeping between frames. Decision: frames are presented as soon as they are drawn, and
the unused interval (`yrm_context_set_frame_interval` and what it set) is removed. A
hidden window still sleeps out one refresh per frame while VSync is on. Rejected: wiring
the interval for every display, for the reason above; telling variable-refresh displays
apart, which belongs with the display-link pacing that D-021 leaves to M12.
Consequences: a capped frame rate looks as it does with OpenGL.

## D-030 — Drain an autorelease pool in every C API call (2026-12-12, M2b)
Context: Metal hands out command buffers, encoders and drawables autoreleased. The
engine's own loop runs the game thread, and SDL drains a pool only around its event
pump, so nothing drained the objects the renderer made. Replaying the benchmark game
unpaced, the heap held 311,204 render encoders, 246,213 blit encoders and 94,850
drawables after 190 seconds, and the game's memory grew by 0.8 MB a second.
Decision: every C API function runs its whole body in an autorelease pool of its own
(`drained` in `CAPI.swift`), and a test fails for any function that doesn't. A push
and a pop cost tens of nanoseconds, so even a thousand calls a frame cost well under
0.1 ms. Rejected: one pool per frame, pushed in `yrm_bind_window` and popped in
`yrm_present`, because calls made outside a frame (loading textures and shaders) would
still leak, and a frame that never presents would leave its pool open; draining from
C# through `objc_autoreleasePoolPush`, which would split one rule over two languages.
Consequences: on the same replay the heap holds a handful of drawables and its malloc
total stays at 36–37 MB; the iOS host in M12 inherits the same behaviour.

## D-031 — Bind each render pass's state once, and test under Metal's validation (2026-12-12, M2b)
Context: the first 10-minute validation run (`tools/perf/metal_validation.py`) logged
3.9 million validation warnings in its first 70 seconds, when it was stopped with a
3.9 GB log. The renderer set the pipeline, depth state, scissor, vertex buffer, every
texture and every sampler again on each draw, although most draws in a pass share them;
the warnings were 1.70 million redundant samplers, 1.63 million redundant textures and
about 180,000 each of redundant scissors, pipelines and depth states. Each pass also
bound its constants (`YR_PASS`) to both stages, though some functions never read them.
The tool missed almost all of it: it only counted lines naming an `MTLDebug` object, and
most warnings start with a system-log line instead. Decision: `PassBindings` keeps what
the open pass has bound, holding each object so another made at a freed one's address
can't pass for it, and a draw sets only what differs. A pass starts with nothing bound.
The pass constants go to a stage at the first draw whose function declares them: the
shader ports declare only what they read, which a reflection test checks, so Metal's
validation never finds a binding left unread. `build.sh test` runs the Swift tests with
the validation layer on and its errors and warnings set to assert, so a redundant set,
an unread binding or an unchosen store action fails the tests. The validation tool
counts every system-log line but the banner, and stops a game whose output passes
100 MB. Rejected: ignoring the redundancy warnings in the tool, because every redundant
set is encoding work on the CPU, and Metal's `render_prepare` was already above OpenGL's
in the benchmark (1.54 ms against 1.12 ms a game tick, paced); comparing against the
last draw's state in C#, which would split one rule over two languages and still miss
the clear quads.
Consequences: played whole under validation, the same replay logs no message at all,
both behind a locked screen and again with the window showing, which also checks the
window's own passes (the context now logs how many frames reached the window, and the
tool fails a run in which none did). The M2b report's benchmarks were run after this
change.

## D-032 — The early game is the first three minutes of the late-game replay (2026-12-12, M2b)
Context: the plan compares the renderers "on the M1 baseline scene and a late-game
skirmish". The M1 scene's replay (`build/bench/m1-skirmish.orarep`) was never finished:
the game that recorded it stopped before writing the replay's closing metadata, and the
engine refuses a replay without it (`ReplayUtils.PromptConfirmReplayCompatibility` shows
its incompatible-replay dialog), so it can't be played. M1's OpenGL numbers were taken
on that dialog over the menu: every one of their 2,571 frames drew exactly 15 batches,
and a tick took 0.09 ms on average, where a skirmish varies and costs far more.
Decision: the early game is ticks 51–4500, the first three minutes, of the perf-skirmish
replay, whose four AIs start from bare construction yards; the late game is its last
three minutes (ticks 13501–18000). Both come from the same run of each renderer,
summarised with `bench_summary.py --ticks`. Rejected: adding metadata to the M1 replay,
because its recording also ends without the game ending, and the engine writes a
benchmark only when a game ends, so the run would never finish; recording another
early-game replay, which would only repeat the first minutes of this one.
Consequences: M1's report keeps its numbers, with a note that they show the menu; the
M2b report compares both renderers in both windows.

## D-033 — Test boarding through a player's order (2026-12-13, M3)
Context: who may board what is the core of M3's garrisons (only soldiers the original
lets occupy buildings enter a bunker). The engine checks a passenger's cargo type and
the transport's room when it resolves a player's `EnterTransport` order, but the Lua
call of the same name queues the boarding activity directly, which checks only room:
the bunker's test map saw a dog walk into a bunker no player could order it into.
Decision: `OpenRA.Mods.YR` adds the script call `OrderEnterTransport`, which hands the
passenger the order a player's click makes, so the engine's own checks decide, and test
maps board soldiers with it. Rejected: an engine patch making `EnterTransport` check the
cargo type, which would change what upstream's missions may script; a script call that
repeats the engine's checks, which could drift from them; testing the cargo types only
in the importer's tests, which can't show that the engine refuses the soldier.
Consequences: the bunker's and the battle fortress's test maps cover refusal; a test map
that only needs a unit aboard may still use `EnterTransport` or `LoadPassenger`.

## D-034 — The battle fortress fires only its passengers' weapons (2026-12-13, M3)
Context: the original's battle fortress lets its passengers fire out, which PLAN.md's M3
asks for ("passengers fire out"), and its rules name a primary weapon for the fortress
itself as well. When the original fires that weapon, empty or manned, couldn't be
confirmed without running the original game.
Decision: in M3 the fortress has no armament of its own. It fires its passengers'
armaments named `opentopped` through `AttackGarrisoned`, as the battle bunker fires its
garrison's, and each soldier's open-topped weapon is the one the original's rules pick.
Rejected: giving it the named weapon as well, which could make an empty fortress fight
where the original's can't; a trait of our own for open-topped transports, when the
engine's garrison attack already fires passengers through ports that turn with a
vehicle.
Consequences: M5's fidelity pass compares the fortress with the original game and adds
its own weapon if the original fires it; until then an empty fortress only crushes.

## D-035 — The siege chopper is one actor that lands when deployed (2026-12-13, M3)
Context: the original's siege chopper fights from the air and, deployed, lands and shells
the ground through a turret. Its rules make it a simple deployer that borrows a second
type's art and weapon while deployed, so it stays one unit throughout. The design note
had planned two OpenRA actors that `Transforms` into each other.
Decision: `schp` is one actor. Its deploy (`GrantConditionOnDeploy`, allowed only over
ground it could land on) grants `deployed`, which pauses its `Aircraft`, so the engine
lands it (D-036), and swaps its armament, attack and model for the landed ones; deployed
again, it takes off. A test map orders the deploy as a player does, through a script
call of ours (`OrderDeploy`), since the engine's scripting can only deploy an actor that
transforms.
Rejected: `Transforms` between a flying and a landed type, which replaces the actor at
every deploy, so a script's or trigger's hold on the chopper ends there, and leaves two
types to keep alike in the rules and the import for a landed form the original has only
as art and a weapon.
Consequences: its two attack traits need engine patch 0005 (D-037). The engine answers an
attack order with the voice of the actor's first attack trait, so the landed attack
lines the original gives it are left out. A chopper deployed over a cell it can't land
on, such as one a tank stands on, holds its place in the air until it is undeployed.

## D-036 — A paused aircraft lands straight below itself (engine patch 0004) (2026-12-13, M3)
Context: the siege chopper lands by pausing its `Aircraft` (D-035). A paused aircraft can
neither move nor turn, and `Aircraft` then lands it once if it can land where it is, but
it aimed that landing at the center of the aircraft's cell, which a paused helicopter
can reach only by flying there: one that wasn't exactly over a center stayed in the air
with its landing stuck. Upstream's Tiberian Sun Orcas, which pause under EMP, share it.
Decision: engine patch 0004 lands a paused aircraft on the spot below it, in the same
cell, through the `Land` activity's position target.
Rejected: a subclass of `Aircraft`, which can't reach the landing state it would have to
set (`ForceLanding` has a private setter and `airborne` is private) and would still run
the engine's own branch; a trait of ours that queues its own landing, which would race
that branch, since both act on the same tick.
Consequences: the patch is small and upstream-able as is; the chopper's test map covers it.

## D-037 — A follow attack's activity uses the trait that queued it (engine patch 0005) (2026-12-13, M3)
Context: the siege chopper attacks as an aircraft in flight and through a turret once
landed, so it has two attack traits that follow their target, one enabled at a time.
`AttackFollow`'s activity looked the actor's `AttackFollow` up by type, which throws when
an actor has two: the landed chopper crashed the game as soon as it chose a target.
Decision: engine patch 0005 hands the activity the trait that queued it.
Rejected: one attack trait for both forms, when only `AttackAircraft` flies an aircraft
at its target and only `AttackTurreted` aims a turret, and both are follow attacks; a
landed attack that isn't a follow attack, such as `AttackFrontal`, which can't turn a
turret.
Consequences: the patch is small and upstream-able as is; the chopper's test map covers it.

## D-038 — The battle labs' force shield (2026-12-13, M3)
Context: the original's battle labs hold a force shield support power: the buildings in a
small area take no damage for a while, and using it blacks out its owner's power for
longer than the shield lasts. The engine has a power that grants a condition to the
actors in an area (`GrantExternalConditionPower`, upstream's iron curtain) and a blackout
(`PowerManager.TriggerPowerOutage`, a spy's), but nothing that ties a blackout to a power.
Decision: the template `^ForceShield` is a `GrantExternalConditionPower` that grants
`forceshield` over a square of cells. Only `^Building` takes that condition, which turns
off its damage and tints it, so the shield passes over units. `PowerOutageOnSupportPower`,
a trait of ours, blacks out the owner's power whenever the power is used. Both battle labs
inherit the template; Yuri's lab follows in M4. Its duration, area and blackout are
placeholders until the rules import reads the original's; the import already writes its
charge time.
Rejected: a support power trait of ours that shields and blacks out at once, which would
repeat the engine's area targeting and condition grant; a round area from the original's
radius, which the engine's condition power can't target.
Consequences: the original's shield animation over the area and its sounds wait for M5's
fidelity pass, and its area is the nearest square.

## D-039 — A paused aircraft's cancelled orders don't strand it (engine patch 0006) (2026-12-13, M3)
Context: the siege chopper's deploy pauses its flight, which lands it, and only its
undeploy, an activity queued behind whatever the chopper is doing, ends that pause
(D-035, D-036). The engine assumes a pause ends by itself, as an EMP's does, and the
independent review of M3a found three ways to strand a deployed chopper for good: a
flight given while it was landed (a force-fire beyond its range, a script's move or
attack, or a chase under the attack-anything stance) waited for the pause to end even
once it was cancelled, so the undeploy never ran; a stop, an order or a second deploy
during the descent made the landing queue a take-off that cancelled itself every tick,
so the chopper hung in the air; and a second deploy before the landing began left the
chopper unable to fly again once undeployed.
Decision: engine patch 0006 ends a cancelled flight of a landed, paused aircraft, always
finishes a forced landing, and lets an aircraft that is no longer paused fly again when
the landing it was forced into was dropped from its queue before it began: the aircraft
keeps that landing and looks for it in its queue, so one still queued behind a slow
cancel when the pause ends isn't mistaken for a dropped one. The chopper also refuses the
orders that would move it while deployed (`RejectsOrders@deployed`), so a player's move
no longer cancels its attack.
Rejected: refusing orders alone, since a force-fire beyond range, scripts and the
attack-anything stance queue flights without a move order; a landing that orders can't
interrupt, since a cancel still drops one that is queued but hasn't started, which
leaves the third path; queueing the forced landing again whenever the paused aircraft
isn't landing, which doesn't help once a second deploy has unpaused it.
Consequences: the chopper's test map checks the first two paths. The third can't be
scripted, since a script runs after the tick's activities and never sees a landing that
hasn't started, so reasoning and the review cover it. For upstream's EMP the patch
changes what was stuck: an order during a forced descent no longer leaves the aircraft
hanging until the EMP ends, and one whose forced landing was cancelled before it began
flies again after the EMP. It changes one thing more, which the upstream pull request
must say: a flight ordered once the EMP has forced the aircraft down no longer cancels
itself and its queue at once, but waits for the EMP to end, as it already did for an
aircraft parked when the EMP hit. An aircraft that takes off again then replaces it with
the take-off, as before; one that lands when idle, as Tiberian Sun's do, may carry it
out, if its release runs before the flight in the tick the EMP ends. That is what a
player who gave the order would expect.

## D-040 — A hunt uses every attack trait (engine patch 0007) (2026-12-13, M3)
Context: a script's `Hunt()` looked the actor's attack trait up by type, which throws
for the siege chopper with its two (D-037), and the campaign's missions (M7 to M10)
send units hunting.
Decision: engine patch 0007 hunts what any of the actor's enabled attack traits can hit,
checking them in a plain loop, so the filter allocates nothing for each actor it checks.
Rejected: recording it as a limit until a mission needs it, when the fix is one line.
Consequences: the chopper's test map has a hunt case.

## D-041 — A new building's sprite offset comes from its imported foundation (2026-12-13, M3)
Context: a building's sprites are drawn with an offset that places the original's image
over its foundation. Upstream types one in each building's sequences, and its buildings
of one foundation share one, which follows from the cell's shape: the original draws a
building from the top corner of its foundation, OpenRA from the centre. The robot
control center, the industrial plant and the battle bunker are new, and their
foundations come from the rules import, so an offset typed for each would tie the
committed sequences to the original's sizes.
Decision: the sequence import computes each listed building's offset from its art
section's foundation (`footprints.sprite_offset`) and writes it with the building's
frames; the committed sequences type no offset for these buildings.
Rejected: typing an upstream building's offset into each new building's sequences, for
the reason above; a table of upstream's offsets for each foundation, which holds the
values the rule gives for the foundations upstream has and none for the rest.
Consequences: an offset follows its building's imported foundation; a listed building
whose art has no foundation the import can read fails the import rather than guess one;
the placeholder sequences have no offset, which only the lint reads. M6 revisits every
offset with the art.

## D-042 — An overlay on a body that isn't quantized keeps its facing (engine patch 0008) (2026-12-13, M3)
Context: the robot tank's test map checks that Yuri can't take it, and first has him take
a medium tank to show his weapon works. The game crashed when he did: upstream's mind
control overlay, on every actor that can be taken, asked the voxel vehicle's body to
quantize its facing, and that body, quantized to no facings as voxel models are,
divided by zero. Any vehicle a psychic takes would crash the game the same way.
Decision: engine patch 0008 makes the body return the facing unchanged when it isn't
quantized, as its orientation already does and as the turret does.
Rejected: a mod-side copy of the idle overlay that ignores the facing, which copies an
engine trait to avoid an engine bug and leaves the attack and switchable overlays
broken; patching each overlay trait, which leaves the next caller of the body's method
to fail the same way.
Consequences: the idle, attack and switchable overlays work on voxel units. A candidate
for upstream, with patches 0006 and 0007.

## D-043 — A missile is an actor that flies the engine's arc in integers (2026-12-13, M3)
Context: a V3's rocket and a dreadnought's missile leave their launcher, fly an arc to
the target and can be shot down on the way, so each needs a place in the world and health
of its own, which no projectile has.
Decision: a missile is an actor whose own small positioning trait, `BallisticMissile`,
gives it `IPositionable`, `IFacing` and `ISync`; it occupies no cells but enters the
world's maps, as an aircraft does. Its one activity rests it on the launcher, tilts it up
and flies it along `BallisticArc`, which computes the engine's quadratic arc
(`WPos.LerpQuadratic`) and its slope in 64-bit integers, without the overflow of the
engine's own 32-bit method.
Rejected: the engine's `Aircraft`, whose landing, idling, repulsion and orders a missile
must not have; the engine's `Missile` projectile, which is no actor and so can't have
health, be targeted or be shot down; the GPL reference mod's missile, which flies a
floating-point facing that breaks the lockstep simulation and was written for a 2020
engine.
Consequences: warheads and anti-air units' scans find a missile because it is in the
actor map, and the radar shows it through `AppearsOnRadar` at its position, as the
original shows its missiles; the flight is deterministic; M4 decides how the Boomer's
missile launches.

## D-044 — A launcher launches its missiles from upstream ra2's spawner on its armament's attack (2026-12-13, M3)
Context: a launcher carries missiles that it must put into the world one per shot of its
armament and then rebuild, while an attack order holds through the reloads. Upstream
ra2's `BaseSpawnerParent` creates children, replaces lost ones and hands them over with
the launcher, but launches nothing.
Decision: `MissileSpawnerParent` extends `BaseSpawnerParent`. On each `Attacking` of its
spawner armament, whose weapon carries the warheads and no projectile, it puts the first
missile aboard into the world at that missile's launch offset and queues its flight to
where the target stands. Each place aboard is rebuilt on its own timer. The armament
pauses while no missile is aboard, which keeps the order, and both launchers attack with
`AttackFrontal`, the dreadnought's with a firing arc of the whole circle. A launching
condition, granted per place from each launch until that place's missile first moves,
pauses both launchers' `Mobile`, so neither moves from under a missile that rests or
tilts on it: the V3 waits for its rocket, the dreadnought for the last of its missiles.
Rejected: upstream's `SpawnIntoWorld`, which orders the child to move and drops one whose
parent died in the same tick without disposing of it; upstream's carrier's one timer,
which would rebuild a second missile only after the first, and its zero-damage
`InstantHit`, which would leave the missile to find out its launcher's rank; the engine's
`AttackOmni`, which drops its target once every armament is paused; the engine's
`GrantConditionOnAttack`, whose fixed time would be a second figure for the rest and
tilt.
Consequences: a launch can't be lost to a launcher that dies in the same tick; a held
attack order keeps launching as places are rebuilt; each missile fires the weapon that
launched it, with the launcher's firepower at that moment.

## D-045 — Boris calls his strike team through a trait of our own (2026-12-13, M3)
Context: Boris's designator is a `LaserZap` in his player's colour that does no damage
and may target only buildings, so nothing in his armament sends the team, which has to
enter at the map's edge and fly at the target, as the engine's
`AirstrikePower.SendAirstrike` does.
Decision: `AirstrikeOnAttack`, a trait of ours, listens to the designator's `Attacking`
and, once its recharge is over, sends the team and starts the recharge again.
`SendAirstrike` needs a support power's info, so its placement arithmetic is copied into
`StrikeTeam`, a pure helper the trait calls and the tests check, with credit in
`docs/CREDITS.md`. Each plane has an `AmmoPool` and a `Rearmable` that names no building,
and flies `AirstrikeAttack`, then `FlyOffMap` to where it set out, then `RemoveSelf`.
`AirstrikeAttack`, an activity of ours, runs the engine's `FlyAttack` as a forced attack,
since the designator fires only at what its owner may attack, and ends it once the target
leaves the relationships the mark was made under, as when the caller's side captures it.
Rejected: a hidden `AirstrikePower`, which the support power manager and the sidebar
would have to be taught to hide; the engine's per-plane target offset, since the planes
attack a building rather than points beside it.
Consequences: the planes attack until their ammunition runs out, or their side takes the
target, and then leave the way they came, so none circles its target forever; the sidebar
shows no power for Boris; team size, plane type and recharge come from the original's
rules through the import.

## D-046 — Boris's strike plane flies as a jet (2026-12-13, M3)
Context: upstream ra2's `^NeutralAircraft` gives every aircraft `CanHover`, `VTOL` and
`CanSlide`, and the strike plane `bpln` inherits them through `^SpawnedPlane`. In the
engine's `FlyAttack`, an aircraft that can hover stops once its target is in range and
only turns to face it, and `AttackAircraft` doesn't fire from outside the map. A team
that comes in range of its target before it has crossed the map's edge stops outside the
map and stays there, its missiles unfired. The boris test map hit this now and then: the
team's heading is one of 32, picked at random, and some runs sent a team at a building
near the edge it came in from.
Decision: `bpln` sets `CanHover`, `VTOL` and `CanSlide` false, so it is a jet: its
attack runs fly over the target and fire from inside the map. The Boris test maps pin
the team's heading (`QuantizedFacings: 1` on `AirstrikeOnAttack`), so each case's team
comes in from the same edge every run, and a new case, `near-edge`, marks a building on
the map's last rows on that side.
Rejected: the same change in `^Plane` or `^SpawnedPlane`, which would change upstream's
planes too (a change to offer upstream instead); moving the test buildings away from the
edge, which would hide the failure rather than fix it.
Consequences: no team stays outside the map, whichever edge it comes in from; the boris
maps' cases no longer hang on a random heading.

## D-047 — A terror drone rides inside its vehicle out of the world, entering after its leap (2026-12-14, M3)
Context: a terror drone leaps onto an enemy vehicle and stays inside it, damaging it,
until the vehicle dies, is repaired by someone else or changes sides. The engine's `Leap`
can't be cancelled and ends in a short move to the target's cell, and an actor taken out
of the world keeps its activities and resumes them when it comes back.
Decision: the drone's `InfestOnAttack` cancels its attack on the leap's hit, so it
doesn't leap again, and queues `Infest`, which runs once the leap and its move are done:
it checks that the vehicle is alive, in the world and free, then takes the drone out of
the world at the end of the tick, as the engine's `RideTransport` does. The vehicle's
`Infestable` holds the drone and deals its weapon on each reload while the vehicle is in
the world, and lets the drone out, or kills it, when it ends.
Rejected: taking the drone out at the hit itself, which would leave the leap's move
queued, to pull the drone back to the old cell when it comes out; an engine patch to
clear an activity that can't be cancelled; porting Romanov's Vengeance's infection, which
enters through `Enter`, depends on that mod's shared library and handles neither a side
change nor a vehicle disposed of without dying.
Consequences: no engine patch for the ride itself, though the leap's claim on the vehicle
needed one (D-050); for a tick, or a few if the vehicle moved during the leap,
the drone stands on the cell it landed on before it is inside, where it can be hit or
crushed, and an order given then is obeyed instead.

## D-048 — A temporal beam erases by how long it holds, at ModEnc's factor (2026-12-14, M3)
Context: a chrono legionnaire's beam freezes its target and erases it if it holds it long
enough; released earlier, the target comes back unharmed. ModEnc's pages on the
original's temporal warheads say that the beam takes away its weapon's damage on every
frame it holds, whatever the warhead's percentages against armor and the target's current
health, and that the target is erased once ten times its maximum strength has been taken
away. That factor is a constant of the original's engine: its rules don't hold it, so the
importer can't read it.
Decision: `Erasable` adds the rates of the beams that hold it on every tick and erases
its actor at `ErasureFactor` times its maximum health, a factor whose default is ModEnc's
ten, with this entry as its source. The rate is `TemporalWarhead`'s `ErasePerTick` alone:
the target's armor doesn't change it, as ModEnc says, and neither do the firer's
firepower modifiers, which ModEnc doesn't mention, so the erase time is a matter of the
weapon and the target.
Rejected: scaling the rate by the firer's firepower modifiers, as the engine's damage
warheads do, which nothing we have read supports; counting by hit, which would tie the
erase time to the reload.
Consequences: a legionnaire's rank speeds its erasing only through the elite weapon's own
rate, never through firepower bonuses. If play against the original shows that veterancy
should count, the warhead can multiply its rate by the firer's firepower modifiers in one
place. A rules file can set the factor per actor.

## D-049 — An erased unit is killed out of the world (2026-12-14, M3)
Context: an erase is a kill, so that the legionnaire's owner is credited and the
legionnaire gains experience, but nothing of the unit may stay behind: no husk,
explosion, debris or corpse. Each of those is a death effect in the unit's own rules,
about 170 traits in all, most of them an actor's own rather than a template's.
Decision: `Erasable` erases in a frame-end task that takes its actor out of the world and
then kills it there, with the erase damage type, as the engine kills a transport's
passengers. The engine's death effects that spawn actors or fire warheads skip an actor
out of the world, and the infantry's death animations and sounds play only for the damage
types they name.
Rejected: turning off each death effect under the frozen condition, a change to about 170
traits that every new unit would have to repeat; disposing of the actor without a kill,
which credits no one.
Consequences: an erased unit vanishes; an effect for the erase would come from `Erasable`
itself. A building's `ShakeOnDeath`, which has no condition and names no damage types,
still shakes the screen. Even a transport that lets its passengers out when it dies kills
them here: out of the world, it isn't on the ground, where `Cargo` lets them out.

## D-050 — A leap's claim on its target ends with the leap (2026-12-14, M3)
Context: the engine's `EdibleByLeap` lets only one actor at a time leap at its actor, and
kept the first leaper's claim for as long as that leaper lived. A drone ordered elsewhere
during its leap left its vehicle out of every other drone's reach until it died. The
claim is a private field that nothing clears, and `LeapAttack` and `Leap` look the trait
up by its type, so no trait of ours can stand in for it.
Decision: engine patch 0009 adds `EdibleByLeap.ReleaseLeapBy`, which `Leap` calls as it
ends. `Infest` claims the vehicle again in the same actor's turn, before any other actor
can, and releases it at the end of the tick, once the drone is inside or has been
refused, so that no second drone leaps at a vehicle that the first is about to enter.
Inside, the vehicle's `Infestable` and its lost target type keep the others out.
Rejected: copies of `EdibleByLeap`, `LeapAttack` and `Leap` in our assembly, about 300
lines to keep in step with the engine for one field; keeping the claim while the drone is
inside, which would need every way out of a vehicle to release it.
Consequences: a dog or a drone can leap at a target that another leaper's leap left
alive. The patch is an upstream candidate.

## D-051 — A leaper on its target's cell leaps again where it stands (2026-12-14, M3)
Context: a drone that a temporal beam holds as it lands has its weapons paused, so it
lands on its vehicle without attacking. Its attack goes on once the hold ends, as a held
unit's other orders do, but the engine's `LeapAttack` counts a target the leaper stands
on as inside a minimum range of zero, which the engine's `Attack` and `Fly` don't. The
drone queued a move out of range on every tick, a move that ended at once: it never
attacked, was never idle, and never ran an order queued after the attack.
Decision: engine patch 0010 skips the minimum range when it is zero, as `Attack` does.
The drone leaps again where it stands, a leap of one tick, and goes in, or bites, as it
lands. `Infest`, which puts a drone into its vehicle at the end of the tick after it
lands, gives its attack on the vehicle back to a drone held by then; the attack waits for
the hold to end, so that the drone too leaps, where it stands or after a vehicle that has
driven off, and goes in.
Rejected: moving the drone off its target in our code once the hold ends, which leaves
the loop for any other leaper that lands without attacking; dropping the drone's attack
as the hold starts, which leaves it on its target, where a player's new order loops the
same way; dropping the entry of a drone held as it would go in, which left one that holds
its fire beside its vehicle for good.
Consequences: a drone held as it lands, or as it would go in, goes into its vehicle, or
bites its soldier, as soon as the hold ends. The patch is an upstream candidate.

## D-052 — A held unit can neither act nor escape, and its orders wait (2026-12-14, M3)
Context: the original's held unit can neither move nor fire, and only other beams can hit
it. Units have other ways to act, or to get away from the erase: a leap that lands, a
deploy, a transform, a desolator's eruption, a teleport, a sale, a capture, a
chronoshift, a crush by an enemy tank, a chrono miner's jump home; and a commando's
charge, set to go off after a delay, may outlast the hold. A unit may also change hands
while held, as a mission's script may hand it over. Each trait is paused or disabled only
by the conditions its own rules name, so the rules have to stop them one by one.
Decision: each such trait names the frozen condition in `rules/frozen.yaml`, and the
`CheckFrozenActors` lint finds any that doesn't, and finds `Crushable` and
`PortableChrono`, whose rules types the engine keeps to itself, by their types' names. A
held building can be neither sold, so that its owner gets no refund for one the erase is
ending, nor captured, which would free it, nor charged; a charge planted before the hold
waits for its end, since the hold disables the charge's trait, which stops its delay.
Left enabled, the trait would keep a charge whose delay ran out during the hold and set
it off as the hold ended. A unit that changes hands goes free at once: every beam lets go
of it and its progress goes back to zero, as an attack aimed at it before the change no
longer aims at it. A beam whose firer changes hands lets go at once too, as the firer no
longer fights for the side that fired it; a hit the firer lands from its new hands is a
new beam. A held unit's orders wait, as upstream's paused movement does, and go on once
the hold ends; a leaper's wait too, with D-054. A held chrono miner neither jumps home
nor harvests: its jump waits while it can't move, and so does its harvest, with D-053.
Rejected: cancelling a held unit's orders as the hold starts, which drops a player's
queue for a hold that may last a moment; stopping a held building's production, power,
support powers and repairs, which nothing we have read says the original does; keeping a
unit's beams when it changes hands, which would go on erasing it for whoever had fired
them, its new owner's allies included, and keeping a beam whose firer changes hands,
which would go on erasing its target for the firer's new side; letting a charge whose
delay ends during the hold fizzle, which the engine does only for a charge whose trait
grants a condition, and which would treat the charge unlike the held unit's orders, which
wait.
Consequences: a held building goes on producing and powering its base. M5's faithfulness
pass compares this, the sale and the charge with the original. The engine drops a deploy
ordered while the unit is held rather than keep the order, though a deploy queued before
the hold waits, with D-055, and Yuri's deploy, from upstream's ra2 code, keeps an order
given while he is held. A teleport ordered with Alt while the unit is held cancels its
orders and becomes a walk once the hold ends, as it does while the unit's chrono charges.
A building whose sale began before the hold is sold all the same, refund and all, since
the engine's sale can't be stopped once it has begun, and a construction yard whose
undeploy began before the hold leaves as a vehicle, which no beam holds, for the same
reason.

## D-053 — A held miner takes in no ore (2026-12-14, M3)
Context: a miner that a temporal beam held as it harvested went on filling up. The
engine's `HarvestResource` takes in a bale from the miner's cell, then waits a load delay
before the next, and checks only that its `Harvester` is enabled, so pausing the miner's
`Mobile`, as a hold does, stops it driving but not harvesting.
Decision: engine patch 0011 has `HarvestResource` wait, keeping its activity, while the
harvester's `Mobile` is paused, as `Move` and `Turn` wait. The miner goes on harvesting
once the hold ends.
Rejected: disabling `Harvester` on the frozen condition, which ends the miner's
`FindAndDeliverResources`, and nothing starts it again once the hold ends: the engine
queues it only as a harvester is created, docks or is ordered to harvest; a
`HarvestResource` of our own, which only the engine's `FindAndDeliverResources` queues,
so the copy would take the harvester's whole chain of activities with it.
Consequences: a harvester whose `Mobile` is paused, by any condition, stops harvesting
until it is unpaused. The patch is an upstream candidate.

## D-054 — A held leaper keeps its target (2026-12-14, M3)
Context: D-052 has a held unit's orders wait, but a drone or a dog ordered at a target
while held dropped the order. The engine's `LeapAttack` ends once the leaper has no valid
weapon, and counts a paused armament as invalid, while its `Attack` keeps its target and
holds its fire for as long as the attack is paused. A held leaper's armaments pause, so
that a leaper held in the air lands without biting (D-052).
Decision: engine patch 0012 has `LeapAttack` wait while its attack trait is paused, and
leap once it can again, as `Attack` does.
Rejected: leaving a held leaper's armaments unpaused, which lets one held in the air bite
as it lands; an `AttackLeap` of our own that queues a copy of `LeapAttack`, some 180
lines of the engine's to keep in step with it, which patches 0009 and 0010 already change
in place.
Consequences: a drone or dog ordered at a target while held leaps at it once the hold
ends, and so does any leaper whose attack is paused by another condition. The patch is an
upstream candidate.

## D-055 — A held unit's queued deploy waits (2026-12-14, M3)
Context: D-052 has a held unit's orders wait, and the engine refuses a deploy ordered
while the deploy is paused. A deploy queued before the hold still went ahead if its turn
in the unit's queue came during the hold, since the engine's `DeployForGrantedCondition`
and `DeployInner` never check the pause. Only a turn to the deploy's facing, which waits
while `Mobile` is paused even when the unit already faces that way, held such a deploy
back, and only for a deploy with a facing. A terrorist or a demolition truck has no
deploy facing: one with a deploy queued behind an order that ended during the hold blew
itself up while held.
Decision: engine patch 0013 has `DeployForGrantedCondition` wait while its deploy trait
is paused, keeping the order, and deploy once it can again.
Rejected: gating the terrorist's and the truck's `KillsSelf` on the frozen condition, a
fix that covers only those two and still lets the deploy itself go ahead while held;
leaving the gap on record, since a held unit that blows itself up acts while held.
Consequences: a deploy of `GrantConditionOnDeploy` queued before a hold, or before any
other pause of the deploy trait, waits for its end, while one ordered during it is still
refused. A transform, which the patch leaves alone, waits too in a vehicle, as an MCV's
deploy begins with a turn to its facing, which waits while movement is paused; a
building's has no turn, so a held construction yard's queued undeploy is dropped if its
turn comes during the hold, as the engine's `Transform` gives up on a deploy that can't
happen then, and the yard stays, as it does when the undeploy is ordered during the hold.
A held unit that undeploys to move, as a deployed desolator does, undeploys and moves
only once the hold ends. The patch is an upstream candidate.

## D-056 — A controller's capacity is its weapon's damage, and only a capacity of one switches (2026-12-14, M4)
Context: the original gives a mind controller as many units as its primary control
weapon's `Damage`, never the elite weapon's, according to ModEnc's MindControl page.
ModEnc gives two answers to what a full controller does with a new target: its
MindControl page says it takes no other until one of its own dies and that a capacity
above one keeps its links, and its OverloadCount page says a value of one makes the unit
switch targets. Upstream's `MindController` has a capacity and a choice to discard the
oldest unit or refuse the new one.
Decision: the importer sets each controller's `Capacity` from its weapon and
`DiscardOldest` only for a capacity of one: a controller of capacity one, like upstream's
Yuri, lets its unit go to take another, and one of a larger capacity, when full, takes no
other. A controller that refuses when full has its control armament require its
controlling condition to number fewer than its capacity, so it doesn't fire at what it
can't take.
Rejected: discarding at every capacity, upstream's default, which the MindControl page
contradicts; refusing at every capacity, which the OverloadCount page and upstream's Yuri
contradict.
Consequences: which reading the original follows for a capacity above one is unverified;
M5's faithfulness pass compares.

## D-057 — The Mastermind's overload is one `ChangesHealth` per level (2026-12-14, M4)
Context: the Mastermind's weapon has `InfiniteMindControl`: it holds any number of units,
and how many it holds picks an overload level from those that `OverloadCount`,
`OverloadDamage` and `OverloadFrames` give by position (ModEnc's InfiniteMindControl,
OverloadDamage and OverloadFrames pages). Upstream's `MindController` stacks its
controlling condition once per unit it holds.
Decision: the Mastermind's `MindController` has an unlimited capacity, and the importer,
which stops with an error if the three lists differ in length or a level's count isn't
above the previous level's, writes one engine `ChangesHealth` per level that does harm:
its step is the level's damage, taken off, its delay the level's interval, its health
threshold above full health so that it harms at any health, and it requires the
controlling condition to number more than the previous level's count, or more than none
for the first level, and no more than its own, the last level with no upper bound. A
level whose damage is zero gets no `ChangesHealth`. The damage goes through the
Mastermind's damage modifiers and has a death type of its own.
Rejected: an overload trait of our own, which would count the units the condition already
counts and hurt the actor as `ChangesHealth` already does; reading the levels the other
way round, with a count equal to a level's count in the next level, which ModEnc's
wording doesn't support.
Consequences: a Mastermind that a temporal beam holds takes no overload damage, as it
takes no damage of any other kind (D-052). Dying of the overload frees its units as any
death does. The level at a count equal to a level's is unverified; M5 compares.

## D-058 — A controller that changes hands frees its units (2026-12-14, M4)
Context: upstream's `MindController` frees the units it holds when it dies, is disposed
of or is disabled, but not when its own owner changes, so a controller that changes
hands, as one riding in a transport that another side takes does, would keep units of its
old side that answer to a master of its new one. Nothing we have read says what the
original does.
Decision: `MindController` implements `INotifyOwnerChanged` and frees every unit it holds
when its owner changes, as its death does. Its freeing also passes over a unit whose
master it no longer is: a unit that left it earlier in the tick stays on its list until
the frame's end, and freeing it again would send it from whoever has it now back to its
creator. These are our two changes to upstream's mind control, and upstream candidates.
Rejected: a trait of ours that walks the controller's units on its change of owner, which
would repeat `MindController`'s own freeing; keeping the units with the controller's new
side, which would let a side take a third side's units by taking the transport their
controller rides in.
Consequences: a controller that changes hands, by whatever means, lets its units go, as a
unit that changes hands goes free of a temporal beam (D-052). Whether the original does
so is unverified; M5 compares.

## D-059 — The psychic dominator's control is a plain change of owner (2026-12-14, M4)
Context: the psychic dominator blasts an area and takes for good, for its owner, every
unit left within a range of its target, by `DominatorWarhead`, `DominatorDamage`,
`DominatorCaptureRange` and `DominatorFireAtPercentage` (ModEnc's pages of those names).
ModEnc says it takes no building, no unit in the air and no immune unit, but not whether
it blasts before it takes or whether it takes allies' units. Upstream has no such power,
and its `MindControllable` links a unit only to a controller.
Decision: `PsychicDominatorPower`, a support power of ours, starts a world effect that
plays the first effect and blasts at its share of the effect's length. On the next tick,
once the units the blast killed are gone, it takes for good every ground unit left within
the range that has an enabled `MindControllable`, except units on an ally's side and
units on the owner's own that no controller holds. A unit is on the side that a change of
control under way gives it (D-063), since a controller's take or release changes the
unit's master at once but its owner only at the frame's end; judged by its owner, a unit
of the owner's that an enemy controller takes on the tick of the take would become the
enemy's for good. The effect grants each unit taken a condition for the mark of a unit
held for good, and plays the second effect. A unit taken loses its master at once, before
any change of owner at the frame's end. That frees its controller's slot at the frame's
end, and at once stops a controller that frees its units later in the tick, as one taken
in the same blast does, from sending the unit back. A controller that takes the unit
later records its new owner as its creator, since `LinkMaster` records the creator of a
unit with no master.
Rejected: a stand-in controller of the power's, which would have to be unkillable and
never removed, since a controller frees its units when it dies or goes; a new
`MindControllable` method for a link without a master, which a plain change of owner
makes unneeded; the engine's `GrantExternalConditionPower`, whose area is a rectangle of
cells and which acts at once.
Consequences: nothing sends a unit the dominator took back to its old owner. The blast
comes before the take, so a unit the blast kills isn't taken; allies' units are never
taken, and the owner's own units are taken only while one of its controllers holds them;
these choices are unverified, and M5 compares.

## D-060 — A controller needn't count its units by a condition (2026-12-14, M4)
Context: upstream's `MindController` requires a `ControllingCondition`, which it grants
once per unit it holds, though its code already passes over an empty one. What counts by
it in our new controllers' rules, the gate on the armaments of a controller that refuses
a unit once full and the Mastermind's overload, comes from the importer. A controller for
which the import writes neither, as every one is in CI, which has none of the original's
rules, would grant a condition that nothing consumes, which the engine's lint warns of.
Decision: `ControllingCondition` is optional, as the trait's code already allows. A
controller's hand-written rules name a condition only where they count by it themselves,
as upstream's Yuri's do, and the importer names the `[[controller]]` row's wherever it
writes something that counts by it and the rules name none. `CheckMindControl` reports a
controller that refuses a unit once full and names no condition, since nothing could then
stop its armaments firing at what it can't take.
Rejected: naming the condition in the hand-written rules and consuming it there through a
trait with no other purpose, only to quiet the lint; accepting the warning, which our
quality bar forbids.
Consequences: our third change to upstream's mind control, after D-058's two, and an
upstream candidate: the field's requirement contradicts the trait's own handling of an
empty condition.

## D-061 — A lint checks voxels' normals palettes; upstream's mended (2026-12-14, M4)
Context: the Mastermind drew black in the test maps' screenshots. A voxel stores each
normal as an index into one of two games' tables of normals, and records which one as
its normals kind; an actor's `NormalsPalette` names the table its voxels are lit by. The
Mastermind's rules, which began as a copy of upstream's Rhino tank's, named the wrong one
for its voxel. No check could see it.
Decision: `CheckVoxelNormals`, a lint of ours, reads each voxel's normals kind and
reports an actor whose palette is of a different kind from all of its image's voxels.
The five upstream actors it reports get the right palette in our `rules/normals.yaml`,
which keeps upstream's files as they are.
Rejected: reporting an image whose voxels mix both kinds, as a warning or an error: one
palette lights all of an actor's voxels, so no rule can mend such an image, and a report
that nothing can answer breaks our zero-warnings bar for good; the lint passes it over,
and the fix, converting one kind's normals to the other's as the voxels load, is a
follow-up (D-137). Checking only our own actors: upstream's actors draw wrongly in our game too.
Consequences: the lint needs the content, so CI, which has none, runs it on nothing. An
upstream candidate, with the five palettes.
Amended on 19 December 2026 (M4g): the engine's copy of Red Alert 2's table has 244 normals
and ends with the same one four times, as ModEnc's does; a voxel renderer on GitHub
(thomassneddon/vxl-renderer, read for this alone) has it a fifth time. A voxel that uses that
one, at index 244, shows as a black speck: the engine, which has nothing there, gives it the
ambient light alone. `CompletesNormalsPalette` puts the
table's last normal into every entry after it. Rejected: a patch that adds the missing row
to the engine's table. It is the better fix for upstream, but the mod can do without it.

## D-062 — A controller without a limit shows a pip per unit it holds (2026-12-14, M4)
Context: upstream's `WithMindControllerPipsDecoration` draws one pip for each unit a
controller can hold, as its `PipCount` gives, or else its `Capacity`, which a controller
without a limit gives as 0 or below; for such a controller it drew none, whatever it
held. The review of M4a found it.
Decision: where neither gives a count, the decoration draws a full pip for each unit the
controller holds, so that the player sees how many it holds.
Rejected: taking the decoration off such a controller, which would leave the player no
count of what it holds; a fixed `PipCount`, which would make up a limit the controller
doesn't have.
Consequences: this is our fourth change to upstream's mind control, after D-060's, and
an upstream candidate.

## D-063 — A unit tells the owner its change of control gives it (2026-12-14, M4)
Context: a controller's take of a unit, and its release of one, change the unit's master
at once but its owner only at the frame's end, as the engine queues every change of
owner, so until then the unit has the owner it had. The psychic dominator, which takes
later in the tick, judged by its owner a unit that a controller took or freed earlier in
the tick (D-059): one of the power owner's units that an enemy controller took became the
enemy's for good, an enemy's unit that the owner's controller freed went back to the
enemy, and an ally's unit that an enemy controller freed was taken for good. And
`LinkMaster`, which records the owner of a unit with no master as its creator, made a
unit that was freed and taken by another side's controller on one tick record the side
that freed it, and go back there when its new controller freed it. A controller's check
for allies read the owner too, so on the tick a unit was freed, a controller allied with
the side it went back to could take it, and one allied with its last holder could not.
The case that checks it, `freed-retaken`, found upstream's own slip there:
`OnOwnerChanged` kept the link only while a flag was set, which each change of control
set and a frame-end task cleared, so of two changes of control in one tick, the first
one's task cleared the flag before the second change of owner, which ended the link and
left the unit its new controller's side's for good, with no master. The reviews of M4a
found the dominator's cases and the controller's check.
Decision: upstream's `MindControllable` gains `PendingOwner`, the owner that a change of
control under way gives the unit at the frame's end. `LinkMaster` and `RevokeMindControl`
set it as they queue the change, and it clears when the last change under way ends, so a
unit whose control changes twice in a tick holds the second owner until then. The
dominator and a controller's check for allies judge a unit by it, or else by the unit's
owner, and `LinkMaster` records it as the creator of a unit freed earlier in the tick. A
count of the changes of control under way, each ended by the task that cleared the flag,
replaces the flag, so a change of owner keeps the link while any is under way and ends it
after the last. The cases `dominator-takes-newly-held`, `dominator-takes-newly-freed`,
`freed-retaken` and `freed-spared-by-ally` order a take or a release before the reading
on one tick, `held-given-away` changes a held unit's owner after its take, and each fails
when the change is broken.
Rejected: taking at the frame's end, by a task the effect queues, which would miss the
changes queued after it, by effects that tick after the dominator's, such as a projectile
that kills a controller, or by frame-end tasks, such as the disposal of a sold
controller; judging a held unit by its master's owner, which misses a unit freed earlier
in the tick, whose master is gone; reading `MindControllable`'s private state from
outside, which would copy its rule for a creator that has lost the game; telling
control's change of owner by the owner it gives, which a change to that owner queued
earlier in the tick by other means would match first, so that control's own change then
ended the link.
Consequences: the coming owner and the count are our fifth and sixth changes to
upstream's mind control, after D-062's, and both are upstream candidates. A change of
owner that isn't control's, such as another dominator's take on the same tick, still
shows only at the frame's end. The engine's own choice of targets still goes by a unit's
owner until the frame's end, so a tower can pick as an enemy a unit freed earlier in the
tick and keep it as its target while it stays in reach, though the check for allies keeps
it from taking the unit; that was so before this change.

## D-064 — A delegation runs to a validated answer, resuming its reply from the exact token (2026-12-13, tools)
Context: about 50 of the 57 local-model tasks rejected so far had run out of tokens: on
the 8K slots a third to a half of all runs stopped at the length limit, nearly all of
them still reasoning. `delegate.py` sent one request and took whatever came back, so a
cut reply was a lost task, and the MLX engine overran the window without an error.
Decision: `tools/llm/continuation.py` runs a task as a sequence of streamed requests
until its answer validates (it ended with an end-of-sequence, isn't empty, closes its
fences, doesn't loop, and passes the task's own checks) or a limit is reached, which ends
in a diagnostic and no answer file. A reply cut at its budget is continued from the exact
token through a raw `/v1/completions` prompt that renders the model's chat template
ourselves (Qwen4, Gemma 4), trusted only once the server counts the same prompt tokens
for it as for its own rendering. Before the reasoning outgrows the window, the same
model condenses it into notes it continues from. Every request is sized from the exact
prompt count and the loaded window; failures are recovered by kind (the server or the
model gone, a stall, a compute error, an overflow), with progress checkpointed to disk.
On llama.cpp, which hides the markers in raw output, a raw reasoning segment cut at its
limit is compacted before the reply goes on. Details: `docs/design/llm-continuation.md`.
Rejected: one larger request (an 8K window can't hold it; MLX overruns silently); a
trailing assistant message (each engine continues it differently); `/api/v1/chat`'s
`previous_response_id` (a new turn, not a resumed one); LM Studio's overflow policies
(they drop context without telling the client); reloading the other Macs' models with
larger windows (not ours to change).
Consequences: the 8K slots finish tasks that need several times their window; a task
takes as many requests as it needs, up to `--max-rounds`; a model is never loaded by a
request, and only this Mac's own model is ever reloaded, with `--allow-reload`; task
specs and context files must describe a model's control tokens rather than quote them,
and a prompt that quotes a turn's start or end is refused before its first request,
since the server cuts the task at it and the model stops each time it writes it.

## D-065 — A transport goes into the grinder without its passengers (2026-12-15, M4)
Context: ModEnc says nothing of what becomes of a transport's passengers when it goes
into a grinder. Grinding them with it would take units the player never sent.
Decision: the `Grind` activity puts every passenger out beside the grinder, with the
engine's unload activity, before the transport goes in; while any passenger is inside,
the transport waits there.
Rejected: grinding the passengers with it, paid for or not, which takes units the player
didn't send; refusing the order to a loaded transport, which makes the player unload it
by hand first.
Consequences: a transport with no room to put its passengers out waits beside the grinder
until it has.

## D-066 — A unit's own grinding value is paid whole (2026-12-15, M4)
Context: ModEnc's page on a unit's own grinding value (`Soylent`) says the grinder pays
it as it stands, whatever multipliers change the unit's price, and pays a unit without
one its cost under them; its page on `RefundPercent`, the share a human player is paid,
can be read as applying to every payment.
Decision: `GrinderPayment` pays a unit's own value whole, to every player, and
`RefundPercent` applies only to the cost of a unit without one, as the page on the value
says, the more specific of the two.
Rejected: applying `RefundPercent` to both, which the page on the value contradicts.
Consequences: a unit's own value doesn't follow the discounts that lower its price, so
where the rules give a unit a value above its price under a discount, grinding it pays
more than it cost. ModEnc records that as the original's, and we keep it.

## D-067 — A computer player is paid a ground unit's whole cost (2026-12-15, M4)
Context: ModEnc says a human player is paid `RefundPercent` of the cost of a ground unit
without a value of its own, and names no such share for a computer player, which is paid
the whole cost under the multipliers.
Decision: `GrinderPayment` pays a bot the whole cost under the multipliers and a human
player `RefundPercent` of it; a unit's own value is paid whole either way (D-066).
Rejected: `RefundPercent` for every player, which ModEnc ties to human players.
Consequences: M4b leaves the AI's use of the grinder out, so for now only a script's
orders send a bot's units into one.

## D-068 — The grinding plays as an overlay that grants a condition (2026-12-15, M4)
Context: ModEnc says a grinder's special animation, drawn over the building, replaces its
active animation while it plays. The engine's `WithAcceptDeliveredCashAnimation` plays a
sequence of the building's body instead, which would hide the building.
Decision: `WithAcceptDeliveredCashOverlay`, a render trait of ours, plays an overlay once
for each delivery, unless it is still playing, as the engine's trait does, and grants a
condition while it plays, as the engine's `WithMakeAnimation` does for a build-up; the
overlay of the active animation requires the condition's absence.
Rejected: a timed condition, whose length would have to be kept equal to the sequence's
by hand; the engine's body animation, which hides the building.
Consequences: the condition begins and ends with the overlay, whose animation advances a
fixed step each world tick, and only render traits use it. The trait is an upstream
candidate.

## D-069 — An engineer's click on a whole grinder sends it in (2026-12-15, M4)
Context: ModEnc says an engineer repairs a damaged grinder and goes into a whole one. The
engine's repair order outranks our grind order, and its targeter takes any building of
the owner's that can be repaired, whole or not, showing a blocked cursor over a whole one
and dropping the order once given: an engineer could never be sent into a grinder.
Decision: the grinder can be repaired only while it is damaged: its `InstantlyRepairable`
requires the `damaged` condition, which upstream's `GrantConditionOnDamageState` grants
from the first damage on, as upstream's vehicles have it for their repair orders.
Rejected: a grind order that outranks the repair order and stands aside for a damaged
target the unit could repair, which ties `Grindable` to the engine's repair traits and
repeats a check the engine keeps private.
Consequences: an engineer's click on a whole grinder gives the grind cursor, not a
blocked repair cursor, and the grinder-orders map checks both clicks.

## D-070 — A refinery may stand on an actor without a sprite body (2026-12-15, M4)
Context: the slave miner takes its slaves' ore in both of its forms, the vehicle and the
deployed building, and pays for it as the engine's `Refinery` does. `RefineryInfo`
requires `WithSpriteBodyInfo`, though `Refinery` never uses the sprite body, and the
vehicle is drawn as a voxel model, so it can't have one.
Decision: engine patch 0014 drops that requirement and keeps the one on the dock host, so
both forms take ore with the stock `Refinery`.
Rejected: a copy of `Refinery` in the mod without the requirement, which would repeat the
engine's handling of resources and drift from it; a sprite body on the vehicle that is
never drawn, which would need a sequence of its own for a body it doesn't show.
Consequences: any actor with a dock host can take resources, a vehicle drawn as a voxel
model included. Nothing in the engine relies on the requirement, which upstream's bleed
still has; the patch is an upstream candidate.

## D-071 — How a slave miner seeks ore (2026-12-15, M4)
Context: [General] names the slave miner's scans, its correction and its kick delay, and
ModEnc says that it moves toward better ore, but neither says when it looks, what it
measures from or what the correction compares.
Decision: an undeployed miner that has stood idle for the kick delay drives to the
nearest ore it can reach within the long scan, by the engine's path search, where its
deployed form can stand and would stay, or, where no such site lies within that scan,
where its slaves would still find ore, and deploys once it stands on that cell, unless an
order queued behind the seek has taken over, before the deploy or as the miner turns to
deploy. A deployed one that stands idle takes stock once every kick delay: it undeploys
to look further off when its slaves found no ore over the whole delay, and to move up
when its nearest ore outside its own footprint lies within the short scan but farther
than the correction, unless its own seek brought it down where it would move up at once,
from where it never moves up; one that a player, a script or a map brought down moves up.
It would stay where its slaves would find ore outside its footprint, within their scan,
that it wouldn't move up to. One that undeploys to seek seeks again at once, and never
deploys on a cell of a deployed form it has left since its slaves last found ore; those
cells go on with it through every transform. Distances are whole cells rounded up.
Rejected: the correction as how much nearer the new ore must be than the miner's own,
which has no distance to compare once the miner stands on its ore; searching every tick,
which costs a cell search per miner per tick for an answer that changes slowly; counting
ore under the miner's own footprint, which no slave can reach and which would hold the
miner in place for good; deploying by any ore, which can send a miner back and forth for
good between two patches each no bigger than its footprint; deploying only where it would
stay, which leaves a miner idle among sparse ore that its slaves could gather;
remembering only the footprint left last, which lets a miner go back and forth for good
between two sites whose ore walls shut off; remembering every footprint a miner has ever
left, which bars for good the sites it moved up from; letting a miner move up from where
it came down to gather, which sends it back and forth between two sites where it would
only gather while their ore lasts, or between deploying and undeploying where it stands
when nowhere ahead lets it deploy; keeping any deployed form where it came down when it
would move up at once, which takes the move-up from a miner that a player deploys short
of its ore.
Consequences: the rules live in `SlaveMinerSeeking` and `SlaveMinerStockTaking`, apart
from the world, and their tests pin them down; a closer reading of the original, if one
turns up, changes those classes alone. A site is judged by the terrain alone, unlike the
slaves' own search, so ore that walls shut off or others' slaves have claimed may still
leave the slaves lacking: the sites left since they last found ore keep the miner from
deploying on any of them again. A riding miner whose seek finds no site lets its slaves
out once, if ore lies within their scan, so ore that comes free by a site left, as when
its walls go, draws it again only once its slaves find ore or a player's order sets it
going. A cell of ore farther than the slave scan from all other ore draws no miner, since
the deployed form would stand on it and leave its slaves no ore; the undeployed miner's
slaves gather it only from within their scan of it. A deployed form that its seek brought
down to gather stays settled while it stands: neither a site where it would stay that
comes free later, as when the units on that site move off, nor ore that grows back within
its short scan moves it up; it moves on once its slaves find no ore.

## D-072 — The slave miner's AI count and sounds wait for M5 (2026-12-15, M4)
Context: [General] `AISlaveMinerNumber` gives the miners an AI keeps, a value per
difficulty, and our bots have no difficulties yet. `SlavesFreeSound` and
`VoiceSelectEnslaved` name entries of the original's sound list, which no importer reads
yet.
Decision: M5 brings both: a bot module of ours that keeps the count for each difficulty,
counting deployed miners too, which ModEnc says the original doesn't, and the sound
import. Until then the test bot builds the deployed miner as its refinery, and freeing
plays no sound.
Rejected: one entry of the count for the one bot we have, which would pick a difficulty
for it; a hand-set count, which would be a number of ours in place of the original's;
naming the files the two entries play, as the grinder's rules do for its one sound,
which alone would play neither: freeing has no sound of its own yet, and nothing changes
a slave's voice while it works.
Consequences: M4's skirmish runs with the test bot's economy as it builds refineries; the
bot module drafted for M4 waits in the work notes.

## D-073 — Where a slave miner's slaves go (2026-12-15, M4)
Context: ModEnc says a destroyed slave miner frees its slaves to the player who destroyed
it. It says nothing of a miner that is sold, of a death no player caused, or of a slave
that changes hands alone.
Decision: a miner sold, in either form, or put into a grinder, frees its slaves to its
owner as ordinary infantry. One that dies with no player to blame, as when nothing or a
non-combatant killed it, frees them to the neutral player. A slave that changes hands
alone, as by control, leaves its miner for good; the miner replaces it after the
regeneration delay, and when the control ends the slave goes back to its owner as
ordinary infantry without rejoining.
Rejected: losing the slaves with a sold miner, which would make selling cost units;
rejoining a miner after control, which by then may have replaced the slave and have no
place for it.
Consequences: selling never loses units, and a miner never holds more slaves than its
places.

## D-074 — Where a slave miner lets its slaves out (2026-12-15, M4)
Context: upstream's spawner lets a child out by moving where it is drawn, which suits an
aircraft but leaves a soldier on the cell it last stood on. The engine moves only idle
units out of a deploying actor's way, and a slave always runs its work, so slaves
standing where the deployed form would go stop the miner deploying. ModEnc says nothing
of where slaves come out.
Decision: a slave comes out on the free cell nearest the miner that it could walk back
from, and walks there from its centre, as a passenger leaves a transport. With no such
cell it stays inside, counted as having found no ore, so that a deployed miner hemmed in
leaves to seek ore; a deployed miner tries again a second later, an undeployed one when
it next becomes idle, stops moving or makes a slave. The undeployed miner puts none out
on the cells its deployed form would stand on, and takes in the slaves it has out once
every one of them has found no ore, rather than leave them standing by.
Rejected: an engine patch that moves busy units out of a deploy's way, which would change
every deploy in the game for one actor's sake; calling the slaves in on a deploy order,
which the engine refuses before any slave could walk back in; trying again every tick,
which checks a path to every cell near the miner each time.
Consequences: a slave that walks back with a load across those cells, or unloads on them,
still refuses a player's deploy order given then, and the player gives it again, as with
any blocked deploy. The miner's own seeking calls its slaves in while it drives, so it
deploys where it stops.

## D-075 — A harvester's claim on a cell is recorded again (2026-12-15, M4)
Context: a harvester claims the cell it goes to harvest, so that harvesters of a side and
its allies don't go for the same cell. Since upstream's 058b725ca9, of July 2024,
`ResourceClaimLayer.TryClaimCell` hasn't added the claimer to the cell's list, so no
claim holds and harvesters that search on the same tick all go for the nearest cell. A
slave miner lets its slaves out together, so every slave set off for the nearest ore, and
the case of slaves that find none standing by a miner ordered to deploy
(`deploy-lacking`) could not happen.
Decision: engine patch 0015 adds the claimer to the list again.
Rejected: a claim layer of the mod's own, which the engine's `FindAndDeliverResources`
and `HarvestResource`, with which the slaves gather, can't use without copies of both.
Consequences: every harvester claims its cell again, as before that commit: the slaves,
the RA2 mod's harvesters, the cells a player's harvest order picks and those the
harvester bot module sends idle harvesters to. Upstream's bleed still lacks the line; the
patch is an upstream candidate.

## D-076 — An enslaved slave takes no orders (2026-12-15, M4)
Context: a slave works for its miner through `SlaveHarvest`, which its `SlaveChild`
queues again whenever it goes idle. An order replaces that activity, and an order that
never ends, such as a guard, or a harvest order, which ends only once no ore is left,
takes the slave out of its work for good. A player may select a slave and order it, and
the engine's harvester bot module orders the idle harvesters it finds, slaves among them,
in the tick between one activity's end and the next. ModEnc names a voice for an enslaved
slave's selection, so it is selectable, but says nothing of orders.
Decision: while a slave has a miner, its `enslaved` condition enables the engine's
`RejectsOrders` with no list, which turns every order away. The world's check of each
order, from a player or a bot, asks it, so the slave acts on none, and the move and
grinder cursors ask it too and offer none; the engine's guard cursor doesn't ask, and its
order is turned away. The slave stays selectable, and takes orders again once it is
freed.
Rejected: queuing the work again in the same tick as an activity ends
(`INotifyBecomingIdle`), which shuts out the bot's order but not a player's, and would
queue it too for a slave that ends its walk back by going in; and letting a player's
order through and taking the slave back once it ends, which loses it to an order that
never ends.
Consequences: whether the original lets a player order a slave is to be checked against
the game in M5; if it does, the orders it allows join `RejectsOrders`' exceptions. Test
maps check each linked slave's refusal and each freed slave's acceptance through Lua's
`AcceptsOrder`.

## D-077 — No transport takes the slave miner for now (2026-12-15, M4)
Context: the undeployed miner inherits the vehicles' `Passenger`, so the transports that
carry vehicles would take it in, and its slaves out at work would be left gathering for a
miner gone from the world. What the original does is not known: which transports take the
miner and what becomes of its slaves then.
Decision: the miner's `Passenger` has a cargo type of its own, `SlaveMiner`, which no
transport takes.
Rejected: removing the trait, which wouldn't hold, since the rules import, merged after
our rules, writes a `Passenger` for any actor whose rules give a size; and guessing what
becomes of the slaves.
Consequences: M5 checks against the game which transports take the miner and what its
slaves do then, and adds the cargo type to those transports with that behaviour. A test
map checks that no transport that takes vehicles takes the miner.

## D-078 — A harvester's search skips cells it can't enter (2026-12-15, M4)
Context: in the engine's `FindAndDeliverResources`, a harvester searches for resources
from the cell it last harvested, or, once nothing is left near that cell, from the cell
of the dock it last unloaded at. The path search takes such a start cell as its target
without entering it, even where nothing can stand on it. A deployed slave miner is a
building that stands on ore, and a slave's dock is its miner, whose position lies in a
cell under the building. So once a slave's nearby ore ran out, it took the ore under its
deployed miner as its target, walked toward it, couldn't reach it, searched again from
that same cell and went for it again, for good. It never reported that it found no ore,
and the deployed miner never left an exhausted field. Any harvester whose last harvested
cell a deployed miner came to stand over was caught the same way, a war miner of either
side among them. The milestone's fifth independent review found the dock's part of it by
reading the engine. The test case `ore-underneath` reproduces it: a miner deployed in the
middle of a small field stayed once its slaves had gathered all the ore they could reach.
Decision: engine patch 0016 adds one condition to the search's test of a cell: the
harvester must be able to enter it, as `BlockedByActor.Immovable` judges. A building or a
unit that can't be nudged aside, such as an enemy's, blocks the cell; an allied unit that
can be nudged doesn't.
Rejected: the slave miner's dock claiming the cell under it: as an actor holds one claim,
it covers the dock's cell only and not the other cells under the building, where a
harvester's last harvested cell may lie, and claims don't hold enemy harvesters back;
`BlockedByActor.Stationary` for the new check: it would also keep harvesters off
resources under an idle allied unit, which the engine's harvesters nudge aside; skipping
blocked start cells in the path search itself: that changes every search with several
start cells; copies of `FindAndDeliverResources` and `HarvestResource` for the slaves:
two engine classes to keep in step with upstream, and other harvesters would still be
caught.
Consequences: a harvester's search takes no cell under a building, or under a unit the
harvester can't nudge, as its target, and searches on past it, so a deployed miner's
slaves report finding no ore once the ore they can reach is gone, and the miner leaves. A
harvester ordered to harvest a given cell still goes for that cell, as before: the patch
changes only the search. The new check runs only on cells whose resources the harvester
could claim, and the first of those that it can enter ends the search: a search checks
the cell it finds, if any, and each of those cells it meets that it can't enter. A cell
under an allied unit that can be nudged aside is still a target; D-079 keeps slaves off
the cell under a riding miner. `ore-underneath` fails without the patch. The patch is an
upstream candidate.

## D-079 — A riding slave miner claims the ore under it (2026-12-15, M4)
Context: a riding slave miner stands on the ore its slaves come back to. A slave that has
unloaded at it and finds no ore near the cell it last harvested searches again from its
dock's cell, which is the miner's own cell. After D-078 that cell is still a target,
since an allied unit that can be nudged aside doesn't block it: a slave that went for the
ore there walked up to the miner and nudged it aside, which set the miner moving, and a
moving miner calls all its slaves in. The test case `standing-on-ore` showed it: the
miner was pushed off the ore it was sent onto, and a slave took the ore under it.
Decision: `ClaimsResourcesUnder`, on the riding miner, claims the cell it stands on in
the `ResourceClaimLayer` when the cell holds resources, as the miner comes to the cell or
as resources turn up there, and keeps the claim until the miner leaves the cell or the
world; where an ally has claimed the cell first, as a harvester on its way to the cell
does, the claim is tried again each tick. A claim keeps the harvesters of the claimer's
owner and of their allies off the cell, the slaves among them.
Rejected: the same claim on the deployed form, since D-078 already keeps every
harvester's search off the cells under a building; a claim only while the miner stands
still, since a moving miner's slaves are on their way in anyway, and following the miner
also covers a nudge or a teleport, at the cost of a claim each time it comes to a cell of
ore; claiming every cell the miner stands on, since the claim layer keeps an entry for
every cell ever claimed, which would grow with each cell the miner drove onto; letting
the claim go once the ore under a standing miner runs out, since no harvester goes for a
cell that holds none, and the miner, which looks at the resources of its cell on every
tick it holds no claim there, would look on every tick it holds one too; letting the
slaves nudge the miner, as the engine's harvesters nudge idle allies aside, since each
nudge calls every slave in and the miner wanders across its own field.
Consequences: no slave of the miner's side or of its allies goes for the ore under a
riding miner, and an enemy harvester can't nudge it, so D-078 keeps that one's search off
the cell. The claim layer keeps one claim per actor, and the miner makes no other claim.
The claim holds only because patch 0015 records claims again (D-075). `standing-on-ore`
fails without the claim, `left-ore` with a claim that stays on a cell the miner leaves
for one that holds no resources, and `ore-turns-up` with a miner that looks for resources
under it only as it comes to a cell. The scripting API has no call that lays ore, so that
case lays it under the standing miner with the engine's `CreateResource` warhead, fired
by the death of a test actor that takes up no cell, rather than with an ore drill's
`SeedsResource`, which lays ore on a random cell near the drill. No slave can gather the
ore under a riding miner, so the miner counts none there when it decides whether to let
its slaves out, or they would come out for that ore and go back in, as `alone-on-ore`
checks.

## D-080 — The Yuri side's prerequisites are hand-written and checked (2026-12-16, M4)
Context: D-017 left prerequisites, tech levels and owners to M4's faction design, since
they are relations between names. M4c brings the Yuri side's thirteen types, and makes
buildable the types that M4a and M4b built only for test maps; each needs the buildings
it asks for and the sides that may build it.
Decision: each Yuri type's `Buildable` prerequisites are written by hand in our rules,
after upstream's pattern: the side's building prerequisite with a tilde, the generic
names where his rules ask for a kind of building, and an actor's name where his rules
ask for one building. Side-only infantry ask for `~barracks, ~player.yuri`, as M3's do.
A private check against Wenbo's rules confirms each relation before commit, as it did
for M3's types; the committed text names none of them.
Rejected for now: an importer row that turns each type's `Prerequisite` and `Owner` keys
into `Buildable` prerequisites for every side, mapping his building IDs to our actor
names and his generic prerequisite groups to the generic names. It is the faithful end
state, but it would rewrite every Allied and Soviet type's prerequisites too, upstream's
hand-tuned ones among them, which belongs with M5's rules diff that compares every side
at once.
Consequences: M5's rules diff checks the prerequisites with the rest of the rules, so a
hand-written one that drifts from his rules shows up there. The hover transport's
locomotor and queue, which also follow his rules, are checked the same way.

## D-081 — The Yuri country joins Random only once the side is whole (2026-12-16, M4)
Context: the Yuri side grows over M4's parts. In M4c it has no power plant, radar or
basic infantry, so a player whom a skirmish dealt the side at random couldn't play it.
Decision: the `yuri` country is selectable in the lobby from M4c on, so that the side
can be tried as it grows, but it joins `Random`'s members only in the last part of M4,
once the side can play a whole game. The side gets no entry of its own that picks at
random: it has one country.
Rejected: keeping the country out of the lobby until the side is whole, since the side
couldn't be tried in a game before then; test maps would still reach it, since a map's
player with a locked faction may take an unselectable one. Also rejected: a
`random-yuri` entry beside upstream's two, since with one country it has nothing to pick
from.
Consequences: neither a random player nor a bot left at random gets the side in M4c; a
player to whom the lobby gives the country plays the side as far as it goes. M4's last
part adds `yuri` to `Random`'s members, which the 30-minute skirmish of PLAN.md's
acceptance then exercises.

## D-082 — The Yuri flag keeps the original's layout (2026-12-16, M4)
Context: upstream's lobby flags are its own art, each with the country's flag on the
left and its side's emblem over the right. The original's flag icons, which `ui_art.py`
reads from Wenbo's files, have the emblem on the left and the flag on the right, and are
two pixels larger each way.
Decision: the Yuri flag is the original's icon, its key colour made transparent and a
pixel trimmed from each edge to upstream's size, its layout kept.
Rejected: redrawing it in upstream's layout, which would be art of our own rather than
the original's and would need a cut position read from his file; and taking every
country's flag from his files, which would make the lobby's flags agree but replace
upstream's art for the nine countries it covers, a change beyond the Yuri side.
Consequences: in the lobby's list the Yuri flag reads the other way round from its
neighbours. Taking every country's flag from his files instead is a change to
`ui_art.toml` and the chrome's `flags` regions.

## D-083 — The Yuri side's types inherit their Soviet counterparts (2026-12-16, M4)
Context: M4c's new Yuri types need no new mechanic: the yard, barracks, factory, naval
yard, tech centre and wall, the MCV, engineer, light tank and hover transport each do
what a Soviet or Allied type of upstream's already does. What is the side's own is its
prerequisites and grants, what its yard and MCV turn into, its art, and its name and
numbers, which the importers give.
Decision: each inherits its counterpart, as M3's `sengineer` inherits `engineer`, and
overrides only what is the side's own: `yacnst` inherits `nacnst`, `pcv` inherits
`smcv`, and so on. It drops what belongs to the counterpart's side: Soviet survivors,
the Soviet countries' grants.
Rejected: writing each out on the shared templates, as M4b's buildings are, since each
would copy dozens of its counterpart's lines and stop following upstream's changes to
them; and new shared templates for each kind of building, which upstream's own blocks
wouldn't use, so the copies would stay.
Consequences: a change upstream makes to a Soviet type reaches its Yuri counterpart
unless the Yuri type overrides it, and a Soviet-only trait added to a counterpart later
has to be dropped from the Yuri type too. Whatever is sized for the counterpart's
foundation stays a placeholder where the importer gives the Yuri building another: the
barracks keeps only the exits that no foundation covers. The importer writes only the
keys that a type's own section holds, and the counterpart's imported values merge into
the counterpart before the inheritance resolves, so a key that the Yuri type's section
leaves out keeps the counterpart's value where the original would take its default. A
removal row's flag, the build-area row's among them, reaches further: a removal written
for the counterpart reaches the Yuri type through the inheritance whether the type's
section leaves the flag out or gives it the value that keeps the trait, and where both
sections give it the value that removes the trait, each gets the removal, so the engine,
finding nothing left to remove from the Yuri type, refuses the rules as it loads them.
M5's rules diff finds the first two (D-135): a value kept where the section leaves the key
out, and an ability that the section leaves the type but ours has lost. The importer can't
follow the inheritance, which the merged rules it reads no longer show, so the remedy for
all three is by hand: the Yuri type names the value or the trait in its own rules, after
what it inherits, and a removal written for it then finds something to remove. So far no
type has needed that for a trait.

## D-084 — The bio reactor's occupants each switch on a power trait of their own (2026-12-16, M4)
Context: the bio reactor gives more power for each soldier aboard. The engine's `Power`
gives a fixed amount while its condition holds, and the `PowerManager` adds up only
`Power` traits; `Cargo` grants its `LoadedCondition` once for each passenger aboard.
Decision: the importer gives the reactor one `Power@occupantK` for each of its places, K
from one to its capacity, each with one occupant's power, enabled while at least K
soldiers are aboard and the plant's own power is on. How many places and how much power
each come from Wenbo's files, so the traits are written only into the imported rules
(`[[occupant_power]]` rows; design note `design/yuri-infantry.md`).
Rejected: an engine patch that makes a `Power`'s amount follow the passengers, for what
conditions already do; a power modifier, which scales the plant's own power by a
percentage, so each occupant's power would have to become a rounded share of it; a trait
of our own, which the `PowerManager` wouldn't count; and the traits written by hand,
whose number would state the reactor's capacity.
Consequences: the occupants' power stops with the plant's under a spy's sabotage and
falls with the plant's as it is damaged, since `ScalePowerWithHealth` scales every
`Power` of its actor; whether the original's does is open question 2 of the design note.
A reactor created with passengers aboard would count them as one, since `Cargo` grants
one token for all of them at creation; ours has no `InitialUnits` and never transforms.
Our rules write the first place's trait themselves, without an amount, which states
nothing of the capacity: where the import hasn't run, as in CI, it is the cargo's
condition's only reader, and the engine's lint refuses a condition that nothing reads.

## D-085 — The bio reactor's occupants die with it (2026-12-16, M4)
Context: the wiki says nothing of what happens to the soldiers aboard a bio reactor that
is sold, destroyed or captured.
Decision: upstream's defaults stand: a sale puts them out alive, a death kills them with
the reactor, by its killer, and a captor gets them with it, their power with them.
Rejected: putting them out alive on death (`EjectOnDeath`), which would need a source to
prefer it over upstream's default.
Consequences: M5's faithfulness pass compares the reactor with the original's and
changes the flag if the original saves them (open question 1 of the design note).

## D-086 — The Yuri side's crews follow upstream's pattern (2026-12-16, M4)
Context: upstream gives every building's seller soldiers of the building's side, through
a `SpawnActorsOnSell` block for each side in `^Building`, and gives each destroyed
building the soldiers of its own `SpawnSurvivors` list. It has no block or list for the
Yuri side, and M4c's Yuri buildings leave no survivors.
Decision: `^Building` gets a block for the Yuri country, whose soldiers are the
initiate, and the yards' blocks add a Yuri engineer, as M3's add a Soviet one. Each Yuri
building leaves as many initiates as the Soviet building of its role, the yard's
engineer a Yuri engineer; the dominator leaves the superweapons' number. The naval yards
drop the Yuri block, as upstream's drop every side's, and the wall's kind, upstream's
`^Wall`, has none, so neither a naval yard nor a wall leaves a crew when sold.
Rejected for now: an importer row that counts each building's crews from Wenbo's files.
It is the faithful end state, but the same row would change every Allied and Soviet
building's crews, upstream's among them, which belongs with M5's rules diff, as D-080
says of prerequisites. *Superseded by D-155*, which counts every side's crews as the original does.
Consequences: the three sides' crews follow one pattern until M5 compares them all with
the original's (open question 5 of the design note). Since the block that serves is
fixed when a building is made, a building that a Yuri player captures gives its
builder's crew.

## D-087 — M4e, M4f, M4g, M5 and M6 are built at the same time (2026-12-16, M4)
Context: CLAUDE.md builds one milestone at a time, in PLAN.md's order, and M3c's report
stacks each part of M4 on the one before. Wenbo asked for M4's last three parts, M5 and
M6 to be built in parallel, and for the local models never to stand idle. One Mac plays
every game and runs every build, and decisions, engine patches and delegation tasks are
numbered in one sequence each.
Decision: each of the five runs in a Claude Code session of its own, on a branch from
M4d's tip, in a worktree under the main checkout's git-ignored `build/worktrees/`, while
M4d finishes in the session that started them. One lock lets one game or .NET build run
at a time across the sessions. Each branch takes blocks of numbers: decisions M4d up to
D-089, M4e D-090–D-099, M4f D-100–D-119, M4g D-120–D-129, M5 D-130–D-159, M6
D-160–D-189; engine patches M4d 0017–0019, M4e 0020–0029, M4f 0030–0039, M4g 0040–0049,
M5 0050–0059, M6 0060–0069; delegation tasks M4e 2000–2999, M4f 3000–3999, M4g
4000–4999, M5 5000–5999, M6 6000–6999. A block's unused numbers stay gaps. M4d merges
first; after it, each branch merges `main` into itself rather than rebasing, passes its
checks and CI against that `main`, and merges.
Rejected: the plan's stacking of each part on the one before, which keeps every branch
free of conflicts but builds one part at a time.
Consequences: a branch may meet conflicts in the files every part touches: STATUS,
FEATURES, DECISIONS, the importer's mapping and art rows and the AI's lists; the branch
that merges later resolves them in its merge of `main`. M4's acceptance is checked once
its last part is on `main`, and M5's work for the Yuri side, its AI and the
four-player game with every side, waits for M4's parts. M6 stops for Wenbo to pick an
upscaler before its batch, as PLAN.md asks.

## D-088 — A building drawn from its art takes its size from the same foundation (2026-12-16, M4)
Context: D-041 has the sequence import place each listed building's images over its art's
foundation, and the rules import size a building from that foundation only when its rules
leave it one cell. The Yuri buildings of M4c and the bio reactor inherit a Soviet
building, and with it a size, so their images followed one foundation while their cells
followed another: the importer sized none of them, as D-083 and their comments assumed
it did. A building whose images and cells disagree is drawn off its cells, and is
selected, hit and walked around where it isn't drawn.
Decision: the rules import reads the art sequences' list (`tools/import/art_sequences.toml`,
through `sequences_from_art`) and gives each listed building the size of the art section
the list names, whatever size its rules give it, standing on every cell of it; one whose
rules give it that size already keeps their footprint, with any cell it leaves passable,
such as a factory's door. A building of one cell takes its art's size as before, and any
other keeps its rules' size. Either way a building keeps its rules' size, and the import
says so, when the new one would cover the cell of one of its exits, where the units it
makes would be shut in. A listed image that no building of `BuildingTypes` matches, or
whose actor is no building, is reported and left alone.
Rejected: sizing every building from its art, which would change upstream's buildings,
whose images upstream places for the sizes its rules give them, and belongs with M5's
rules diff; resetting each listed building's size to one cell in our rules so that the
old test catches it, which would write a size only to have it overwritten; a second
list in the mapping, which would have to follow the art list by hand; and moving a
parent's passable cells onto the new size, which would guess where the art's door is.
Consequences: an inherited building's other fields sized for its parent stay
placeholders, as D-083 says of the Yuri barracks' exits, and a building sized anew has no
passable cell until its rules give it a footprint of that size. A building added to the art list
takes its size from the import with its images, so no test map may lay out a case around
an inherited size; a map that needs a size of its own pins it.

## D-090 — The genetic mutator detonates its weapon at once, in the explosion mode only (2026-12-16, M4)
Context: ModEnc describes two modes for the original's genetic mutator, which
`[General] MutateExplosion` chooses between: a blast by `[SpecialWeapons]
MutateExplosionWarhead` with 10,000 damage, shaped by the warhead's spread, falloff and
Verses; or a lethal blow by `MutateWarhead` to each soldier in a fixed 3×3 block of cells.
No engine power just detonates a weapon: upstream's ion cannon needs an effect at the
target, where the original shows only the soldiers' own animations.
Decision: a new `DetonateWeaponPower` detonates its weapon at the target as the power is
used, fired by the owner's player actor as the dominator's blast is (D-059). The mutator's
weapon is the explosion mode's, whose spread, falloff and Verses the importer reads from the
warhead `[SpecialWeapons]` names (D-096). For a set of files that selects the cell mode,
which isn't built, or that chooses no mode, the import keeps the hand-written blast and says
so (docs/design/genetic-mutation.md).
Rejected: `IonCannonPower` with an empty effect; building the cell mode too, which needs a
warhead for a square of cells, no engine warhead has one, and ModEnc describes the mode
only loosely.
Consequences: the animations the original plays on a superweapon's building as its power
charges and fires wait for M5's superweapon presentation.

## D-091 — A soldier mutates on its death, into a brute made when its animation ends (2026-12-16, M4)
Context: in the original, a soldier killed by a warhead of the mutation's death type plays
`[General] InfantryMutate`'s animation, owned by its killer and in the killer's colours,
and the animation's end makes a brute for that player. A type that `NotHuman` marks dies by
its first death animation instead.
Decision: a new `MutatesOnDeath` trait, on every soldier through `^Infantry`, plays its
animation where the soldier died, in the killer's owner's player palette, and when it ends
creates its actor for that owner: on the victim's sub-cell if free, else another free one of
the cell, else the nearest cell within two where the new soldier may stand; none if the
killer's owner has lost by then, or there was no killer. `^Infantry` grants `human`, which
the trait requires, and without which its new `WithDeathAnimation@nothuman` plays the
first death animation for `MutationDeath` (and `BruteDeath`, D-092). A `[[flag_inherit]]`
row gives each soldier whose section sets `NotHuman` a template, `^NotHuman`, that switches
the grant off: the original's soldiers are human unless it says otherwise.
Rejected: `SpawnActorOnDeath`, which makes the brute at once, over the animation and with
no sub-cell of its own; a temporary actor that plays the animation, whose life would have to
match the art's length in typed ticks; `WithDeathAnimation`, which draws in the victim's
owner's palette; a template of the human traits that each soldier the flag doesn't mark
inherits, which would make a soldier that the import never reaches inhuman, against the
original's default, and change every imported soldier's rules; a `[[removal]]` row, which
the engine refuses where a soldier and the soldier it inherits are both marked (D-083).

## D-092 — The brute inherits the conscript, and its victims die by an animation of their own (2026-12-16, M4)
Context: the brute is a Yuri soldier with no Soviet counterpart, which punches what it
attacks. Our rules give the conscript what every soldier of the mod needs: weapons fired
from garrisons and open-topped carriers, and a pause while a temporal beam holds it. A
soldier the original's brute kills plays `[General] InfantryBrute`'s animation in place of
its own death (`InfDeath` 10, ModEnc), unless `NotHuman` marks it, which forces its first.
Whether vehicles crush a soldier is a flag of its section, which no import row reads yet.
Decision: `brute` inherits `e2`, as the initiate does (D-083), and overrides its
prerequisites, its weapons (`Punch`, `PunchE`, also from open-topped carriers), its art
and its stance, and drops the garrison weapons. It starts on `AttackAnything`, as
upstream's dogs do, since the conscript's stance holds an idle unit where it stands, out of
its fists' reach; but a building without a weapon it goes for only on an order to move and
attack, as a player's units do in the first Red Alert, whose source EA published. An
`[[actor]]` row gives every type the cells within which it looks for an enemy,
`GuardRange`, as `AutoTarget`'s `ScanRadius`. The fists' warhead deals `BruteDeath`: a new
`WithDeathAnimation@brute` on `^Infantry` plays `die10` for it while the condition `human`
holds (D-091), `WithDeathAnimation@nothuman` the first death animation otherwise, and
`^Animal`'s sequences gain `die10`. A new `[[flag_inherit]]` row on `InfantryTypes` gives
every soldier whose section says it can't be crushed a template, `^Uncrushable`, that
switches its `Crushable` off, as `^NotHuman` does the grant of `human` (D-091).
Rejected: writing the brute out on the shared templates, which would miss or copy what
our rules add to the conscript; playing the victims' animation with a weapon fired on
death; hand-writing `-Crushable:` on the brute alone; a `[[removal]]` row, which the engine
refuses where a soldier and the soldier it inherits are both marked (D-083), as the brute
and the conscript it inherits may be.
Consequences: the import makes every soldier the game's files call uncrushable so, not the
brute alone. The importer's tests cover the row; no map case does, since a map can't know
whether the import gave a soldier the template.

Amended on 19 December 2026 (M5): `GuardRange` now ends at 16 cells, as far as the original
looks at most (ModEnc).
A soldier whom vehicles can't crush was proof against the battle fortress too, where the
original's crushes whatever isn't `OmniCrushResistant` (ModEnc). Every soldier now has a
second `Crushable`, in the crush class that only the fortress's locomotor names, and a
second `[[flag_inherit]]` row switches that off by the template `^OmniCrushResistant`. The
locomotor no longer names the class `infantry`: the engine would tell a soldier in two of
its classes twice that it comes. An order to move and attack isn't the only one that takes a
brute to a building without a weapon: the engine guards, and walks to a rally point, by the
same activity.

## D-093 — The psychic sensor becomes the Yuri side's radar (2026-12-16, M4)
Context: upstream's `napsis` is a Soviet building of the Support queue that sees cloaked
units. In Yuri's Revenge it is the Yuri side's radar building, and until M4e the side had
no radar, so it could build no battle lab (M4c's report).
Decision: `napsis` moves from our Soviet rules to the Yuri side's: the Building queue,
prerequisites hand-written after upstream radar's pattern and checked privately (D-080),
which replace upstream's Soviet ones, and `naradr`'s radar traits: it grants `radar`, gives
the radar map while powered, and a spy who enters it resets its owner's map. Its cloak
detection's reach comes from a new import row on `SensorsSight`, which reads buildings only:
a unit's sensors need a flag of their own, which no row reads yet.
Consequences: a Soviet player builds no psychic sensor; the AI's Yuri base builds one.

## D-094 — The psychic sensor shows enemy units' attack orders as dashed lines (2026-12-16, M4)
Context: the original's sensor shows its owner, within `PsychicDetectionRadius`, each enemy
unit about to attack, by a dashed line to its target. The engine draws a unit's order lines
only for its owner and allies, solid, and a unit that attacks frontally shows its target
only through its order line, and draws none for a target it takes up on its own.
Decision: a new `RevealsAttackOrders` trait draws, for its owner, the owner's allies and
observers, and while the sensor has power, a dashed line from each enemy unit within range
to each target of its attack orders: the order lines in the colour of one of its attack
traits. An order to enter the target, to capture it or plant a charge on it, shows no line,
though its order line may take an attack's colour, and neither does a harvester gathering
ore, whose order line takes that colour too. A line takes the colour of the unit's owner. A
new `DashedLineRenderable` draws it.
Rejected: showing every order line (moves too), more than the original shows; showing
every target a unit aims at, which needs an engine patch.
Consequences: a unit firing on its own at what comes near shows no line. A scripting
property lists the attackers a sensor reveals, for the test map.

## D-095 — The psychic reveal is upstream's actor-spawning power with a camera (2026-12-16, M4)
Context: the original's psychic reveal lifts the shroud within `[CombatDamage]
PsychicRevealRadius` cells of its target. Upstream's `SpawnActorPower` creates an actor at
the target for the power's owner for a set time, and may be aimed under the shroud.
Decision: the sensor's `SpawnActorPower` places `camera.psychicreveal`, upstream's
`CAMERA` with the import's radius, for 150 ticks, as long as the spy plane's camera stays.
Rejected: a power of our own.

## D-096 — Import rows may read keys of other sections than [General] (2026-12-16, M4)
Context: the reveal's radius lives in `[CombatDamage]`, the mutator's warhead in
`[SpecialWeapons]`, and the reveal's camera is an actor of ours that no INI section maps.
`[[general]]` rows read only `[General]` and set every mapped actor with a trait, and
`[[general_weapon]]` rows read only `[General]`'s damage and warhead keys.
Decision: both kinds take an optional `section`, `General` unless given; `[[general]]` takes
an optional `actor`, which sets only that actor of ours, mapped or not; and
`[[general_weapon]]` takes an optional `spread`, which also imports the named warhead's
`CellSpread` and `PercentAtMax` into the weapon's `Range: 0, <spread>` and
`Falloff: 100, <percent>`, and an optional `requires_flag`, a `[General]` key that must read
true, choosing the weapon's mode: where the key is false, missing or not a boolean, the row
imports nothing and says so, which is how the import reports the mutator's cell mode and
files that choose no mode (D-090).
Amended on 20 December 2026 (M5): an optional `fixed_damage` says that the original's engine
fixes a blast's damage, as it does the mutator's. The import reports a blast whose damage it
doesn't find, and would report this one with every set of files.
Rejected: new row kinds for each section.
Consequences: the dominator's blast could take its warhead's spread the same way; M5's
rules diff decides.

## D-097 — A test map may give a unit the order of a player's click (2026-12-16, M4)
Context: a script's `Attack` and `Demolish` queue their activity with no order line (README's
lessons: a script gives no orders), and the psychic sensor shows by those lines an attack
order, and not a soldier's order to plant a charge.
Decision: a scripting method, `ClickOn`, picks the order that a player's plain click on an
actor would give, as `ClickOrderFor` names it, and resolves it through the traits'
`ResolveOrder`, as the engine does with an order it has validated, so that it carries its
order line.
Rejected: showing a script's attacks too, which the original doesn't; a method for attacks
alone, which leaves the charge untested; one that gives any order by its name, which could
give what no click can.
Consequences: every client's script gives the order at the same tick, so it never crosses
the network.

## D-098 — Animals die by their first animation to a psychic death (2026-12-16, M4)
Context: upstream's animals inherit `^Infantry`, whose `WithDeathAnimation@effect` plays a
soldier's radiation, psychic and electric deaths, `die4` to `die6`, which soldiers' images
have. `^Animal` maps the radiation and electric deaths to the animals' own first and
second animations, but its death types merge into the soldier's, so the psychic death's
`die5` stays, and only the chimpanzee's image has it. A psychic wave (`PsiWave`), which hits
infantry, that killed a cow, an alligator or a polar bear would throw as the game looked up
the animation. The engine's sequence check reads the animation's name only as a prefix and
lets it pass; the death-animation lint that M4e adds (docs/design/brute.md) finds it.
Decision: our `^Animal` maps the psychic death to the first animation too, as upstream maps
radiation, and as `^NotHuman` makes a soldier die by its first to the brute's blow and the
mutation (D-091, D-092).
Rejected: dropping the psychic death from the animals, which would leave no body; giving
their images the soldiers' `die5`, drawn for a soldier's body; editing upstream's files,
which we keep as upstream has them.
Consequences: the chimpanzee, whose rules name its own effect deaths, keeps them.

## D-099 — A soldier in the water dies by its swim death and doesn't mutate (2026-12-16, M4)
Context: upstream's swimmers, `ghost` and `tany`, inherit `^WithSwimSuit`: they turn their
land death animations off while `swimming` and play `swim-die` for the death types upstream
names. The brute's blow and the mutator's blast reach a swimmer, which keeps its `Ground`
target type, but their death types weren't among those, and the death animations and the
mutation that M4e adds to `^Infantry` didn't look at `swimming`: a swimmer the brute killed
played the brute's animation over the water, and one the mutator killed raised a brute on
the nearest land within the search's reach.
Decision: our rules add to `^WithSwimSuit` `!swimming` on `MutatesOnDeath` and on the
brute's and the not-human death animations, and give `WithDeathAnimation@Water` the brute's
death type, for the second animation, which bullets play, and the mutation's, for the
first, which explosions play. So a swimmer dies by its swim death to the brute's blow and to
the mutator's blast alike, and no brute rises from it. `ccomand` inherits `ghost` but takes
its swim suit off, and `ptroop` inherits `ccomand`: nothing grants them `swimming`, so our
rules give them back the conditions of a soldier on land.
Rejected: a brute on the nearest land, which hands the firer a brute where none of its
victims stood; a brute on the water, where no soldier's locomotor lets it stand.
Consequences: the mutation map's `swimmer-unmutated` checks it, on a patch of open water
that `tools/testmaps/flood_map.py` floods into the map.

## D-100 — A gattling's spin-up is a trait of its own, driven by its aim (2026-12-16, M4)
Context: the original's gattlings keep a rate that rises in each frame in which the unit
fires and falls in each frame in which it doesn't; the stage ends it reaches pick the
weapons it fires, and an elite unit has stage ends of its own. The engine's nearest trait,
`GrantConditionOnAttack`, counts shots and takes a level back after a delay.
Decision: a `Gattling` trait keeps the rate in a pure class, `GattlingRate`, rises in each
tick in which one of the unit's attacks aims at a target, neither paused nor disabled,
and falls in any other tick; a gattling tank in a tank bunker aims with its own attacks
there. It grants its condition once for each stage past the first, and each stage's
armaments require their count. Promotion swaps the stage ends and keeps the rate; a
pause holds it; a disabled trait drops it to zero.
Rejected: `GrantConditionOnAttack`, whose times would follow the weapons' rates of fire
rather than the original's frames; one armament with a `ReloadDelayMultiplier` for each
stage, since a stage changes the whole weapon; two traits, one for each rank, which would
start a promoted unit's rate from zero.
Consequences: one frame is one tick, as in every other time the importer converts. Aim is
the engine's: a target out of range, or out of the turret's arc, isn't aimed at, so the
rate falls while the unit closes in (open question 1 of the design note).

## D-101 — The importer writes a gattling's stages, armaments and weapons (2026-12-16, M4)
Context: how many stages a gattling has, where they end, how fast its rate moves and which
weapon each stage fires are all in Wenbo's files, which committed rules may not state.
The stage armaments' number would state the stages' number.
Decision: the committed rules give each gattling a ground and an air stand-in armament for
each rank it can reach, firing two stand-in weapons of ours, and a `Gattling` trait with
one stage. A `[[gattling]]` row of the mapping sets the trait's rates and stage ends from the
unit's section, copies the stand-ins once for each stage with the stage's weapon and the
stage's condition joined to theirs, and removes the stand-ins. A stage weapon that our
rules don't define is written into the imported weapons as a weapon inheriting the
stand-in it replaces, and the weapon rows give it the original's numbers.
Rejected: stage armaments and weapons written by hand, which would state his numbers and
names.
Consequences: a checkout without the import loads, and each gattling fires its stand-ins
there at one stage. Each gattling's first stand-in asks for that condition in a test that
holds in any stage: where the import hasn't run, as in CI, it is the condition's only reader,
and the engine's lint refuses a condition that nothing reads. The importer's tests build their
own small INI and rules.

## D-102 — Ships are repaired beside a naval yard (2026-12-16, M4)
Context: upstream's ships and sea creatures name the naval yards in `Repairable`, which
moves a unit onto its repair building's centre cell. A naval yard covers that cell, so a
ship ordered there stops beside it and is never repaired, at any of the three yards
(M4c's report).
Decision: `^Ship`, the dolphin and the giant squid trade `Repairable` for the engine's
`RepairableNear`, naming the three yards: a damaged ship waits within four cells of an
allied yard while the yard repairs it at its owner's cost. A scripting property gives
scripts the same `OrderRepair` for such units as for the others.
Rejected: a dock in the yard, a centre cell ships may enter, which would change three
buildings' footprints and let one ship in at a time; a trait of our own, since the
engine's does the work, as it does for the engine's RA mod.
Consequences: several ships can be repaired at one yard at once. Whether the original
docks them one at a time is left for M5's comparison with it.

## D-103 — A removal an actor inherits isn't imported twice (2026-12-16, M4)
Context: the rules import writes a `-Trait:` override for each mapped actor whose section
asks for the trait's removal and whose hand-written rules have the trait. Its index of
those rules is resolved, so it can't tell that one mapped actor inherits another: when
both ask for the same removal, the parent's override already takes the trait from the
child, and the engine refuses the child's own override for a trait it no longer has, so
the game doesn't load.
Decision: the index command also writes each rules node's own keys, in the order in which
the engine merges the mod's files, with the parent each Inherits key names. The import
resolves a trait as the engine's `ResolveInherits` does, key by key: an Inherits key adds
it if the parent still has it once the parent's own removal is merged, the trait's key
adds it, its removal takes it. It writes a removal only for a trait the actor still has,
and reports an actor whose section keeps a trait that an inherited removal takes, since
an override can't give it back.
Rejected: the parents alone, skipping a removal that an ancestor makes, which is wrong when
the child's own key, even one that changes a field, brings the trait back; reading the
files in Python, which would have to repeat how the engine finds them; leaving the trait in
the parent, which would lose the original's value; writing the actor's rules without the
actor it inherits, which would copy them.
Consequences: the index's JSON has a third object, `own`, and the index command repeats,
on keys, the engine's private merge of the files (tested against its cases). An index
without it reads as before: the actor's resolved rules say whether it has the trait.

## D-104 — A bunkered vehicle stays in the world, its moves wrapped (2026-12-16, M4)
Context: the tank bunker (`NATBNK`) takes one vehicle, which fires from it with three
bonuses from `[CombatDamage]`. The original keeps the vehicle in the world at the
bunker's centre, drawn, turning its turret and open to attack (ModEnc). The engine's
`Cargo`, which the bio reactor and garrisons use, takes its passengers out of the world.
Decision: `TankBunker` on the building and `Bunkerable` on the vehicle. The vehicle drives
to the bunker's centre and turns there; it keeps its own traits, and `Bunkerable` grants a
condition that its rules' firepower, reload and range multipliers ask for. Every move of
the vehicle goes through `Bunkerable`'s move wrapper, the engine's `IWrapMove` that a
deployed unit uses to undeploy first. Inside, a move is dropped with the activity it
serves, such as an attack on a target out of reach, unless an order of `LeaveOrders` came
after the vehicle's latest order of `StayOrders` or into a bunker, or a script lets it go;
then the vehicle drives from the bunker's centre to its own cell's before it moves on. The
wrapper decides as its move starts, after every trait has resolved the order. The importer
turns the rate-of-fire multiplier into the reload's reciprocal percentage and the additive
range bonus into each vehicle's percentage of its first weapon's reach
(`docs/design/tank-bunker.md`).
Rejected: the vehicle as cargo firing through ports (cookgreen/Yuris-Revenge's approach),
which hides it and turns its turret away from its targets; `Mobile` paused while inside,
whose paused chase keeps its attack locked on a target out of reach, whose order's move
would start half a cell from an even-sized bunker's centre, and which depends on which
trait resolves the order first; moves that wait in the wrapper, which lock the attack the
same way; an engine patch for an additive range bonus, while a percentage is exact for the
first weapon.
Consequences: a script's move, which the engine builds without the wrapper, takes its
vehicle off the bunker's centre and so out, as a chronoshift does. With queued orders the
latest decides, so a move queued between orders into two bunkers is dropped in the first.
A second weapon of a different reach gets a slightly different bonus from the original's.
Whether the original gives a bunkered vehicle armour, and how a player gets it out, are
open until M5's comparison.

## D-105 — Test maps give a player's queued clicks, clicks on cells and stop key too (2026-12-16, M4)
Context: scripts give orders through functions of their own (`Move`, `Attack`), which
queue activities and skip the traits' answers to the orders a player gives. A trait that
acts on an order, such as `Bunkerable` letting its vehicle leave on a move order, can be
tested only with a player's order, and D-097's `ClickOn` gives just a plain click on an
actor.
Decision: `ClickOn` takes a second argument, `queued`, that picks and gives the order with
the modifier that queues orders, and `ClickAt(cell, queued)` does the same for a click on a
cell. `PressStop()` gives the stop key's order, checked and resolved as theirs are: the
script's `Stop` only cancels activities, after which a turreted attack keeps firing at its
target.
Rejected: issuing the order through the order manager, as bots do, which in a game of
several players would send it once from each client; testing the order handling in unit
tests, which would need a world of actors.
Consequences: the world's order validators, which check the player who sent an order,
aren't asked; a test map uses these properties for the order a case is about and the
scripting API for the rest.

## D-106 — Our rules name a unit's weapons, which the import fills (2026-12-16, M4)
Context: the Magnetron's two weapons, and their veterans', need names in our rules. The
importer fills a weapon only from the INI section of the same name, and naming ours after
the original's sections would put names from Wenbo's files into committed text.
Decision: `[[unit_weapon]]` rows name an actor of ours, a key of its section (`Primary`,
`ElitePrimary`, `Secondary`, `EliteSecondary`) and a weapon of our rules; the importer
fills that weapon from the section the key names, with the same weapon and warhead rows as
a namesake. A weapon with a namesake in the INI file is filled from the namesake, and a
row naming a weapon an earlier row fills is refused, so each weapon is filled once.
Rejected: renaming our weapons after the original's at import time, which would change the
names our rules and maps use with each import; hand-written weapon values, against the
rule that the original's numbers come through the importer.
Consequences: a veteran's weapon the original doesn't name keeps its rookie's values
through inheritance, and the import reports a key whose weapon is missing.

## D-107 — No beam takes a bunkered vehicle or one in the air (2026-12-16, M4)
Context: ModEnc says the original's tractor beam has no effect on a vehicle inside a tank
bunker, nor on a unit already more than 128 leptons up; a beam that took a vehicle falling
from another would catch it in mid-air.
Decision: `Tractable.Hold` refuses a vehicle no beam holds while it is higher than
`MaxTakeHeight` (512, 128 leptons) or while a trait implementing `IPreventsLift` says so,
as `Bunkerable` does while its vehicle is inside. A beam that already holds a vehicle
keeps it at any height.
Rejected: a `bunkered` condition pausing `Tractable`, which the condition lint would
refuse on the vehicles that never enter a bunker; letting the beam lift a vehicle out of
its bunker, which the bunker allows for any move off its centre, against the original.
Consequences: a vehicle falling from one beam can be taken by another only in the last
half cell of its fall. Whether a bunker keeps its vehicle down is decided by code, so the
test map's case has no rules break that catches it.

## D-108 — A lifted vehicle is an air target (2026-12-16, M4)
Context: a vehicle held in the air shouldn't be hit by ground weapons or repaired from the
ground, but the beam that holds it must keep aiming at it, and anti-air weapons should
reach it, as they reach a unit in the air.
Decision: `lift.yaml`, loaded after `frozen.yaml`, restates the ground targetables'
conditions with `!airborne`, which `Tractable` grants from `AirborneHeight` up, and adds
`Targetable@lifted` with `Air, Lifted` from then on; the beam's weapons aim at `Vehicle,
Lifted`. Being erased, infested and crushed end at `lifted`, once it has stopped (D-110).
Rejected: switching one targetable's types with a condition, which the engine can't do;
lifted vehicles that nothing can target, against the original, where they are shot down.
Consequences: a vehicle whose own rules pause `Mobile` on more than `chronodisable` must
add `lifted` there, which `CheckTractableActors` checks; a template that restates these
targetables must keep the lift's conditions.

## D-109 — The lift's numbers come from each vehicle's jumpjet keys (2026-12-16, M4)
Context: ModEnc says the beam lifts a vehicle with the vehicle's own `JumpjetHeight`,
`JumpjetClimb`, `JumpjetCrash` and `JumpjetSpeed`, and gives their built-in defaults; the
three speeds have fractions. `[JumpjetControls]` would set other defaults, but ModEnc
believes the section obsolete in Yuri's Revenge.
Decision: `[[actor]]` rows read the four keys of each vehicle into its `Tractable`,
through three new conversions: `jumpjet_height`, whole leptons, refusing a height under
208, which ModEnc calls void; `lepton_rate`, leptons a frame rounded half up to world
units a tick; and `climb_rate`, the same, refusing a climb that rounds to nothing. The
trait's defaults are ModEnc's built-in values, and `[JumpjetControls]` isn't read.
`JumpjetSpeed` is read as leptons a frame, as the climb is.
Rejected: `[[general]]` rows from `[JumpjetControls]`, which would run after the vehicles'
own rows and overwrite them, for a section ModEnc says the game ignores.
Consequences: should M5's comparison find `JumpjetSpeed` in another unit, only its row's
conversion changes.

## D-110 — A beam lifts a vehicle only once it has stopped (2026-12-19, M4)
Context: the engine lets nothing cut short a step between two cells, nor the drive out of a
factory, a transport or a bunker. The first hold cancelled what the vehicle was doing and
paused its `Mobile` at once, so such a drive stayed pending through the lift and went on
once the vehicle had landed elsewhere: it jumped back to where the beam had taken it.
Decision: the first hold grants `stopping`, on which the vehicle takes no order, and until
it is idle `Tractable` cancels on every tick whatever it finds it doing: what the beam
interrupted, what that queues as it ends, such as a repair's drive to the depot's rally
point, and whatever else gives it an activity, such as a nudge. On the first tick it is
idle it is lifted, which grants `lifted`. Two vehicles never hang over one cell, where they
would come down on each other: a beam waits to lift one while another hangs above it, and
draws none to where another hangs. A harvester taken from its harvest, or from what stands
before one, such as its drive out of the factory, goes out to harvest once let go, unless
its owner told it to stop or attack while it hung, as nothing else starts a harvest again
(D-053).
Rejected: an activity of our own that waits behind the drive and lifts the vehicle, which
an order or a nudge would cancel; pausing `Mobile` without cancelling, which leaves the
drive pending just the same; landing the vehicle at the drive's end, against what the
player sees.
Consequences: a beam takes a vehicle a moment later, up to a second on a slow one that has
just begun a step. One under repair first waits out the repair's step and leaves the depot,
where the engine lets no vehicle stay. A frozen, sold or killed vehicle ends the wait as it
ends a lift. A robot tank without its control centre is lifted too: the engine pauses a drive
only between two steps, and a paused one still ends once it is cancelled. Only one that loses
the centre on its way out of the factory is held on the ground and never lifted, since the
engine pauses that drive where it is; M5 looks at it (`docs/design/m5-skirmish.md`).

## D-111 — A lifted vehicle hangs where the beam can still fire (2026-12-19, M4)
Context: a beam holds a vehicle only while its weapon goes on hitting it, and the engine
fires no weapon at a target within its minimum range, which the rules import fills in.
Where that is longer than the hang distance, the beam drew a vehicle in to where it
couldn't hit it, let it fall, and the Magnetron backed off to lift it again. The test map
didn't fix the beams' minimum range, so its cases hung on the import's.
Decision: each hit tells `Tractable` its weapon's minimum range, and the vehicle hangs at
`HangDistance` or one world unit outside that range, whichever is farther.
Rejected: a longer default `HangDistance`, which would have to follow a number the import
may change; leaving the beam's minimum range out of the import, which would let a
Magnetron lift a vehicle that stands beside it.
Consequences: how near a vehicle hangs depends on the beam that holds it as well as on the
vehicle, and M5's comparison of the hang distance looks at both.

## D-120 — Berserk is a condition the gas grants, read by a trait of the unit (2026-12-16, M4)
Context: the chaos drone's gas sends units berserk for a time its damage and the armour
decide: they take no orders and attack what is near them, their own side included.
Upstream has nothing of the kind; `OpenRA.Mods.AS`'s `Berserkable` attacks a random actor
and drops its targets by taking its actor out of the world and back.
Decision: `BerserkWarhead`, a spread warhead whose damage is a time, grants each unit it
reaches an `ExternalCondition@berserk` for that time, scaled like damage. `Berserkable`,
enabled by the condition, overrides the unit's auto-targeting and picks, by the unit's own
target priorities but at every relationship, a target to attack as a forced attack.
The gas's weapon is valid against one target type, which the same template gives, since the
engine fires at what a weapon's own types take and never asks its warheads.
`RejectsOrders@berserk` refuses every order while it holds, and a lint keeps every other
`RejectsOrders` of a berserk-able actor that refuses or excepts orders by name off while
it does, since such an instance lets every other order through (`RejectsOrders.cs:50`):
the GI's and the guardian GI's deployment ones now also need `!berserk`.
Rejected: a timer of our own, which only the original's negative damage, by which a hit
shortens the time, would need; a world order validator, which leaves the cursor offering
orders; an engine patch to the order check, avoidable; copies of every armament that fire
at every relationship.
Consequences: a frozen berserk unit's time runs on, as `ExternalCondition`'s timers do;
only its attacks and its search for a target pause.

## D-121 — A second gassing keeps the longer time (2026-12-16, M4)
Context: ModEnc doesn't say what a second gassing does to a berserk unit's time.
Decision: the time left becomes the longer of the two, as `ExternalCondition` without caps
gives, each grant keeping its own timer.
Rejected: adding the times, which would let one drone keep a unit berserk long after it
stopped; replacing them, which would let a weak hit at the cloud's edge shorten a strong one.
Consequences: M5's comparison with the original may change it.

## D-122 — Poison gas is a world effect with no owner (2026-12-16, M4)
Context: the virus's cloud drifts with the wind and hurts what it passes over for a long
time after the kill, the virus dead or not.
Decision: each puff is an `IEffect`, as projectiles are, that moves and pulses its weapon
by the shared random only, with the world actor as the firer, as upstream's radiation
hurts actors.
Rejected: an actor per puff, which would add actors to the actor map and every actor query
and still need movement of its own; crediting the dying soldier's owner or the virus's.
Consequences: no player gets the kills the gas makes, and its damage counts in no score.

## D-123 — The gas hurts its own cell, through a warhead of ours (2026-12-16, M4)
Context: the original's gas hurts each object in the particle's cell, without spread.
Decision: `CellDamageWarhead` hurts every actor in the impact's cell, each by the full
damage scaled by `Versus`, but those immune to poison, whose template's target type is
among its `InvalidTargets`.
Rejected: a spread warhead, which reaches by distance across cell edges and scales by it.
Consequences: a soldier at the edge of a puff's cell is hurt, and one just outside isn't.

Amended on 19 December 2026 (M5): where a high bridge crosses a cell, the gas hurts only
whoever is on the surface it lies on, the deck or the ground beneath. The puffs always lay
on the ground, and a cloud on a bridge hurt whoever stood under it.

## D-124 — The disc drains from over the building, with a reach of half a cell (2026-12-16, M4)
Context: the original's drain works only while the disc is over the building's foundation,
and its hovering moves it there whatever the weapon's range.
Decision: the drain weapon reaches less than half a cell, a number of ours, so the
engine's attack moves the disc over a footprint cell before it fires; `DrainWarhead`
checks that it is over one, the cells that units may cross included. The import leaves
the drain's range alone.
Rejected: the original's range with an attack activity of our own.
Consequences: a drain's reach is the only weapon number of the disc not imported.

## D-125 — A drain never cuts an outage short (2026-12-16, M4)
Context: `TriggerPowerOutage` sets the time left, shorter or longer, and the drain must
keep the base out of power while it lasts.
Decision: each drain puts its owner out of power for its hold's window only if the outage
running has less left.
Rejected: triggering it every shot, which would cut a spy's longer outage short.
Consequences: the outage ends up to one window, two of the drain's reloads, after the last
drain.

## D-126 — Effect images come through the art import (2026-12-16, M4)
Context: the gas, the virus's death and the drain each play an animation the game's rules
name, and its file and frames are facts of his files.
Decision: effect rows in `tools/import/art_sequences.toml` follow the rules' keys, written
`[Section] Key`, to each animation and write its sequence, under an image name of ours,
into the git-ignored `sequences/imported/effects.yaml`; CI gets placeholders, as for the
other imports. An animation that loops for as long as it lasts gives its loop's frames,
from `LoopStart` up to `LoopEnd`, and each frame shows for `900 // Rate` ticks (ModEnc's
`Rate`); a key that changes the frames in another way is refused.
Rejected: typing the files in committed sequences; playing a looping animation's frames
before its loop, which an overlay shown for as long as the drain lasts can't repeat.
Consequences: without the import the three animations are placeholders.

## D-127 — The floating disc is a hovering aircraft (2026-12-16, M4)
Context: the original's disc hovers over its target; OpenRA's ground locomotors can't
cross a building.
Decision: `disk` is an `^Aircraft` with `CanHover`, `VTOL` and `CanSlide` that attacks
with `AttackFrontal`, as upstream's Kirov does, built by the war factory.
Rejected: a ground unit with a hover locomotor.
Consequences: anti-air weapons hit it and anti-ground ones don't, as they do the Kirov.

## D-128 — Gas puffs live, pulse and drift as the original's particles do (2026-12-16, M4)
Context: the virus's cloud is gas particles that its death animation spawns, each leaving
another when it ends; the game's rules give their life, damage delay, wind and frames,
which ModEnc documents.
Decision: a `[[gas]]` mapping row imports one particle into a `SpawnGas` warhead: MaxEC is
its lifetime, which each puff lengthens by a random bonus of up to as much again; MaxDC is
its pulse interval; `[General]`'s wind direction and the particle's WindEffect give the
step the wind moves it every tick; and a particle that is deleted on its last state lives
no longer than its frames take (`MaxLifetime`). The weapon each puff pulses takes the
particle's damage and its warhead's Verses. Its frames run from StartFrame up to
EndStateAI, the limit of its states, which it never shows, as a range's end; each lasts
StateAIAdvance ticks. The two-lepton random drift is a fixed field of ours.
Rejected: one value of ours per field, as the hand-written weapons had them.
Consequences: a particle whose life outlasts its frames shows its last frame until it
ends, as the original's does.

## D-129 — A template that reaches an heir is reported, as a removal is (2026-12-16, M4)
Context: a `[[flag_inherit]]` row gives an actor a template, which reaches whatever
inherits that actor in our rules too, even a type whose own section asks for none. The
import's removals reach heirs the same way, for which the index's own keys stand (D-103).
Decision: the import follows the own keys to whom an actor inherits, straight or through
others, and reports each actor that takes a row's template from one although its own flag
asks for none. It writes the template all the same.
Rejected: stopping the import, which would leave every type without its values over one;
M5's rules diff makes each report a finding that needs an explanation, so none is missed.
M4g's own resolver of the rules' blocks, which refused such a removal or template: M4f
solved the removals at the same time with D-103, and one mechanism is enough.
Consequences: a type that a report names gets its own hand-written rules (D-083).

## D-130 — The committed faithfulness report gives tallies only (2026-12-16, M5)
Context: PLAN.md's M5 asks for a rules diff and combat checks that compare our rules
with the values the importer reads from Wenbo's files, and for a committed
`docs/reports/fidelity.md`. A listing of mismatches with their values would be a
listing of his values, which CLAUDE.md §1 keeps out of git. A listing without values
still says what his files hold: a row naming one of his types with a key or field says
his section has that key, and a `match` on a field our rules write by hand gives the
value away. The same goes for commit messages, pull requests and chat.
Decision: the committed report describes the method and gives tallies over the whole
comparison (per verdict, and per verdict an explanation replaced); it names no type,
field or key and states no value. A finding's public view is its verdicts alone
(`Finding.public()`), and a test feeds the renderer findings whose names and values are
sentinels that must not appear. Everything else goes to git-ignored
`generated/fidelity/`: the listing with names, values and sources, and the explanations
that pair a type with a key or field. The committed `tools/fidelity/explained.toml`
holds only families of the format's keys, written as patterns from its public
documentation, with reasons. Commit messages and docs describe a fix by what our rules
or importer now do for every type, never by which of his types needed it. The combat
map's case table names pairs of our actors and nothing else, so it may be committed; a
pass states no value. A case is added to it or taken out of it without a reason that
concerns one of his types, so that the table's history says nothing of his files.
Rejected: a committed per-type listing without values (it states which keys his
sections hold); one report with values kept git-ignored (the PR's reviewer needs the
committed one); rounding, banding or hashing the values, which still give his numbers
away.
Consequences: a reviewer of the PR sees that every finding is matched or explained,
not which; anyone checking a verdict reads the private listing on this Mac. FEATURES.md,
the inventory of every type that PLAN.md asks for, was generated from the rules before this
decision and keeps its column of owner sides, which the milestones' lists of work need; it
states no other key and no value.

## D-131 — The rules diff compares the import with the rules as the engine loads them (2026-12-16, M5)
Context: our rules come from upstream's YAML, ours on top, and the imported values on
top of both, through the engine's inheritance, removals and defaults. A value the import
writes can be lost on the way: a trait key that differs, a removal that reaches through
an inheritance (D-083), a later file that overrides it.
Decision: a utility command of ours, `--effective-rules-json`, loads the ruleset the way
the game does and prints every actor's traits with every field the engine loaded,
defaults included, and every weapon with its warheads under their YAML keys. The diff
runs the importer in-process on the extracted rules and compares each value it writes
with the effective one, after normalising both texts; it also reports the INI types and
weapons without one of ours, the values that didn't convert, and the keys that the
import didn't use or that a section leaves out (D-135). An inheritance the import adds
(`[[flag_inherit]]`) isn't compared: the engine's output has no inheritance, and M5c's
immunity pass reads those flags.
Rejected: merging the YAML in Python, which would have to repeat the engine's
inheritance and defaults and so could agree with itself where the game doesn't;
comparing with the git-ignored `values.yaml` alone, which can't see what the import
skipped.
Consequences: a finding names our actor and our trait's field, so a fix is found where
it is made; the names stay in the private listing (D-130). The command loads the imported
files, so its output is private like them.

## D-132 — The combat checks measure the imported rules and pin nothing (2026-12-16, M5)
Context: the feature maps pin every value their cases count on, each different from the
imported one, so that no case depends on the import. The combat checks exist to measure
the imported values: a duel's time is a function of them.
Decision: the combat map pins no value. Its script logs, for each duel, the tick of the
first hit and of the death; `tools/fidelity` computes the time the INI's formulas give,
privately, and compares; the committed report tallies the outcomes over all the duels
and says whether forty of them pass and take at least one reload, not how many do, which
the game's numbers alone decide (D-130); each duel's pair and numbers stay in the private
listing.
Rejected: pinning values and checking the formula's arithmetic only, which would not
show that the imported numbers reach the game.
Consequences: the combat map's expectations exist only on a Mac with the import. A rules
break (`combat_breaks.py`) shows that a change of damage, of reload or of armour is
caught, once a game of the map itself has passed every duel.
Amended on 20 December 2026 (M5): the formula expects one hit where the weapon's warhead is
a `Parasite` and the target a soldier, since the original kills that one at once, whatever
the damage (ModEnc).

## D-133 — Skirmishes use upstream's maps until M7 imports the original's (2026-12-16, M5)
Context: PLAN.md's M5 asks for a four-player game with every side, and earlier notes
expect "our own" skirmish maps in M5. Importing the original's maps needs a map importer
(terrain, overlays, the civilian buildings FEATURES.md lists as missing), which M7 builds
for the campaign's maps.
Decision: M5's skirmishes, the four-player game among them, play on upstream's maps,
which are GPL and made for OpenRA, and have water for the dominator against a submarine.
The civilian buildings that only the original's maps place stay for M7.
Rejected: a map importer in M5, which would roughly double the milestone for maps the
campaign importer brings anyway.
Consequences: FEATURES.md's civilian structures stay `missing`, their status naming M7
and this decision, and Wenbo's two skirmishes are on upstream's maps.

## D-134 — Aircraft take their turn rate from the game's rules (2026-12-16, M5)
Context: the importer set the INI's ROT on `Mobile` and `Turreted` only. Upstream's aircraft
turn with `Aircraft.TurnSpeed`, so every aircraft kept upstream's hand-tuned turn rate, and
M5's rules diff listed their ROT as unapplied.
Decision: a mapping row sets `Aircraft.TurnSpeed` from ROT with the same conversion, for the
types of AircraftTypes only. Jumpjet infantry and vehicles also fly with an `Aircraft` trait,
but the game gives them a turn rate of their own under another key, so the row leaves them out.
Rejected: keeping upstream's rates, which the faithfulness harness exists to replace; and
applying ROT to every actor with `Aircraft`, which would give a jumpjet its ground turn rate in
the air.
Consequences: aircraft turn as the game's files say. Every test map with aircraft is played
again for this change.

## D-135 — The importer records the keys it uses, and the mapping says what a missing one means (2026-12-19, M5)
Context: the rules diff must account for every key of the game's sections. It first asked
whether a key was one that the mapping names or that the importer reads by name, from a
list kept beside the code. A key on that list counted as read whatever became of it, so
one the importer skipped for want of a trait or a warhead passed without a finding. And a
key that a section leaves out was never compared at all, though our rules may hold a value
there: a template's, or the counterpart's that a Yuri type inherits (D-083).
Decision: the importer records each section and key where it takes it into account
(`ImportSummary.use`), and the diff reports every key of the sections it answers for that
isn't in the record. A mapping row may give a `default`, what the original reads for a
missing key by the format's public documentation, and a `[[removal]]` row names the lists
whose types have its ability unless the flag takes it away; the diff compares our rules
with both, the import merged in, since a type can keep what the import wrote for the one
it inherits. The import itself still writes nothing for a missing key.
Rejected: a test that the list names every key the code reads, which can't say what became
of one; writing the defaults in the import, which would change hundreds of values of
upstream's civilian buildings and helpers at once, where most differences are ours to
choose: M5c decides each with the listing at hand; the defaults in the harness, apart from
the row that converts them.
Consequences: a new kind of row calls `summary.use` where it reads a key, or the diff
reports the key on every type that has it. A row without a default says only that our
rules set something where the game's say nothing.

## D-136 — An engine patch keeps units on a high bridge's deck (2026-12-19, M5)
Context: a high bridge is a movement layer of its own above the ground (the engine's
`ElevatedBridgeLayer`). Since an upstream fix for subcells on slopes (81bcff0, July 2024)
`Mobile.SetPosition`, with which every move ends, takes the place of a subcell from the
ground, whatever layer the cell is on. So a unit crossed a bridge at the deck's height and
dropped to the ground beneath as it stopped: it was drawn under the bridge, and gas or the
psychic dominator's wave on the deck, which reach by height, passed it by. The end of a
leap did the same, and so did a unit that a map or a script sets on the deck. And once units
stand at the deck's height, nothing there would crush or be crushed any more, as the engine's
`IsAtGroundLevel` measures from the ground too.
Upstream's development branch still has the fault (December 2026).
Decision: patch 0050 gives the engine's `Util` a `CenterOfSubCell` that asks the cell's
layer, as `BetweenCells` beside it has done all along, and uses it wherever a unit comes to
rest or is created. `IsAtGroundLevel` takes a layer on which units may rest for the ground.
And the two layers whose cells a map's rules lay out lay them as they are made, no longer as
the world loads, when the map's units may come first. What of ours works by area asks
`Surface` how high a place lies.
Rejected: a mend in the mod. `SetPosition` isn't virtual, and `Mobile` is every unit's; a
trait of ours that lifted units back would do so a tick late and fight the next move. Our
effects alone could tell the deck by the cell's layer, but the unit would still be drawn
under the bridge. Also that a map's units wait until the layers are laid: they would then
come after the resources in our mod's world, which would lie under the map's buildings.
Consequences: the test map `high-bridge` brings units onto a deck in each of these ways and
has them crush there. Only ground cells are anyone's neighbours for the engine, so a unit on
a deck still leaves the bridge to board a transport on it, from beneath, and a transport does
to let its passengers out, which `docs/design/m5-skirmish.md` lists.
The patch is fit for upstream as it is.

## D-137 — An image's voxels are loaded with one kind of normals (2026-12-20, M5)
Context: a voxel stores each normal as an index into one of two games' tables, and each of its
sections names its own. The engine lights all the voxels of an actor by one normals palette.
So a tank whose turret has one kind and whose barrel the other drew one of them black or wrongly
lit, whichever palette its rules named. D-061's lint passed such images over, as no rule could
mend them.
Decision: `UniformVoxelCache`, a world trait of ours, loads the voxels in place of the
engine's `VoxelCache`. Where an image has both kinds, it turns Tiberian Sun's normals into the
nearest of Red Alert 2's, whose table is the finer one (244 directions to 36): none turns by as
much as eight degrees. An image of one kind keeps it. The lint knows the rule, and asks for Red
Alert 2's palette where an image has both.
Rejected: one palette with both tables, as it has 256 entries and they need 280. Turning every
voxel's normals into Red Alert 2's, so that the mod needs one palette: it would change the light
of voxels that have it right. A palette for each voxel: the engine takes one for all that
`RenderVoxels` draws, so each trait that adds a voxel to it would need a copy of ours. An engine
patch: the mod can do without one, since the engine's renderer takes any `IModelCache`.
Consequences: the engine's class is sealed, so ours repeats what it does, and an engine upgrade
has to compare the two.

## D-138 — A voxel's bounds say how large it is drawn (2026-12-20, M5)
Context: each section of a voxel names a scale and its bounds. In the original the bounds decide
how large it is drawn ([ModEnc](https://modenc.renegadeprojects.com/Voxel_bounds): the voxel is
resized to fit their box), and the scale is only what the shifts of its animation are multiplied
by. The engine draws each voxel as large as the scale says, and multiplies the shifts by it once
more. Both come to the same at the usual scale of 1/12; a section of any other was drawn too
large or too small, beside a build-up and a pedestal of the right size.
Decision: `UniformVoxelCache` gives every section the usual scale as it loads it, and multiplies
the shifts of its animation by its own scale over the usual one (`VoxelScale`), so its parts
stay where they belong.
Rejected: `RenderVoxels`' own `Scale` in the rules of each such actor: it is one for all the
voxels of the actor, and nobody would notice the next one that needs it. A patch of the engine,
where the mod can do without one.
Consequences: a section is still drawn as large as its number of voxels, not exactly as its
box. The two differ by less than a voxel where the bounds were made from the model, as the tools
do.

## D-159 — Test games can run without a window, a picture or a wait (2026-12-21, M5)
Context: a test map plays forty milliseconds a tick and draws a frame for each, though nobody
watches, and the Mac plays one game at a time. The games had become what all work waits for.
Decision: `run_test_map.py --headless` starts the game on a platform of our own,
`OpenRA.Platforms.Null`, whose window says it is minimized, so that the engine draws nothing, and
with ticks of a millisecond, in a copy of the mod's manifest that only that game sees. The
simulation counts ticks, so it is the same game with the same verdicts. Two facts of the engine
shape it: a map started from the command line gets the speed called `default`, and Lua turns
seconds into ticks by the speed that the manifest names as `DefaultSpeed`; so the copy shortens
the first and names another, as long as before, as the second. The one wait by the clock that
could change a verdict, 1.5 seconds between a game's last win or loss and its end, is none in the
test maps' shared rules (`docs/design/headless-tests.md`).
Rejected: shorter ticks alone, since the loop still draws a frame a tick in a window; a game speed
in the map's rules, which the start from the command line overrides without a word; an engine
patch, where the platform interface is enough; the dedicated server, which simulates nothing.
Consequences: code that draws isn't run, so a map that a change touches is still played once as it
is before its PR, and whatever measures time or looks at pictures needs the real platforms.

## D-160 — HD art stays in the game's palettes and file formats (2026-12-19, M6)
Context: PLAN.md asks M6 to copy how the engine already loads HD art: RGBA PNG sheets
(`PngSheetLoader`), with `PlayerColorShift` turning every pixel of a hue band to the player's
hue. M6's first version did. Decision: an HD file is its classic file made larger, in the same
format and the same palette. An upscaler that works in colour has each of its pixels brought
back to the nearest entry that stands for the same as the classic pixel's: nothing, shadow,
the player's colour, a colour that changes with the theatre, or a plain one. Why: the engine's
own loaders read such a file and draw it with all that they have for classic art (player
colours, shadows, cloaks, palette effects); one file serves every theatre, whose palettes
differ; and it takes about a quarter of the texture memory for sprites, one byte a pixel instead
of four, and about half for terrain, whose pixels have a byte of depth either way. Rejected:
full colour, which keeps every colour that an upscaler makes, but takes no part in cloaks and
palette effects, needs a file for each theatre's palette and, for the player's colour, a hue
band that no other pixel may use, and takes 1,984 MiB for the sprites at x2 and 7,936 at x4, by
the estimate of M6's first version; a mask texture for the player's colour and shaders of our
own. Consequences: an upscaler's new colours fall back on the palette's. Whether that shows is
for Wenbo to judge, who sees the same pictures both ways beside the comparison sheet.

## D-161 — Upscalers on this Mac: Real-ESRGAN's ncnn build, Scale2x and MetalFX (2026-12-16, M6)
Context: PLAN.md names `realesrgan-ncnn-vulkan` and PyTorch on MPS as candidates, and MetalFX
spatial upscaling at run time. Decision: the prototype compares Real-ESRGAN's ncnn build with
two of its bundled models (`realesrgan-x4plus-anime`, `realesr-animevideov3`), an in-house
Scale2x on palette indices (exact, no new colours, the "crisp pixel art" style), and MetalFX
spatial upscaling of the composed classic frame through `YRMetalFX` and the tool
`yr-metalfx-upscale`, the code the run time would use. The ncnn build is a universal binary
that runs on the GPU through MoltenVK, in the worktree's `build/upscalers/`; nothing needs
`sudo`, and Gatekeeper is left alone. Rejected: PyTorch on MPS, which runs the same networks
for a far larger install and no gain in quality. Consequences: CREDITS lists the tools;
STATUS's Toolchain their versions.

## D-162 — HD art comes in two styles, and a setting chooses (2026-12-19, M6)
Context: the art style is Wenbo's call. He saw the comparison sheet and, beside it, the pairs
in the palette's and in the models' own colours. Decision, his: both of Real-ESRGAN's models.
The natural style has everything from `realesr-animevideov3`. The crisp style has units and
buildings from `realesrgan-x4plus-anime`, on the natural style's ground, since the anime model
draws grass as cracks. The HD setting so has three values: classic, natural and crisp. What
belongs to neither unit, building nor ground (effects, cameos) is the natural style's in both,
so only the crisp style's units and buildings are made a second time. A new installation starts
with natural (his word too, 2026-12-21). Rejected: MetalFX, which
is soft, though it needs neither files nor memory for art; Scale2x, which only rounds the steps
of the classic outline. Consequences: the batch makes about as many files again as there are for
units and buildings, and takes as much room on the disk for them. In memory there is one
style at a time, so D-160's figures stand.

## D-163 — The world is drawn with several texels for each of its pixels (2026-12-20, M6)
Context: the engine draws the world into a buffer of one texel for each pixel of the world and
stretches that over the window. Artwork of twice the size, drawn at half its scale, so loses its
detail again. Decision: engine patch 0060 gives the renderer a scale for that buffer, a power of
two that a mod asks for. A trait of ours asks for it while HD art is chosen. Why not in the mod:
the buffer, its scissors and the way that it is stretched are private to the renderer. The voxels
go into textures of their own, and the patch draws them larger too, so vehicles gain detail
without any file. The patch also adds the setting's field, since a mod can't add to the settings'
sections. Rejected: a larger tile size for the mod, which would change every offset, margin and
zoom limit with the setting; a window-sized buffer, whose texels wouldn't be whole parts of a
pixel, so that sprites would shimmer as the camera moves. Consequences: the buffer takes four
times the memory and the fill at x2. Where it would grow past the largest texture, the world is
drawn with half the texels, down to one. With classic art nothing changes. The game is offered x2:
the whole of it then takes 1.6 GiB of the graphics memory, and 5.2 at x4 (measured with Metal).

## D-164 — A sprite keeps its scale, and a sequence says how fine its files are (2026-12-20, M6)
Context: a sprite of the engine's has a scale, but three places drop it when they make one sprite
from another, and a sequence's bounds count texels as pixels of the world. An HD sprite so would
be drawn too large, or be found by the mouse far outside its picture. Decision: engine patch 0061
keeps the scale there, and lets a sequence class and a terrain class say how many texels a file
has for each pixel of the world. The engine divides sizes, offsets, depths and bounds by it.
Rejected: a sequence's own `Scale` field, which cameos, bridges, placement previews, parachutes and
pips ignore; and classes of ours in place of the engine's, which would copy several hundred lines
of its loading for a few that differ. Consequences: a mod's subclass is short, and a classic file
may stand beside a larger one.

## D-165 — The palettes that a file is drawn in come from the rules (2026-12-20, M6)
Context: an upscaler has to know every palette that a file is drawn in (D-160). The sequences
don't say it: the traits, projectiles and warheads that draw them do. M6's plan was a small
committed table. Decision: a utility command of the mod reads it from the loaded rules, by the
marks that the engine puts on fields that name a sequence or a palette, and lists each use of
each file. Why: the table would repeat what the rules already say and go wrong silently with the
next change to them, and it would have to be written for every actor. Rejected: the table; and the
unit palette for everything, which would mix up the entries of effects and cameos. Consequences:
the mod has to be built and its data imported before the batch runs. A file that nothing draws in
a palette from the game's files stays classic, and the tool says how many those are.

## D-166 — An HD file whose colours drift is drawn with Scale2x (2026-12-22, M6)
Context: a model can turn a pattern finer than it can follow into another one, in other colours:
the desert pyramid's fine brown stripes become black and yellow bands. Measured over every file,
some of the natural style's files drift visibly from their classic ones, and more of the crisp
style's (task 117). Decision: Wenbo's pick of three ways put to him, on 22 December. Installing
measures each file against its classic one (`drift.py`: the earth mover's distance between the
spreads of their colours in OkLab, on each axis) and installs Scale2x's file instead where it
lies farther off than its model's limit: 0.07 for natural, 0.09 for crisp. Why: Scale2x only
repeats the classic entries, so its colours can't drift, and its file has the HD size, which a
tileset needs in every file. The limits sit where the files on sheets from either side of them
began to look wrong, at x2. Rejected: keeping such files classic, which takes their whole tileset
back; another model for them, hours of the GPU for each try with no sign that it would follow such
patterns; for the crisp style, leaving the file out so that the game draws the natural model's, a
softer file among the crisp ones where Wenbo's pick covers both styles; averages of the colours,
which miss the pyramid; and a check in each job, which would have made every file again.
Consequences: installing reads and measures every made file; another limit needs no new run; the
models' own files stay in `generated/hd/`; a frame that only something the art listing doesn't see
draws, such as a mission's animation, is made but not measured.

## D-167 — A high bridge's pieces are known by their radar colour (2026-12-22, M6)
Context: the art listing marks what meets its neighbours edge to edge by the traits of walls, gates
and bridges, so that the batch keeps its outline (D-165). A high bridge's pieces have none of them:
upstream's template for them, `^ElevatedBridgePlaceholder`, shares its name with the map world's
trait that marks the deck's cells, which was on the list but draws nothing. So the batch made the
pieces with soft edges, unlike a low bridge's (task 127, found by M6e's fourth review). Decision: an
actor whose radar colour is the bridge's terrain (`RadarColorFromTerrain` with `Terrain: Bridge`) is
a piece of a bridge, and joined; the world's trait is off the list. Why: the listing reads what the
game's own rules say of an actor, and upstream's say it of a low bridge's ramps and a high bridge's
pieces alike; every high bridge, on upstream's maps and in the missions (`ImportMissionCommand`), is
made of the same four pieces. Rejected: a trait that marks the pieces for the listing alone, which
would put into the game's rules what only the art batch reads; and the importer's table of the
pieces' names, which would make the listing follow one importer where the rules say it of every
map's bridges. Consequences: the listing depends on upstream keeping that colour on the pieces, so a
lint (`CheckHighBridgePieces`) fails the YAML check when a piece that the mission importer places
loses it, or is gone, rather than let it go back to soft edges unnoticed. An actor whose radar
colour is the bridge's but that doesn't meet its neighbours would keep its classic outline; none
does. Hard edges keep a piece's outline, not the colours of its edges, as each piece is upscaled on
its own: on the test map, the lines where pieces meet are fainter in most places, not gone, and the
deck's sides step as classic's do, which shows little at the game's size (task 128; amended
by D-168: a piece is upscaled among copies of itself, and no line shows where pieces meet).

## D-168 — A high bridge's piece is upscaled among copies of itself (2026-12-22, M6)
Context: the batch upscales each frame on its own, so where two of a high bridge's pieces meet, each
one's edge gets colours bled from its own pixels, not its neighbour's, and a faint line crosses the
deck in HD; hard edges keep the outline, not those colours (D-167). Decision: each frame that a deck
repeats from cell to cell goes through the upscaler a second time, among copies of itself laid as
the engine lays a deck, each a cell on and drawn over the one before: at least two on either side,
and as far out as a copy still draws on or beside the frame. Where the frame shows in that picture,
it takes its pixels; where a later piece covers it, it keeps its own. The art listing gives each
piece's frames the step to the next piece: a cell on along the way that the importer's table gives
the piece's deck, as an isometric map grid draws it (`ArtPalettes.DeckSteps`). Only that grid gives
steps: no mod of ours has a rectangular one, which would draw a deck along x in no set order. The
table moves to `HighBridgeDecks`, which the importer, the lint and the listing share. Why: a trial
on the test map's pieces measured each way against the deck upscaled whole. Among its copies, a
piece meets its neighbours as in the whole deck's picture; upscaled alone, with a wider rim of bled
colours, or drawn over its copies, it doesn't. Taking every pixel from the deck's picture got the
joins right, but drew the covered part of the front piece wrong, as the copies show a later piece
there. The rules don't say which way a piece's deck leads, since upstream's maps give that in the
world's trait of each deck, so the listing takes it from the table that places the pieces, which a
test holds to upstream's names. Rejected: telling a deck's way from the art, which would guess what
the table knows; a trait in the rules for it, which, like the one that D-167 rejected, would put
into the game's rules what only the batch reads; and whole decks upscaled from the maps, as the HD
files hold pieces, which the maps lay in decks of any length. Consequences: only the pieces' files
are made again, as a file that no deck repeats keeps its recipe; a listing whose decks lead away
from one frame two ways is refused. A piece is one file wherever it lies on a deck, so a deck's ends
can't match the whole deck's picture: inside the last pieces, where a later one would cover them,
their own pixels meet those taken from their deck, and the first piece's back edge is upscaled as if
the deck went on. On the high-bridge test map, which now lays a deck of each piece, neither shows in
game, nor does any line where pieces meet. The crisp style makes only bodies, so it draws the
natural pieces.

## D-169 — A low bridge lies a pixel and a half above the ground (2026-12-22, M6)
Context: upstream lays a low bridge's pieces and ramps flat on the ground (`ZRamp: 1`) and lifts
them half a pixel above it (the `Offset` of `^bridge`), so that they win the depth test against the
ground beneath. The ground's depth comes from its tiles' depth images, which step once a row of the
world and are enlarged pixel for pixel in HD, while the world buffer has two rows to each of the
world's (D-163). A piece's depth slopes evenly across those two, so on the upper one it lay a
quarter of a pixel further back than in classic and lost the test: the ground showed through every
other row of both kinds of low bridge, ramps included (task 129). Decision: yr's sequence defaults
lift every image of `^bridge` a pixel more, to a pixel and a half. Why: on one recording of the new
low-bridges test map, classic draws the bridges and every unit as before, tanks facing eight ways
included, and natural and crisp draw both decks and their ramps whole, with the units on them drawn
whole over them and the tanks' shadows on them. A lift of one pixel drew the decks whole too, but
leaves under half a pixel to spare on the upper rows, since half a pixel less lost there; a pixel
and a half leaves at least half, since one won. Rejected: no slope (`ZRamp: 0`), which stands the
pieces up, so that each drew over the next in teeth; the same lift on each of the sixteen images
that inherit `^bridge`, which the template already shares; half steps in the HD tiles' depth images,
which hold whole pixels of the world; an engine patch, for one kind of actor that a line of YAML
mends; and a lift of two, which draws the bridges no better and would reach the height of ore, two
pixels up, so that a ramp hid the ore on its cells. Consequences: only the images that inherit
`^bridge` change, and all of them are a low bridge's; high bridges and walls set their own depth. In
classic too, a scorch or crater on a ramp's cells, which keep their own ground, lay over the ramp,
since the smudge layers draw a pixel up before any actor; it now lies under it, and shows only where
the ramp leaves the ground bare. A fallen piece's cells keep their own ground too, under a wreck
that the template lifts as well, while a standing deck's become bridge ground, which takes no
smudges. A test holds every piece to the lift, should upstream rename the template or give a piece
an offset of its own. Where two pieces of a concrete low bridge meet, its centre lines still jog in
HD, and in the natural style a faint light line shows where two of `cakrmw`'s meet: each piece is
upscaled on its own, as a high bridge's were before D-168 (known gaps).

## D-240 — A script of ours has the packaged game draw with Metal (2026-12-19, M11)
Context: the engine picks its renderer before it loads a mod, and draws with OpenGL unless
`Game.Platform=Metal` is among its arguments (D-025). The dev app's launcher is a script of
ours and adds that. The packaged app starts through the engine's launcher, which passes the
mod and the player's arguments only: the game would draw with OpenGL, and nothing would say so.
Decision: the launcher starts the game's host by the name `apphost-arm64`. In the app that is
`platform/macos/start-game.sh`, which adds the argument and then becomes the host, named
`game-host` there. Its argument goes before the launcher's. The game keeps the last value of a
key, so the player can still ask for OpenGL.
Rejected: an engine patch that has the launcher pass arguments named in `Info.plist`, since the
script needs no change to the engine. A script as the app's main program, as the dev app has:
the game restarts itself from its settings through the launcher's own path, which is past such
a script. A launcher of our own would repeat the engine's, crash prompt and all; another
default in the engine's settings isn't upstreamable (D-025).
Consequences: a restart from the settings is a new start, so it draws with Metal again after a
start that asked for OpenGL. An engine update that renames the host breaks the start; the tests
start the script through the engine's launcher.

## D-241 — The content installer looks in folders and installs files whole (2026-12-19, M11)
Context: the plan has the first start point to `install_content.py` or open a folder picker.
The tool lies in this checkout, which the app must do without. The engine has an installer of
its own, but it looks in the Windows registry, at Steam's and GOG's records, and on discs, and
none of them lead to Wenbo's copy. It also takes every file that is there for installed and
gives a file its name before its contents, so a power cut in the middle of an archive would
leave one that no later start repairs.
Decision: `yr-content` names two classes of `OpenRA.Mods.YR` that the engine's installer looks
up by their keys. `GameFolderSourceResolver` gives it folders to look in, the first from an
environment variable: `~/Games/RA2`, where our tools look as well, and `/Users/Shared/Games/RA2`
for a second account. The prompt names both. `CopyWholeSourceAction` lets the engine's own
action copy each file into a folder beside its place and then moves it there. The engine's
installer does the rest: it tells the release by its files' hashes, and shows the progress.
Rejected: a picker, which needs a native panel and a button in screens that belong to the
engine, for a folder that is chosen once; the registry source that `yr-content` had, which
finds nothing on a Mac; telling the player to delete a broken archive by hand.
Consequences: `yr-content` loads our assembly. `install_content.py` reads the same file, so it
counts `CopyWhole` as copying. It doesn't read where a source says to look.

## D-242 — A script of our own packages the macOS app (2026-12-19, M11)
Context: the plan has the Mod SDK's `packaging/macos/buildpackage.sh` build the app. It builds
for Intel and for Mono as well, which takes `msbuild`, and puts the app in a disk image that
the Finder lays out. Given credentials it makes a keychain and calls `sudo`. It carries on when
our solution fails to build, and it doesn't know the Metal renderer.
Decision: `platform/macos/package-app.sh` builds the one app we need, for Apple silicon. It
uses the engine's packaging functions, `Info.plist` template, launcher and host, and the values
in `mod.config`. The SDK's script stays as upstream has it.
Rejected: changing the SDK's script, most of which we would switch off, and which every merge
from upstream would bring back.
Consequences: what upstream changes in its script doesn't reach us. A change to the engine's
functions or launcher does, with the engine.

## D-243 — The macOS host returns the game's exit code (2026-12-19, M11)
Context: after a fatal error the game writes a log and ends with a code other than 0. The
engine's launcher for the Mac then tells the player and offers to open the logs, as the one for
Windows does. But the host between the two, `apphost.c`, drops what `hostfxr_run_app` returns,
which is the game's code, and ends with the result of `hostfxr_close`, which is 0. So the app
closed without a word.
Decision: engine patch 0110 has the host keep the game's code and return it. The packaging
script compiles the engine's source, so the app gets it with the next build.
Rejected: putting it right in our start script (D-240). It becomes the host, and if it waited
for the host instead, it would get the same 0. It could only guess from new files in the log
folder, which the development build shares. A host of our own would repeat the engine's for the
sake of two lines.
Consequences: the patch can go once upstream's host returns the code. Upstream's `utility.m`
drops it in the same way, but our app doesn't hold that program.

## D-244 — Radiation's tint shows at every level (2026-12-23, M5)
Context: D-157's tint ran from an alpha of 4 at the least radiation to 64 at the most, placeholders that
M5j-3 left for Wenbo to judge, as at a low level the tint couldn't be told from grass. On 23 December he left
it to Claude.
Decision: `Darkest` 48 and `Brightest` 144, the defaults of `RadiationLayerInfo`: in pictures of the test
map `radiation`, the least radiation still shows on grass, and the ground still shows through the most.
Rejected: the original's light, which the engine's `TerrainLighting` could draw as it draws the lamps'
imported light, but a light for each site that fades with it is a feature of its own, not a brightness to
pick, and stays a gap (radiation.md); upstream's RA2 mod's own 32 and 128, which its YAML sets: in the same
pictures its least radiation shows on grass, but faintly, where a site should read at a glance for as long as
it harms, the more so on a phone's small screen; a tint that hides the ground at its most, and with it what
stands there.
Consequences: only the look changes, and the tint shows a site for as long as it harms.

## D-245 — The game keeps its default speed (2026-12-23, M5)
Context: D-153 made a tick one frame of the original and left the pace in seconds, the game speeds of
`mod.yaml`, to Wenbo; on 23 December he left it to Claude. His files don't tie the original's speed settings
to frames a second, and EA's Red Alert code, which D-153 reads for movement, wasn't searched for it.
Decision: `DefaultSpeed` stays `default`, a tick each 40 ms; the lobby offers the others.
Rejected: a faster default to make up for units that move at about two thirds of their old pace (D-153),
which would rest on no source for the original's rate.
Consequences: whether the pace feels right is for Wenbo's own games at M11's final check; another default
is one line of `mod.yaml`.

## D-246 — Cheats are the engine's developer mode, renamed, with three of ours (2026-12-24, M11c)
Context: Wenbo asked for cheats on 24 December. The engine's developer mode has most of what a player would
want: instant building, every type, building anywhere, unlimited power, instant charge, no visibility checks,
cash, and the map explored, in the game menu's Debug tab and in chat commands. It has no way to keep the
player's forces from harm or to win a mission, and its level-up cheat has only a chat command.
Decision: the tab and the lobby's checkbox are called Cheats, and three cheats join the engine's
(`design/cheats.md`). God mode is a damage modifier on the player, which the engine's `Health` already takes
from each unit's owner, owner changes included; a chrono legionnaire's beam, which harms without damage, asks
the owner's god mode in `Erasable`. Promote selected is a button for the engine's `DevLevelUp`. Win mission
ends a mission won, through `MissionGoals.End`. Their orders work only where the engine's do. Our copy of
ra2's panel fits them into the game menu, and the message that names the tab is restated whole. A skirmish
starts with the lobby's checkbox unticked, as in OpenRA's finished mods, though ra2 ticks it, and shows the
cheats once it is ticked. The mission browser would show a visible checkbox as a whole panel of options, so a
mission keeps it hidden and ticked, and every mission shows the cheats.
Rejected: typed cheat codes, which the chat commands already are; an actor trait on every unit for god mode;
an invulnerability condition like the iron curtain's; god mode that also stops crushing and takeovers; a cheat
that wins a skirmish; the cheats ticked by default in a skirmish; a visible checkbox in missions, which would
change how the mission browser looks.
Consequences: god mode doesn't stop what kills without harm, such as a crush, a script's kill or a vehicle
dropped where it can't stand, nor a takeover. Promote selected isn't announced in the chat, as the engine's
level-up isn't. The engine's chat commands and its drawings for developers stay as they were. A mission shows
the sidebar's button and the Cheats tab whether or not the player wants them.
Amended on 24 December 2026 (M11d), which reverses the Decision's sentence on a skirmish and the Rejected item on
ticking the checkbox by default: every game has the cheats. Told that a skirmish needed the checkbox ticked first,
Wenbo answered "Cheat should be avaliable in game as well". `player.yaml` ticks the checkbox, hides it as a mission
did, and locks it: the engine's skirmish lobby brings back each unlocked option as the account's last lobby left it
(`SkirmishLogic`), so a checkbox only ticked by default stayed unticked on an account that had played a skirmish
without it, as his second MacBook's had. `campaign.yaml` inherits it. A game with more humans has the cheats too,
and no game is played without them. `cheats-tab-skirmish` leaves the checkbox to the rules, so its drawn run checks
them; a test map opens no lobby, so the lock alone keeps a saved one from unticking it.

## D-247 — Test maps click the game's interface for a drawn run (2026-12-24, M11c)
Context: M11c's acceptance asks for a drawn run that shows the Cheats tab in a skirmish and in a mission. Its
clicks were to be made by hand or through the desktop app's computer use. Both need Wenbo at the Mac, and the
Mac's screen was locked all day. On 24 December he asked for these tests to be automated, as he doesn't want to
play them himself.
Decision: a world trait for test maps, `InterfaceSteps`, clicks buttons and checkboxes by their widget ids,
requires a widget to be hidden or a button to be greyed out, waits, and saves the frame the game last drew, from
a world tick on and on the clock, so that its steps go on while the game menu stands the game still. They run
unsynced, as a player's clicks do, and change the world only through the orders they issue. Test maps
`cheats-tab` and `cheats-tab-skirmish` use it, and their scripts check what the clicks did
(`design/cheats.md`, "The drawn run").
Rejected: clicks posted from outside the game, which need a grant or Accessibility access and an unlocked
screen; a Lua global that clicks, as a script stops with the world's ticks and a global would reach every
mission; pictures of the window, which a locked screen doesn't give.
Consequences: a widget id that a test map names has to stay the same, or the map stops with an error that names
the step; a step that requires a widget to be hidden also requires it to exist. The steps need a window that is
drawn and stop the game without one: the engine draws no frame while its window is hidden, minimised or covered,
nor without a window, where the steps' waits, on the clock, would also outlast cases timed in the world's ticks. A
picture step waits until its file appears, which the engine fills in the same call, milliseconds before a run can
end.

## D-248 — The app's final check runs by itself (2026-12-24, M11b)
Context: D-227 moved Wenbo's two skirmishes, and the issues from his notes, to M11's final check, beside his
trial of the app in a second Mac account. On 24 December he asked for both to run without him: "Can you automate
these tests? I don't want to play myself", and then "can you automate the M11 yourself".
Decision: the app in `/Applications` plays test maps by itself through `run_test_map.py --app`, as a new account
would: from a fresh home folder that holds the map and only the content that the app's installer installs, with
no settings and none of this account's tools, from the root folder (`design/mac-app.md`, "Playing test maps in
the app"). His copy of the game passes the installer's check, and the files it would copy are the ones that this
account's content holds, so the content is the installer's own. Four AIs play `four-sides` to its end and
`skirmish` for twenty minutes with the HD art, and the Cheats tab's maps click through the tab. The games take
their own pictures (D-247), which go to Wenbo, not into git.
Rejected: a real second account, which needs an administrator's password and a change to the system's users;
clicking through the game from outside it, which needs his grant for each app and his screen while it runs;
keeping the play-test for him, which he declined.
Consequences: nobody judges whether the game feels like Yuri's Revenge: the AI games show that it plays to the
end without an error, and the pictures show how it looks. The installer's buttons were clicked in M11a's
rehearsal, with stand-ins for the archives, and not with his. Whatever he notes when he plays becomes an issue,
as before.

## D-249 — A disk image installs the game on his other Macs (2026-12-24, M11d)
Context: on 24 December Wenbo asked that the Mac version "should be able to distributed and install on any mac
though dmg". Asked who it was for, he chose his own Macs, and he chose that it carry the game's files, the
classic archives and the HD art. The app is ad hoc signed, needs Apple silicon and macOS 15, and reads both
from the content folder of the account that plays, which M11a's installer fills from a copy of the game.
Decision: `platform/macos/make-dmg.sh` makes a compressed disk image of the app, a link to Applications, the
account's `yr` and `yr-hd` content as `Game Files`, an `Install Game Files` script and a read-me
(`design/mac-app.md`, "The disk image for his other Macs"). The script copies the game's files into the
content folder of the account that opens it: a copy that differs is kept under a dated name, one that matches
is left as it is, and nothing is touched while the game runs or another run is at work. The maker checks the
app's signature before it copies it and the image's copy after, in a folder of its own beside the image's
place, which also holds the stage with its copy of the game's files, so that those never sit in the system's
temporary folder. It gives the image its name only once it has passed, so that no failed, stopped or cut-off run
leaves an image there. The image is HFS+, not hdiutil's default APFS, whose features a read-only image has no use for;
HFS+ is what the trial on his second MacBook passed with. Images are made on a Mac whose disk images work and
are copied as files. Each holds files from his copy of the game, so none goes into git (the pre-commit hook
refuses `*.dmg`) or online.
Rejected: an image for any Mac, which would need the importers to run there on the player's own copy of the
game, a Developer ID with notarization and an Intel build, and which the rules on game data forbid anyway;
taking the quarantine flag away in the installer, which would go around Gatekeeper; a package installer,
which asks for an administrator's password for what a copy does.
Consequences: on a Mac that gets the image by AirDrop or a download, Gatekeeper asks once for "Open Anyway"
in Privacy & Security, since the app isn't notarized. The image is made again after each change to the app
or to the game's files. On the second MacBook's macOS, 27.3, hdiutil's `create`, `attach` and `detach` warn that
they are deprecated in favour of `diskutil image`. They still make and check the image, so the maker keeps them
until they stop, and lets their warnings through with the rest of hdiutil's messages.

## D-262 — A Mac's window takes text only for the widget that has the keyboard's focus (2026-12-24, M11d)
Context: on 24 December Wenbo sent a video of the game flickering on his second MacBook. The picture was steady;
the pointer switched between the game's and the system's several times a second. That Mac's system log showed
macOS making the game and another app the front app in turn, about seven times a second, and each time the game
came to the front macOS brought up its input method's UI at the top-left corner of the game's window, where SDL
placed its text caret. SDL 2 takes text from the start of its video on a desktop, so the game had been a text
editor from its first frame, with its caret at that corner; the engine never asks for text itself. On that Mac
the corner of the display that shows the game touches another display, the one whose app took the front in turn.
A trial there with the pointer held over the game brought the swapping back with the game as it was; earlier ones
with the pointer elsewhere, and one on this Mac, didn't. Which part of macOS turns the UI into a loop is unproven;
each swap began with it.
Decision: on a Mac the Metal platform stops SDL's text before it makes the window, in `SetWindowAttributes`, and
a wrapper of the engine's window (`DesktopWindow`, `design/mac-app.md`, "Text input") takes text only while the
window has the keyboard and a showing widget has its focus, a text field or the hotkey entry while it waits for a
key, for that widget's bounds (`FocusedFieldText`). It starts SDL's text and then sets its place, since SDL keeps
the place on a text editor that it makes only as text starts. While the window is away it takes none: SDL would
start any text that it was taking anew as the window takes the keyboard back, with its caret at the corner until
the frame's end. A window that loses the keyboard and takes it back within one frame's input, and a new UI scale,
have the text started again with the field's place: the window watches SDL's focus events as SDL queues them. It
shares a base class with the iPhone's and iPad's window, `SdlWindowWrapper`, which passes the rest through to the
engine's, and both halves are gated on the same test, a Mac.
Rejected: turning Game Mode off: the logs showed it pausing once the swapping began, not causing it; an SDL hint,
since SDL 2 has none for the text it takes at the start; replacing SDL's text editor through the Objective-C
runtime, which would patch SDL's internals; keeping SDL's text on and only placing its caret after each
activation, which would still bring up macOS's input UI whenever the game became key, and let an input method
catch letter hotkeys in a battle; the iPad's rule of taking text only for a field that was pressed, which would
leave the lobby's chat field, which takes the focus by itself, unable to take what is typed.
Consequences: screens where no widget has the keyboard's focus take no text, so macOS brings up no input UI
there: most menus, and the battle while its chat is closed; the trial on the second MacBook saw neither the UI nor
a swap with the fix from the game's launch on. The lobby, a skirmish's as well as a server's, takes text from the
moment its chat field has the focus, which it gets as the lobby opens, with SDL's caret on that field, and so do a
dialog that gives a field the focus as it opens and the battle's chat.
A key typed in the same frame as the one that gives a field the focus reaches the game as a key press only. The
OpenGL fallback takes text from the start, as upstream does.

## D-263 — Airships keep no distance from other aircraft (2026-12-24, M11e)
Context: Wenbo's play-test of 24 December showed airships sent together at one target stopping short of it and
turning in place. The engine keeps aircraft that cruise at one height apart: each tick, after its activity, it
moves an aircraft away from every repulsable aircraft at its height within `IdealSeparation`, 1c682 by default, at
its full speed (`Aircraft.Repulse`). Upstream's airship bomb reaches only a quarter of a cell, so its neighbours'
push undid each step an airship took towards the target: only the one nearest the target bombed it, while the rest
hovered out of reach, sliding and turning. The original's airships overlap freely over a target.
Decision: the airship isn't repulsable (`Repulsable: false` in `rules/aircraft.yaml`), as the spy plane isn't: no
aircraft pushes it, and it pushes none. The test map `airship-crowd` sends eight at one target: on `main` seven of
them never bombed it in a minute and a half; with the change each bombs it, none moves while bombing, and all
hover where they are once it is gone.
Rejected: a smaller `IdealSeparation` with a slower `RepulsionSpeed`, which would still push an airship out of a
reach that short, so that it jitters at its edge; an engine patch that stops the push while an aircraft aims at
its target, which would reach every mod's aircraft, where the airship alone needs it.
Consequences: airships stack over a target, as the original's do, their bodies overlapping. Other aircraft keep
the engine's separation; the disc keeps a quarter of a cell.

## D-264 — The shadow of a model in the air falls straight below it (2026-12-24, M11e)
Context: Wenbo's play-test showed airships with their shadows far below them and to their right. The engine moves
the shadow of a voxel model down the screen by the model's height above the ground and across by -v.z / v.y of
the light's direction in the camera's space (`ModelRenderable.Render`). With the light of the Red Alert 2 mods
that is about four fifths of the height to the right, and no light gives that projection: a light straight
overhead would leave a shadow to one side all the same. A model on the ground, whose height is nought, isn't moved.
Decision: engine patch 0123 moves the shadow straight down by the height, as the original draws an aircraft's. The
debug outline of the shadow follows it, and measures the height by the grid's scale, where it took a cell for
1024. The render-parity map's last capture stages an airship alone, two that overlap, eight on top of one
another and two tanks, and both renderers draw it alike.
Rejected: another light in the YAML, which would relight every voxel model and keep the formula; a separate light
straight overhead for shadows, which would give tanks top-down footprints too, a change of look that is Wenbo's
to judge.
Consequences: aircraft cast their shadows under them; ground models look as before. Shadows that overlap still
darken each other, as each one darkens what is below it: eight airships on top of one another cast a shadow
close to black.

## D-265 — A model's sprite and its shadow's share a sheet (2026-12-24, M11e)
Context: with a dozen voxel models on the screen a dark box covered the first airship drawn, and a unit lost its
shadow. The model renderer allocates a model's sprite and then its shadow's from the frame's sheets, and renders
both while the sheet of the sprite is bound. When the shadow's sprite started a new sheet, the shadow was drawn
into the old one at the place that it has in the new one: over the models drawn first there. At a Retina
display's scale a dozen airships fill a sheet of the default size, so the play-test's airship groups met it.
Decision: engine patch 0124 gives the sprite a place beside its shadow when the shadow starts a new sheet. The
render-parity map's last capture, eleven airships and two tanks, showed the box before the patch and shows none
with it.
Rejected: rendering each pass while its own sheet is bound, which would bind a sheet twice in a frame, where
binding a sheet clears it; a larger sheet, which only moves the number of models that meets it.
Consequences: the old sheet keeps an unused place for the sprite until the frame ends.

## D-266 — A trackpad's swipe moves the map by its distance, and a pinch zooms it (2026-12-25, M11e)
Context: Wenbo's play-test found the Mac version hard to use with a trackpad. SDL 2 hands a trackpad's scroll to
the engine as mouse-wheel steps, which the game's view zooms by, and drops the pinch, so a swipe zoomed the map,
nothing moved it but its edges and the keys, and nothing pinched. It also registers `AppleMomentumScrollSupported`
off as it starts, by which AppKit drops the glide after a flick for the whole app.
Decision: a local NSEvent monitor in the Metal library stops a trackpad's precise scrolls and pinches as AppKit
dispatches them, before SDL sees them (`design/trackpad.md`); the Mac window turns them into the engine's input: a
scroll carries its distance in the new `MouseInput.ScrollDistance` (engine patch 0125) and the wheel steps it has
made for lists, a pinch gives wheel steps with the zoom modifier held. The mod's in-game view moves by the
distance times the UI's scale, as the engine converts the UI's units to the window's points, keeping parts of a
pixel for the next move. Before SDL starts, the Metal platform sets the glide's default on in the argument domain,
which comes before SDL's registration, whenever that comes, and is never written to disk; AppKit reads the default
once, as the first scroll comes, which may be while SDL makes the window. A mouse wheel still zooms as before, a
smooth-scrolling one too, whose scrolls come without phases and go on to SDL. The feel defaults, swipe to move,
pinch to zoom, the system's scroll direction and AppKit's glide, are flagged for Wenbo to judge.
Rejected: SDL's fractional wheel values, which come without phases, glide or pinch and can't tell a trackpad from
a smooth wheel; a made-up middle-button drag, which the engine's default joystick scrolling turns into a speed;
wheel steps alone, which drop the distance between steps; moving the engine's own view by the distance, which
would grow the patch; for the glide, registering the default on, which loses whenever SDL registers later, the
app's own domain, which is written to disk and outlives the game, a launch argument, which depends on how the game
is started, and setting it as the monitor starts, after SDL's switch to the full screen has run AppKit's queue.
Consequences: the map editor's view still zooms on a swipe, on through the glide; the engine's middle-button drag,
which hands the view the UI's units as they are, moves the map less far than the pointer at a UI scale above one,
where a swipe follows the fingers; the monitor works on the main thread only, which is the game's on a Mac; since
the argument domain also comes before the app's and the global domain, neither `defaults write` nor a launch
argument can turn the glide off in the game, which only a setting of its own could; and should Metal fail after
that call, the OpenGL window that the engine falls back to keeps the glide without the monitor, so that a flick
zooms on through it, as in the editor.

## D-139 — A garrisoned building lets its soldiers in itself (2026-12-20, M5)
Context: the original's soldiers walk into civilian buildings, which become theirs, fire from
them in turn, and leave them neutral again. The engine boards passengers only into allied
transports, loses its target when a building changes hands, gives passengers to a transport's
new owner, puts them all on one cell when it is destroyed, and fires them all at once.
Decision: traits of ours (`Garrisonable`, `Garrisoner`, `AttackFromGarrison`,
`design/civilian-garrisons.md`) on the engine's `Cargo`, for civilian buildings and the battle
bunker alike, which this frees from upstream's guessed ports. The rules import decides which
buildings take soldiers, so upstream's own civilian garrison gives way to it. An occupied
building is a target of the type `Defense`, so that units fire at it by themselves. Rejected:
patches to the engine's `Cargo` and `Enter`, which every transport uses. Consequences: a
mission script puts soldiers into such a building with `Garrison`, never `EnterTransport`.

## D-140 — A weapon refuses the armors that it can't harm (2026-12-20, M5)
Context: the original aims no weapon at an armor to which its warhead's `Verses` gives 0 %,
and the unit takes its second weapon there. The engine picks weapons by target types alone,
so ours fired for nothing, and the brute, who has two blows, punched what only his smash
harms.
Decision: a trait of ours, `TargetableByArmor`, adds a target type named after each actor's
armor, and the import writes the armors at 0 % into each weapon's `InvalidTargets`
(`design/weapons-by-armor.md`). The brute gets his second blow, and no longer fights from
inside an open-topped carrier, as in the original (this changes D-092). Rejected: an engine
patch that asks the warheads whenever a weapon is aimed; target types by hand, which would
copy the game's files into ours. Consequences: a map or a mod rule that changes a weapon's
`Versus` must see to its `InvalidTargets` as well, and every actor with armor needs the
trait, which a lint checks.

## D-141 — Tech buildings mend from afar, and a secret lab lifts one item's requirements (2026-12-21, M5)
Context: the original's machine shop and hospitals mend their holder's units wherever they are,
and each building held adds to it. A secret lab holds one item drawn at random when the map
loads, which its holder may build whatever it otherwise asks for. The engine can grant a
condition while a prerequisite is there, but not once for each building, and its tech tree
can't say "or".
Decision: three traits of ours (`design/tech-buildings.md`). `ProvidesMending` marks the
buildings, `ReceivesMending` the actors they mend, and `UnlocksSecret` puts its item back into
its holder's tech tree with nothing to ask for, by the tree's own public methods. The import
writes the numbers, whom a paradrop drops, and what a lab may hold. Upstream's hospital, to
which hurt soldiers walk, gives way. Rejected: a second actor for each item a lab may hold,
which would list the game's own choice in our rules and split what the item is known by.
Consequences: upstream's order that sends a soldier to a hospital is gone.

## D-142 — Voices and sounds come from an import of their own (2026-12-21, M5)
Context: upstream's units speak with voice sets written by hand, and those that Yuri's Revenge
added borrowed another unit's. The game's rules name each type's sounds, its sound list names
each sound's files, and the announcer's files differ by side in their first letters.
Decision: `sounds_from_ini.py` writes a voice set for every type whose actor speaks, each
weapon's report, and the sounds that the rules name once for all, from a table that lists which
key goes to which phrase or trait (`tools/import/sounds.toml`). The announcements are written by
hand, as they are a relation between our traits and the game's events
([announcements.md](design/announcements.md)). The Yuri side's announcer is a prefix.
Rejected: more tables in the rules import, whose index and outputs are others.
Consequences: a sound's volume, range and priority stay the engine's, which has no fields for
them in a voice set.

## D-143 — One bot in three difficulties, and modules of ours for the Yuri side (2026-12-21, M5)
Context: upstream has one bot. It knew no tech building, fired two of the powers, and could count
neither a slave miner, which is two actors in turn, nor use a grinder.
Decision: three bots share one set of lists. The easy one's production is slower and the brutal
one's ore worth more. The engine's modules take tech buildings and aim every power that takes one
cell, a lint checks the names of the powers' orders, and two modules of ours keep the number of
slave miners and send taken units to the grinder ([bots.md](design/bots.md)).
Rejected: a set of modules for each difficulty, which would repeat the long lists.
Consequences: the bot between the easy and the brutal keeps upstream's type, `test`, which maps
name. The chronosphere and the force shield stay unused by bots.

## D-144 — Build times come from the game's rules (2026-12-21, M5)
Context: upstream sets one pace for everything by hand, thirds it in a shortage of power and
speeds it up for further factories by a list of its own. The original's rules say each of these.
Decision: the import writes them into the player's production queues and each type's
`Buildable`. A minute of production is 900 frames, as for the original's animations, and not the
1500 ticks of a support power's charge, which follow upstream's calibration (D-017): with a
frame taken for a tick, a unit's build time then keeps its proportion to its reload and its
speed.
Rejected: a production queue of ours that slows down by the size of the shortage. The engine
knows one slowdown, so ours is the original's worst.
Consequences: a map that sets a queue's pace, as our test maps do, still has the last word.

## D-145 — The speeds over each kind of land come from the game's rules (2026-12-21, M5)
Context: the original gives each land type a percentage for every kind of movement. Upstream typed them
into its locomotors, and our hovering units had its landing craft's.
Decision: a `[[land_speed]]` row of the rules import names a kind of movement and our locomotors that
move so, and the import replaces their percentages. Which terrain a locomotor may cross stays ours: it
adds none, and where the original has 0 it leaves our speed.
Rejected: a locomotor for each unit's own `SpeedType`, as upstream already has one for each that matters.
Consequences: hovering units are slower on land than on water, as in the original.

## D-146 — A bot aims its support powers where it has found something (2026-12-21, M5)
Context: the engine's bot weighs the actors in each square of the map, then each position in the
best square. The squares are in map coordinates, and the second step took one of cell coordinates
from the same corner, which on an isometric grid is another part of the map. A power with a small
radius, such as the iron curtain, was never fired at most of what the first step had found.
Decision: engine patch 0051 has the second step walk the first one's square. On a rectangular grid
nothing changes.
Rejected: a copy of the module in our mod, 200 lines for a mistake of four; and wider radiuses, which
would have the bot fire where the power reaches nothing.
Consequences: the test map `bots` keeps its tanks in a part of the map that the old scan left out.

## D-147 — Upstream's archive loader is corrected in place (2026-12-21, M5)
Context: the loader of the game's sound archive writes a WAV header before each sound. For an
uncompressed one it wrote the byte rate as eight bytes, not four, so the engine found no sound data and
the game crashed as it played one. Upstream's rules name no uncompressed sound; our import does, and a
game of four bots found it.
Decision: a cast in `OpenRA.Mods.RA2/FileSystem/BagFile.cs`, worth offering upstream, with a test of ours.
Rejected: leaving such sounds out of the import, which would silence a few weapons.
Consequences: every sound of the archive can be played, the briefings' and maps' too.

## D-148 — A bot counts slave miners on the drive as refineries (2026-12-21, M5)
Context: the engine's base builder orders a refinery before anything else while its bot has too few, and
counted only buildings of `RefineryTypes`. A slave miner is a building only while it is deployed. On a
map with little ore the Yuri side's bot spent all its money on twenty slave miners and never built a war
factory; the four-sided game showed it.
Decision: engine patch 0052 counts every actor of those types, and our bots list both forms.
Rejected: leaving the slave miner out of the list, since the engine then takes a bot to have no refinery
at all and stops its units; a base builder of our own, a thousand lines for one count.
Consequences: a bot may have no miner deployed for a while and still build on. The test map `yuri-bot`
plays it.

## D-149 — A blast reaches, falls off and spares the lying as the game's files say (2026-12-21, M5)
Context: upstream typed how far each blast reaches and how it falls off, and measures from a unit's
outline, so every blast reached further than its rules said. Its soldiers knew three shares for lying
down.
Decision: the import fills the two steps of every warhead that spreads from `CellSpread` and
`PercentAtMax`, and measures to where a unit stands or to a building's nearest cell, as the original
does. A shot without a spread, or with one shorter than between two soldiers in a cell, does its whole
damage to what it hits, which the outline still says. `ProneDamage` becomes one of twenty-one
damage types that every soldier knows. Missiles with a spread fly on into their target, where the
engine's go off up to 298 units short of it.
Rejected: keeping the outlines and cutting every reach by as much, since units have several outlines
and a reach below their size couldn't be written; distances from the centre of a building, whose corner
a shot could then miss; and measuring a shot without a spread to where a unit stands, since a shell
would miss a tank on the move, and a shot that a wall stops the wall.
Consequences: a shot without a spread spares the soldier beside the one it hits. What is in the air
counts its whole distance, where the original halves it. A new missile needs a `CloseEnough` that fits
its speed and its targets' (`design/blasts.md`).

## D-150 — Prism beams and elite Tesla bolts throw shrapnel (2026-12-21, M5)
Context: the original's prism beam breaks up where it hits and goes on to what is around, and an elite
Tesla bolt leaps on. Upstream gave the beam a wide blast, which harmed the firer's own side too, and the
bolts nothing.
Decision: a warhead of ours, `Shrapnel`, throws a number of shots of another weapon from where it hits:
one at each unit or building in reach that is neither the firer's nor an ally's, the nearest first, the
rest at random cells within two. A `[[shrapnel]]` row of the import gives the weapon thrown and the
number. An elite beam's shards break up once more. A hit on a building or a wall throws none.
Rejected: the engine's `FireCluster`, which fires at a fixed pattern of cells and looks for nobody.
Consequences: a prism tank is no danger to its own side but for the shots left over, as in the original.
What was just hit isn't shot at again, for which no source says how the original does it.

## D-151 — A unit is promoted, and gains by it, as the game's files say (2026-12-21, M5)
Context: upstream gave every unit one template: ranks at five and ten times its cost, and fixed
bonuses at each, some the original doesn't have, and none to sight.
Decision: the import fills each type's worth for a rank from its cost and `VeteranRatio`, and each
rank's bonuses from its `VeteranAbilities` and `EliteAbilities` and the `[General]` keys for them,
sight up to ten cells. An elite unit has what a veteran has. The healing rank comes from the same
lists. A type that the original doesn't train gains no experience, but keeps its ranks for a mission
or a spy to give. Upstream's better aim for the elite is gone.
Rejected: removing the ranks from what isn't trained, which would also take away what a mission gives;
a template for each set of abilities, which would still need each type's sight.
Consequences: our template's numbers are placeholders. A share that would leave a rank's speed,
damage, pause between shots or sight at nothing is refused and the rank brings no change by it, since
a veteran can't be meant to stand still or go blind. Abilities that nothing of ours does are reported
by the import (`design/promotion.md`).

## D-152 — A factory plant discounts every kind, buildings by their tab (2026-12-21, M5)
Context: the import read the plant's discount for vehicles only; soldiers, aircraft and buildings
kept their full price, and the rules diff excused the four other keys.
Decision: a `[[cost_bonus]]` row for each kind writes the one multiplier that every buildable type
of ours now inherits, walls included. Buildings take the combat tab's discount when their
section's `BuildCat` is `Combat` (ModEnc), the other one otherwise. Types nobody builds are passed
over; a type two rows would discount is an error. Civilian buildings see ModEnc's default one
cell, where upstream's template gave four.
Rejected: splitting buildings by our sidebar's queues, which can differ from the original's tabs;
a trait for each kind.
Consequences: buildings' discounts are tested by the import's tests only, since a test map can't
buy one (`design/discounts.md`).

## D-153 — A unit moves as many leptons a tick as the original's frame (2026-12-21, M5)
Context: D-017 scaled `Speed` by ×15, upstream's calibrated factor, while ranges, leaps and
missiles' climbs were lepton-true, so a unit covered more ground between two shots, during a
build or a countdown than in the original.
Decision: `Speed` is read as the original reads it, a share of 256 leptons a frame, into whole
leptons below 256; four WDist each, a frame a tick. Sources: EA's GPL Red Alert source
(`TECHNO.CPP` `_Scale_To_256`; `DRIVE.CPP` `While_Moving`, which moves a unit that many leptons a
frame; `DISPLAY.H`, leptons and pixels) and Phobos's reimplementation of Yuri's Revenge's read of
the key (`src/Utilities/INIParser.h` `ReadSpeed`, documented in `Fixed-or-Improved-Logics.md`).
A missile's `Acceleration` takes the same factor uncut, so it reaches its top speed as soon.
The game speeds in `mod.yaml` stay as they are: the pace in seconds is Wenbo's to pick.
Rejected: keeping ×15, which isn't the original's ratio of movement to time; scaling everything
else by 15 / 10.24 instead, which would put every frame count out of step.
Consequences: at the same game speed, ground units and aircraft move at about two thirds of
their old pace, and every timed goal of a mission depends on that. `JumpjetSpeed` and a
weapon's `Speed` stay unimported, but for a leaping unit's, which ModEnc gives in leptons a frame;
for the others no source ties a unit to the game's code.

## D-154 — Troopers charge a Tesla coil by the original's count (2026-12-22, M5)
Context: upstream's coil took any trooper's charge as enough to keep it working without power and to fire its
charged bolt, and D-124 kept that. The original counts its chargers: Phobos replaces the code that does
(`BuildingClass_AI_UpdateOverpower`, 0x4400F9; `BuildingClass_IsPowerOnline_Overpower`, 0x4555E4 and 0x45563B)
with settings whose defaults keep it, and with them two chargers keep a building online when its owner is short
of power, and it fires its charged weapon with three, or with one while its owner's power is full.
Decision: the coil's `ExternalCondition@CHARGED` takes one token from each trooper (`SourceCap: 1`), so `charged`
counts the troopers that keep at it; `tesla-online` (full power, or two) runs the attack and the powered overlay,
and `overpowered` (three, or one with full power) picks the charged bolt. These two numbers are the engine's, not
the files'. A trooper charges only by aiming its charge at the coil: upstream's charge of a coil it stands beside
(`ProximityExternalCondition`) is gone. A `[[removal]]` row takes the charge from a type whose `Overpowerable` says
it has none (docs/design/tesla-charge.md).
Ours reads a disc's drain as a shortage of power, as D-124 does: the original asks of the building its own power
too (`HasPower`), and no source says whether a drain takes it.
Rejected: a trait that counts the units aiming at the coil, as the original does. The main difference is that a
trooper that turns away counts until its last token runs out, and the engine's condition needs no new code.
Consequences: one trooper no longer keeps a coil working through a shortage of power or a disc's drain; two do,
and a lone trooper's charge then gives nothing. D-124's charged coil needs two.

## D-155 — A building's crew by the original's count (2026-12-22, M5)
Context: upstream's sold building buys a crew with a share of its price, scaled by its health, from a list for
each side, and a destroyed one lets out a fixed list. D-086 kept that and gave the Yuri side initiates. The
original counts a crew: EA's Red Alert source (`How_Many_Survivors`, `Drop_Debris`, `Mission_Deconstruction`) and
Ares's hooks of Yuri's Revenge's crew functions (`BuildingClass_GetCrewCount`, `TechnoClass_GetCrew`,
`BuildingClass_GetCrew`) give the count, its bounds and the crew members' kinds (docs/design/building-crews.md).
Decision: `BuildingCrew` counts the refund over the owner's side's `SurvivorDivisor` (doubled once captured,
1..5), lets the whole crew out on a sale, and on destruction one survivor per cell by RA1's chance (one in three,
one in nine once captured) until the count is spent. A member is an engineer by `EngineerChance` % if never
captured, else a technician by 15 % if armed, else the side's crew. 1, 5, 15 %, 25 %, 3 and 9 are the engines'
numbers, not the files' (25 % is the importer's chance for a type that builds buildings); the divisors, the types,
the refund share and which buildings build buildings are the files' and come through the importer. The one refund
share sets both what a sale pays (`Sellable`) and what a crew is counted from. The player's `SideCrew` traits hold
each side's types and divisor. `^Building` keeps upstream's two sale traits, switched off by `RequiresCondition:
false`, since upstream's naval yards remove them by name, as the template keeps other upstream traits that its
children remove. A survivor that can't stand on a cell is lost, sold or destroyed, as RA1 deletes one it can't
place; an erased building leaves nobody (D-049). A sale lets one engineer out at most, as Yuri's Revenge's own
sale does (Ares's hook 0x44A5F0 shows its flag), and a building sold and killed in one tick lets its crew out
once.
Rejected: RA1's sabotage odds and its crewless forced damage, which ours can't tell apart from other damage;
upstream's price share, which scales with health.
Consequences: a sale gives a count of soldiers that the building's worth sets, whatever their price; a destroyed
building lets out fewer, by chance; a civilian or neutral owner's building gives none. Yuri's Revenge's own loop
for destruction isn't public: if a source shows other chances, `SurvivalOdds` changes.

## D-156 — Turn rates, a derrick's cash and a gap's reach by the original's reading (2026-12-22, M5)
Context: the import read `ROT` whole, and wrote nothing for `ProduceCash*` and `GapRadiusInCells`, which
upstream's derrick and gap generator held by hand. YRpp's `FacingClass::SetROT` holds a turn rate to 127 of
the 256 facings a frame, for a body and a turret alike. Ares's hooks of the derrick's functions
(`BuildingClass_Update_ProduceCash`, `BuildingClass_ChangeOwnership_ProduceCash`) show that it pays
`ProduceCashAmount` when its timer of `ProduceCashDelay` frames has one left, and starts it anew, so every
frame short of the delay, while powered and held by a house that isn't passive; and `ProduceCashStartup` to
its new owner, starting its time anew. YRpp gives `GapRadiusInCells` as whole cells.
Decision: `facing_rate` holds `ROT` to 127. `CashTrickler` takes the amount, and the delay two ticks short as
its `Interval` and `InitialDelay` (the engine pays a tick after its interval runs out), and `GivesCashOnCapture`
the sum. Our derrick pays only while `GrantConditionOnCombatantOwner` says its holder plays: the neutral
holder that it has at the start gets nothing, and the time starts anew when a player takes it. `CreatesShroud`
takes the gap's radius as cells.
Rejected: a trait of our own for the derrick, which would copy `CashTrickler` to start its time anew on every
change of owner.
Consequences: when one player takes a derrick from another, its time runs on, where the original's starts anew:
the first payment comes at most one delay early. A sum is paid on capture, not on an owner change that a
mission's script makes, and on every capture: ModEnc says only one from a passive house, but Ares's hook of
the owner change shows no such test, and ModEnc alone is no source (D-153).

## D-157 — Radiation as the original leaves it, in whole numbers (2026-12-22, M5)
Context: upstream's radiation is `TintedCellsLayer`, a half-life model of its own that harms soldiers only,
and the import read none of `[Radiation]`, `RadLevel` or `ImmuneToRadiation`. Phobos's rewrite of the
original's radiation site (`src/Ext/RadSite`, `src/Ext/Bullet/Body.cpp`), which keeps the original's
behaviour as its default, YRpp's `RadSiteClass.h` and Ares's hooks of the same functions show the
original's: a shot of a weapon with `RadLevel` leaves a site of that level, held to `RadLevelMax`, reaching
its warhead's `CellSpread` in whole cells; a cell's level falls off with its distance from the site's own;
the site lasts `RadDurationMultiple` times its level in frames and falls to nothing in even steps of
`RadLevelDelay`; a shot on a cell with a site of the same reach adds to what is left of it and starts its
time anew; every `RadApplicationDelay` frames each unit on a cell takes the level, held to the most, times
`RadLevelFactor`, through `RadSiteWarhead`'s Versus. The radiation has no owner, and buildings take none.
Decision: our own `RadiationLayer` on the world, with its count in `RadiationField`, whole numbers only;
a `CreateRadiation` warhead that the import gives each weapon with radiation; `DamagedByRadiation` on
soldiers, vehicles, ships and aircraft, which fires the `RadSite` weapon at the unit from the world's actor
with the harm as its modifier. The import writes the layer's numbers, `RadSite`'s Versus, each weapon's
warhead and the removal of `DamagedByRadiation` from the types immune to it. Upstream's tinted cells stay
in the rules but harm nothing, and its radiation warheads are removed from the weapons the import fills; the
nuclear missile's, which it inherits from its payload, keeps upstream's delay. A cell's distance from a site
runs over the grid of cells, whatever the ground's height, and a site's time left falls every tick.
Rejected: upstream's `TintedCellsLayer`, whose falloff and fading aren't the original's and which can't add
one shot to another; a port of Phobos's code, as the layer is determinism-critical and ours counts in whole
numbers where Phobos uses floating point (docs/design/radiation.md).
Consequences: the harm per application can be one hit point more than the original's where its floating
point product falls a hair short of a whole number. The original's lighting of the ground isn't read: ours
draws a tint whose strength follows the level. Flying aircraft take none, which the sources don't show either
way, and the desolator keeps upstream's deploy timing.

## D-158 — The industrial plant discounts without power, as the original's does (2026-12-23, M5)
Context: ModEnc counts it a bug of the original that a factory plant goes on discounting while its owner's
power is low. ModEnc alone is no source (D-153), but where Ares's code said otherwise in D-156, here no
primary source shows the original's code either way, and the rule it would replace has none at all: ours gave
the `industrialplant` prerequisite only with power. `docs/design/discounts.md` left the choice to Wenbo, who
left it to Claude on 23 December.
Decision: copy the original. `naindp` gives the prerequisite whatever the power; a shortage still stops its
assembly line. The test map `plant`'s `low-power` case buys a tank without power at the discounted price.
Rejected: keeping the fix, which would make one building follow a rule of ours where the numbers and timings
of everything else follow the original's (D-152, D-153, D-157); a setting for it, which nobody would change.
Consequences: a base that loses its power keeps its discount.

## D-190 — The original's missions are data that one interpreter plays (2026-12-19, M7)
Context: a mission of the original is a map whose triggers, teams, scripts and houses say
what happens, nearly all of it in numbers. PLAN's step 5 of M7 has a local model translate
each mission's triggers into a Lua script for review, and M8 to M10 repeat that for the
other campaigns.
Decision: the mod plays the triggers as they are. `OpenRA.Mods.YR/Missions/` has a class for
each kind of event, action and script step, named as `tools/import/trigger_types.toml` names
its number, and three world traits that play a mission's triggers, its teams and its houses
(`docs/design/mission-player.md`). The import writes each mission's data as rules of its
map, under git-ignored paths. A mission's folder in git, `mods/yr/missions/<id>/`, names its
objectives and the triggers that complete them, by ID, and what must differ from the
original.
Rejected: PLAN's Lua translation, whose every line would hold a number, a place or a team of
the original's, so that the scripts couldn't be in git (hard rules 1 and 3), and whose
mistakes would each have to be found by playing that mission; an interpreter written in Lua,
which no unit test here can run and which reaches neither the selection nor the sidebar; and
the engine's bots for the houses, which know no base plan, no team's script and no trigger.
Consequences: an event, an action or a step is written and tested once, and every mission
that uses it has it. The YAML lint refuses a mission that asks for one that nothing plays.
M8 to M10 add the kinds that their maps use beyond M7's, their rules overlays and their
play-tests, not scripts. Where the original's rules for a trigger aren't documented, one
reading of ours decides for all missions at once; the note lists those as open questions.

## D-191 — A mission sets what its superweapons still have to charge (2026-12-19, M7)
Context: triggers of the original hand a house a superweapon that is nearly charged, and
change how long one takes to charge. The engine's `SupportPowerInstance` holds both numbers
for itself: how long a charge takes is read-only, and what is left of one can only be
counted down, a tick at a time, by the power's own `Tick`.
Decision: patch 0070 gives both a setter. What is left of a charge stays between nothing and
all of it. A power that was ready and has to charge again tells its player so, and once more
when it is ready. `HouseSuperweapons` sets both for the house that a trigger names. How long
a charge takes it keeps in mind for a weapon that the house gets later, for the first time or
again, which has the whole of that charge before it unless its rules have it ready at once.
A weapon whose building is gone or switched off, or that loses a prerequisite, starts from the
full charge once it is back, as the engine has it; one without power keeps what is left.
Rejected: calling the power's `Tick` until enough has gone by, which does nothing while the
power is off and can't make a charge longer; a support power of ours for each superweapon,
with a timer of its own beside the one that the sidebar shows and the bots ask; and writing
the private field by reflection, which breaks in silence when the engine renames it.
Consequences: the patch changes no rule of the engine's: nobody but the mission player calls
the setters. Upstream could take it as it is, for map scripts that want the same.

## D-192 — What a mission's crate pays and its blast does comes from the game's files (2026-12-20, M7)
Context: two actions of the original's need a value that no skirmish uses. One puts down a
crate with a given content, and one with money pays another sum in a mission than in a
skirmish: `[CrateRules] SoloCrateMoney` (ModEnc). The other, number 63, does a hundred
points of damage at a waypoint with the high-explosive warhead (EA's mission editor), which
has its section in the files, while the blast itself is the engine's.
Decision: a crate with money of our own, `crate.money`, whose sum a `[[general]]` row
imports; and a weapon of our own, `MissionBlast`, with the damage that the editor names,
whose Verses, spread and falloff a new kind of row, `[[engine_weapon]]`, takes from the
warhead it names. Other contents wait for a mission that puts one down.
Rejected: upstream's crate, whose sums are a skirmish's; a `[[general_weapon]]` row, which
reads the damage and the warhead's name from a section, where this blast has none; and the
warhead's numbers by hand, which hard rule 3 forbids.
Consequences: whatever else the original's engine fires without a section can be imported
the same way.

## D-193 — A mission shows a part of its map by bounds of the view, not of the map (2026-12-20, M7)
Context: an action of the original changes the rectangle that the player sees and plays on.
The engine reads a map's bounds as it loads the map, and the shroud, the radar, the
pathfinder and the camera each keep what they worked out of them.
Decision: a mission's map has the largest of its rectangles as its bounds, and `MissionView`
keeps the camera to the one that counts now. `MissionTechLevels` and `MissionCameoFlash` are
likewise traits of the mod that a mission's rules switch on, beside the engine's own.
Rejected: an engine patch that makes the bounds of a running map changeable, since every part
that has worked with them would have to start anew.
Consequences: units may be where the player can't look yet, as in the original, and the radar
shows the whole map from the start.

## D-194 — An explosion that a trigger sets off is only seen and heard (2026-12-20, M7)
Context: the action `Explosion` names its weapon by its number in a list that the original's
engine makes as it reads the rules. No file holds the list, and the order in which that engine
meets the weapons isn't documented by a source that we trust.
Decision: the import drops the number. `MissionExplosion`, a weapon of ours, shows a blast and
hurts nobody.
Rejected: the order of the rules' sections as a guess, which would hurt the wrong things
silently wherever it is off by one.
Consequences: where a mission needs the damage, its own `mission.yaml` can add `Damage100`,
whose warhead the files do name.

## D-195 — Reinforcements by plane jump with the engine's own drop (2026-12-20, M7)
Context: many teams of the original's come by a plane that nobody ordered. The engine has the
plane of a support power, whose activity flies one straight line and drops whom it can.
Decision: `TeamPlanes` sends as many of the mod's transport planes as a team needs, and the
activity `DropPassengers` flies them over the place again until all have jumped, at most ten
times. The engine's `ParaDrop` does the dropping. A team begins its script once the last of
those who live has landed.
Rejected: the support power itself, which loads its own list of soldiers and can't be asked
who has landed; and setting the team down on the ground, which would show the player nothing.
Consequences: whoever can't jump, such as a vehicle, comes on the ground at the same place.

## D-196 — Upstream's map importer becomes a subclass of the engine's (2026-12-20, M7)
Context: `ImportRA2MapCommand` of upstream was a copy of the engine's importer for the maps of
the second generation, with its own tables of overlays and lamps. The missions need those
tables and a good deal that neither importer has (`docs/design/mission-maps.md`).
Decision: that command derives from `ImportGen2MapCommand` and keeps what differs, and
`ImportMissionCommand` derives from it. This is one of the few files of upstream's mod that we
change. Three maps that the old command and the new one imported have the same actors, lights
and ground; the new one leaves the wider margin around them that the engine's importer does.
Rejected: a third copy; and an importer in Python, which would have to repeat the engine's
reading of tiles, overlays and packed sections.
Consequences: when upstream changes its copy, the merge conflicts there and has to be done by
hand.

## D-197 — A mission's rules are the difference between two imports (2026-12-20, M7)
Context: a mission's map holds sections of the original's rules, which change types, weapons
and what may be built, for that map alone. Our values come out of an importer that knows some
hundreds of such keys and what each means for our traits.
Decision: `mission_rules.py` runs that importer twice, on the game's rules and on those with
the map's sections over them, and writes what differs as the map's own rules. A type that only
the map has inherits the actor that its image names.
Rejected: a list of the keys that maps change, which would have to repeat what the importer
does with each; and one mode more in the importer, which couldn't take back what only the
game's values wrote.
Consequences: what the importer learns later, the missions' rules know as well.

## D-198 — The theaters of Yuri's Revenge are imported tilesets (2026-12-20, M7)
Context: upstream has three theaters, whose tilesets it committed as lists made from the game's
files. The missions lie in six, and Yuri's Revenge added pieces to two of the three.
Decision: `tilesets.py` writes five tilesets, two of them in place of upstream's, from the
player's own files with the engine's `--tileset-import`, into a folder that git ignores.
`TheaterSpriteSequence` finds a theater's files by the original's rule for their names, so
upstream's sequences stay as they are.
Rejected: committing the five lists (hard rule 1); and adding three more file names to each of
some hundred sequences of upstream's.
Consequences: `make import` has to have run before a map in a new theater can be opened. Without
the game's files these theaters are empty, so that the lint still passes.

## D-199 — The missions' civilian buildings are made from the art rules (2026-12-20, M7)
Context: the missions place types of building that no skirmish map of upstream's has. Upstream wrote its own civilian buildings by hand.
Decision: `civilian_buildings.py` writes an actor and its sequences for each type that
`civilian_buildings.toml` names, by rules which, applied to upstream's own, give what upstream
wrote. The import of the rules then gives them their values as it does all others.
Rejected: an actor for each by hand, or as drafts of a local model, each of which would need a look
at the picture to be checked.
Consequences: a wrong size shows as a wrong rule, in all of them at once, and not in one.

## D-200 — A driver plays the missions to their end (2026-12-21, M7)
Context: PLAN asks for each mission to be won and lost in a play-test. A person takes hours for
one round of the seven, and every change to the player or the importer asks for another.
Decision: a tool follows a mission's triggers back from its end, and a script on a copy of the
map brings about what each of them waits for (`play_mission.py`, `mission-driver.lua`).
Rejected: a list of what to do for each mission, which would need the same care seven times
and would hide a trigger that never springs, and a bot that plays for the player, which can
lose for reasons that have nothing to do with the mission.
Consequences: a run shows that the mission's own data leads to its end without an error. How
hard a mission is, and whether it is any fun, still takes a person.

## D-201 — A mission holds the game's own AI triggers too (2026-12-21, M7)
Context: beside its own attacks a mission has those of every skirmish, unless its map says
otherwise. Their teams, scripts and task forces lie in the game's `aimd.ini` and not in the map.
Decision: the dump merges that file into the map before it reads it. A team, script or task force
that both have is the map's alone. A team type may be of no house: its teams belong to the house that makes them, and
the lint reports an action that would make one for no house. A map with `IgnoreGlobalAITriggers`
has none of the game's own, whatever its list switches on.
Rejected: leaving them out, as the first import did, which takes most of their attacks from
the houses that a mission leaves to themselves; and the skirmish bot in their place, which
would build and attack against what the mission has set up.
Consequences: a mission's rules grow by the teams of all sides, most of which its houses never
have the buildings for. The conditions of each AI trigger keep those back, as in the original.

## D-202 — A hunter without a target waits before it looks again (2026-12-21, M7)
Context: triggers of the original have all of a house's units hunt. The engine's `Hunt` looks
for the nearest target on every tick while there is none, and each look goes through all actors
that can be hunted. A house whose enemy has only planes left would search all the time with
every tank that it has.
Decision: engine patch 0071 has the activity wait 25 ticks after a search that found nothing, as
it does between two targets already. Units without a weapon don't hunt at all.
Rejected: an activity of our own, which would be a copy of the engine's but for this line; and
starting the engine's only once there is a target, as finding one is just what costs so much.
Consequences: a hunter sets out up to a second later for a target that turns up.

## D-203 — What a mission withholds from its player, its other houses still build (2026-12-21, M7)
Context: a mission's player may build what the house's level and country allow, which our rules
say by prerequisites, and those are one list for all players. The computer's houses go by their
teams instead and ask for no prerequisite, only whether anybody may build the type at all.
Decision: a type that nobody builds has `~disabled`, and one that only the player may not build
has `~disabled.player`. Nothing provides either, and a house of the computer's heeds the first.
Rejected: `~disabled` for both, as the first import had it, which stopped the attacks of the
computer's houses; and a prerequisite of each house's own, which would have to be worked out for
every type and house and then be ignored for all but one.
Consequences: a type's prerequisites say in a mission what its player may do, and nothing of the
others.

## D-204 — Nobody sees farther than ten cells (2026-12-21, M7)
Context: a mission may give one of its units a sight far beyond the map, and the engine stops at
a range of more than fifty cells. ModEnc says that the original looks sight up in a table that
ends at ten cells, and that a larger number does what ten does.
Decision: the importer writes ten cells for every larger sight, in the missions and elsewhere.
Rejected: a larger search range for the engine, which would show the player what the original
hides.
Consequences: ModEnc has a second note, on Red Alert, by which such a unit sees nothing. The
question stands on the mission player's list of what to compare with the original.

## D-205 — A team belongs to its type's house, whosever trigger makes it (2026-12-21, M7)
Context: an action of a trigger that makes a team or brings one in names the team's type, and both
the trigger and the type have a house. Our first version took the trigger's for all but one of the
actions, as ModEnc's old list of actions says of two of them. Then a team that was to go on with
units of another house than the trigger's found none, and the mission stood still.
Decision: the type's house has the team. Only for a type of no house, as the game's own AI triggers
have them (D-201), is it the trigger's.
Rejected: the trigger's house, as in that list, by which a mission that waits for such a team could
never end; and a rule of its own for the chronosphere's action, for which only that list speaks.
Consequences: a trigger's house says whom its events and its other actions mean, and nothing of its
teams. What the chronosphere brings is on the mission player's list of what to compare with the
original.

## D-206 — A house that soldiers hold stays whose it was, for the triggers (2026-12-21, M7)
Context: soldiers who go into a house in the street make it their player's (D-139). The computer's
teams do so too, and then a mission whose trigger waits until a side has no buildings left waited
for every such house on the map. No source says how the original counts them.
Decision: what the triggers and the houses count has a held house as whoever's it was before its
garrison came. The soldiers in it count as their side's units, as everywhere.
Rejected: counting it for who holds it, which has the player search the streets for the last
soldier of a side whose base is gone, without the mission saying so.
Consequences: a side is out of buildings with its last own one. It isn't out of units while a house
of its soldiers stands. The question is on the mission player's list of what to compare with the
original.

## D-207 — A house's base plan puts up what nobody builds otherwise (2026-12-21, M7, found in M8)
Context: a computer's house put up only the buildings of its plan that it could build in one of its
queues, and none that nobody is to build. The original's plans may list a building that no queue
lists, or one that nobody is to build, and a mission may wait for such a building to be gone once
its enemy has had the time to put it up. While it was never there, such a mission was won before a
goal that came on the way was given. Playing the missions goal by goal (D-220) showed it. ModEnc
says that the computer doesn't ask what a type of its plan asks for beside it.
Decision: the plan doesn't ask whether anybody may build a type. A type with a queue goes up in it,
as before. One with none goes up in a queue of the house's construction yard, in the time and for
the money that the engine gives a buildable with its defaults, paid as the work goes on and slowed
down by low power, as a listed one is.
Rejected: giving such types a buildable in each mission's rules, which the mission builder can't
tell apart without the engine's rules; and copying all of the engine's production item, which can't
be made for a type without a buildable. The new project repeats what of it a base building needs.
Consequences: what the house builds for its teams still keeps to what somebody may build.

## D-210 — A trigger can darken a part of the map (2026-12-21, M8)
Context: an action of the later campaigns has the player forget what they explored around a
waypoint. The engine's shroud can explore some cells and forget all of them, but not forget some.
Decision: engine patch 0080 lets `Shroud.ResetExploration` take the cells to forget, as
`ExploreProjectedCells` takes those to explore.
Rejected: having the mod forget everything and explore again what is to stay. What is explored can
only be asked as it was when the shroud last ticked, so what other triggers show or darken in the
same tick would be undone.
Consequences: a dozen lines in the engine, and nothing changes for who forgets everything.

## D-211 — A teleported unit first ends what it can't break off (2026-12-21, M8)
Context: an action of the later campaigns has all of a house's units stand at a waypoint at once.
Some of what a unit does can't be broken off, such as a step to the next cell or the way from a
transport's hatch. Each of those sets where the unit is drawn, tick by tick, so that a unit that is
moved meanwhile shows up at its old place again, after the way from a hatch for good.
Decision: a unit drops its orders and jumps on the first tick on which it has nothing left to end:
at once if it stands still, and at the end of its cell if it walks. Until then it takes no new
orders, and its team's script waits. After half a minute it stays where it is.
Rejected: moving everybody at once, for that reason; erasing the running step first, as the engine's
own chronoshift does, which knows how to do so for a plain step only; and queueing the engine's
`Teleport` behind what a unit does: whatever orders the unit about before that is over, such as its
team when somebody shoots at it, takes the jump's place.
Consequences: a house's units may arrive some ticks apart, and the later actions of the same trigger
come before the jumps. For those that show or darken a part of the map that would matter, as a unit
goes on lighting up its old place until it jumps, so they are done again once it is gone from there.

## D-212 — A script's number counts the scripts as they were when the maps were made (2026-12-21, M8)
Context: a step of a script can have its team go on with another script, which it knows by number.
The number counts the game's own scripts first and then the map's. In the maps of the later
campaigns every such number means a script seven places on: the game's list gained seven scripts
after the maps were made, and nobody made up for it in the maps.
Decision: the importer adds the seven, and writes the ID of the script that the maker of the map
meant. Its name and the places that it leads to bear that out for each of them.
Rejected: taking the number as the list is now. It would send those teams to another script, or to
one of the game's own that has nothing to do with the mission. What the original does there we
don't know; Wenbo can compare the two as he plays.
Consequences: the seven is a number of ours that no file tells, so a mission that somebody else
made for the game as it came out would need another.

## D-213 — A crate gives the unit that the map names (2026-12-21, M8)
Context: a trigger of the later campaigns puts down a crate with a unit. The original gives the
type that the rules name for that (`UnitCrateType`), and draws one of those marked as fit for a
crate where they name none.
Decision: the importer reads the type that the rules name, which a mission's map may change, and a
crate gives that. Where they name none, ours gives the one that our own rules have.
Rejected: drawing one as well. That takes a list of the marked types, which the import would have
to write, and a trait of our own to draw from it, and no mission needs either as long as its map
names a type.
Consequences: a mission whose map names none gives the same unit each time.

## D-214 — A building's flags say who takes it, harms it, leaves it and sees it (2026-12-21, M8)
Context: the original gives each type of building flags that say what it is: whether an engineer
can take it (`Capturable`), whether weapons harm it (`Immune`), whether soldiers come out of it
(`Crewed`), and whether everybody sees where it stands (`RevealToAll`). Ours said by hand which
buildings can be taken, upstream's way, and who comes out of them (D-086), and had nothing of the
other two. The rules of a mission's map may change each flag for its own buildings, and name other
types for the soldiers.
Decision: the importer reads all four, for the game's rules and for a map's, and takes a flag that
is left out for a no, as the original does. An immune building keeps the target type `C4` alone, so
nothing that does damage is aimed at it or harms it; a charge still brings it down, a chrono
legionnaire erases it and a mission's trigger destroys it, as in the original. What a superweapon's
building sees, those see too who are no friends of its owner, unless a gap generator hides it. How
many soldiers come out of a building stays what our rules say (D-086); the game's rules say of which
type they are. The engine has a sold building spend a share of its price on them, each at his own, so
where another type stands in for ours the share changes by as much as what they cost, rounded up.
Rejected: working out how many soldiers come out from the price of the building alone, as the
original does, since D-086's lists and upstream's share say it already; and the ping on the radar
with which the original tells the others of a superweapon's building, since the building's own
notification does so.
Consequences: a suicide attack, which the original lets harm an immune building, does nothing to
ours, since its blast is made for the same targets as any other weapon's. No spy enters one and no
Tesla trooper charges one, whose orders go by target types as well, but a disc drains one and Yuri
Prime takes one that is open to that. `Immune` is read for buildings only. A map can't undo it: the
import says so, for a building and for a type of the map's own that has its image. Nor can a map show
everybody a building whose rules of ours lack the trait. And ours shows a superweapon's building from
the moment that it stands, also one that a map places, where ModEnc speaks only of one that is built
or captured.

## D-215 — What another side takes is lost, what a trigger gives away isn't (2026-12-21, M8)
Context: some of the original's triggers wait for the loss of a unit or a building. ModEnc says that
a capture counts for two of the three events, and the maps of the missions wait that way for the
moment in which a person of theirs falls under mind control. In the source of the first Red Alert
the function that lets a capture happen springs what waits for somebody to come in, then what waits
for the loss, and then changes the owner. The same maps have triggers give units to another house
that something waits to be lost, and those missions would be over at once if that counted. In one of
them a script gives a prisoner to a third house while somebody controls his mind, and once that
somebody is dead he is to be the player's again.
Decision: an engineer, mind control and the psychic dominator have the triggers that wait for the
loss spring, after those that wait for the engineer, and the house counts the loss. Whoever rides in
a transport that is taken so is taken with it. A change of house by a trigger's action or a script's
step does neither, and leaves control as it is, also over somebody who rides along: the unit goes
back to its first owner as that ends. Any other change of hands ends the control, as before (D-063).
A unit that goes into a building for good, as an engineer or a spy does, is lost to the event that
asks for any end (48), but not to the one that leaves this out (29), which is what its name says:
the carrier infiltrated something.
Rejected: what ours did before. It took no change of hands for a loss and a script's gift for the
end of the control, and read event 29 as one for a building that no spy or engineer had come into,
which no map bears out.
Consequences: a building or a unit can be lost more than once, to each house that has it. A side
that takes a house in the street that soldiers hold takes them from their side, and the house from
nobody (D-206).

## D-216 — The player commands a second house by an engine patch (2026-12-21, M8)
Context: the original lets a map put further houses under the player's orders (`PlayerControl`).
Their units obey like the player's own and stay their house's all the same: with its friends, in its
colour, and counted for it by the triggers. A mission that hands the player somebody else's units
can't be won without that. The engine asks for the owner itself wherever a player selects a unit or
orders it about, and drops an order that doesn't come from the owner's client.
Decision: engine patch 0081 lets a player of the map name its `Commander`, and has the selection,
the control groups, the command bar, the order generators and, for the mouse style that selects and
orders with one button, the units' own orders ask who commands a unit in place of who owns it. The
importer names the player's own house as the commander of each house that the map marks so. In the
mission player what holds for a person's units holds for those too, and no computer acts for such a
house. Everything else stays with the player's own house, as it does in the source of the first Red
Alert: the sidebar with its money and power, the radar and the sales.
Rejected: giving those units to the player's own house, since the two may have different friends and
the triggers count them apart. Handing each unit over for as long as the player has it selected,
since a change of owner ends what the unit does, and springs triggers. Copies in the mod of the
engine's classes that ask for the owner, since there are more than a dozen of them, each to be kept
in step with the engine for the sake of a line.
Consequences: the patch touches eighteen files. The player sees what such a house's units see only
if the two houses are allies, which that source has so as well.

## D-217 — A mission's teams take the player's units as any house's (2026-12-21, M8)
Context: our teams left alone whatever the player had built, ordered about or taken over by mind
control, so that no script would take a unit out of their hands. Nothing said that the original does
so, and its missions go against it: they make teams of units that the player has trained or sent
about, to have them flash while a hint speaks of them, to be told of their loss, or to sail off once
their part is over. With our rule such a mission stops there. In the source of the first Red Alert,
whether a unit may join a team hangs on the mission that it has, each of which allows it unless the
game's rules say otherwise, and on the priority of the team that has it, and not on who commands it.
An order of the player's takes it out of its team, and a team of the player's house looks for nobody
more once it has been full.
Decision: `MissionActor` no longer remembers what is left to the player. A team takes a unit
whatever it is doing, also an engineer who is about to capture something. Of what a unit may be
doing, only the postures of `MissionPosture.Unrecruited` keep it out of a team. A team of a house
that the player commands takes nobody more once it has begun its script, as it does when it is full.
Rejected: to spare the units that have an order just then. That source doesn't, and a hint for a
soldier who is on his way would wait until he has arrived.
Consequences: a script may call away a unit that the player is just using. Most have it flash or go
on as it is.

## D-218 — A team that comes again has its spent tag anew (2026-12-21, M8)
Context: some of the original's missions have a team come again each time that it is lost, by a
trigger that springs once, and end that by another. Ours had such a trigger spring for the first
loss alone. In the source of the first Red Alert each team is given a trigger of its own as it is
made. In the community's headers of Yuri's Revenge (YRpp, `TagClass::GetInstance`) a tag is found by
its type, or made if there is none.
Decision: a team gets its type's tag as it is, or made anew if it has sprung for the last time or is
just doing so. What actions have done to a trigger before that holds for the one made in its place:
one that is disabled or destroyed stays so, and one that is enabled does too.
Rejected: a tag of its own for every team, as in the first game's source. One of the missions
enables a trigger before the team comes that carries it, which would leave a trigger made with the
team as the map has it, disabled. And what waits for a time would spring once for each team.
Triggers made anew as the map has them: a mission that ends the coming of a team may do so in the
moment in which none is there, and the next would bring the trigger back.
Consequences: teams that are there at once share a tag. If it springs once, it does so for the first
of them, and if it springs once for all of its carriers, it waits for the members of each. A trigger
that brings back its own team has to be disabled, destroyed or left without that action to end it.

## D-219 — Who builds a type goes by their own country and by the factory they have (2026-12-21, M8)
Context: the original names the countries that may build a type, or that may not (`RequiredHouses`,
`ForbiddenHouses`). With `Owner` it says which factories make it: each that has a country in common with
the type ([ModEnc](https://modenc.renegadeprojects.com/Owner)). Ours went by other things. Upstream's
buildings give the prerequisite of the country that built them, and keep it when somebody takes them, so
that anyone made a country's special tank in its factory, and that country didn't in another's. M4 kept
the Yuri side's soldiers from whoever captured their barracks (D-080). And M7's importer asked all three
keys for the country that a mission's player stems from, which withheld from them whatever a captured
factory makes, and some of their own types.
Decision: the player gives the prerequisites for their side and for their country (`player.germany`). A
country's own type asks for that and for its factory. The Yuri side's initiate, brute and virus ask for
their barracks and what else they need, and no longer for the side, which reverses that part of D-080.
The importer asks the first two keys for the player's country by its own name, as the original does
([YRpp](https://github.com/Ares-Developers/YRpp/blob/master/HouseClass.h), `InRequiredHouses`), so a
country that a map adds may build what the original forbids only to the game's own countries. The
original's own missions agree: they name countries of their own in those two keys, and some give the
player one that stems from the other side than what they are to build. Where a map has a type need
something else, that list takes the place of all that the type's own stood for, its factory too: a
factory that it names hides the type until it is there, and one that names a kind of building, or no
factory, lets any of that kind make it. `Owner` isn't read, and a map that changes it has that printed.
A map's own lists of what is of a kind (`PrerequisiteTech`) aren't read, and `FACTORY`, which nothing of
ours gives, stops the import: no mission needs either, and the importer names what it leaves unread.
Rejected: `ResetOnOwnerChange` on what the buildings give. A building that is placed from a captured
yard has the yard's country, and never changes hands, so it would go on giving the prerequisite of a
country that its owner isn't.
Consequences: whoever captures a barracks or a factory makes in it what it makes, other than what ours
keep for another side or country, such as a special or an engineer. A mission offers the player what its
map lets them have. Ours let any building of a kind make a type that asks for that kind, and any factory
of its kind one whose list names none, while the original asks of the factory a country in common with
the type; in no mission does that let the player build a type in a factory that the original wouldn't
let make it. The rules diff compares which countries may build each type by the game's rules and by ours
(docs/design/fidelity-harness.md, "Who builds a type").

## D-220 — A mission is played goal by goal when nobody plays it (2026-12-21, M8)
Context: M7's driver brought about at once whatever any trigger on the way to the end was waiting
for. It won every mission that way, also the Soviet ones, in which units hadn't counted as lost once
they were taken, a team ended as it changed sides and a second house obeyed nobody. The goals that
hang on these never came, and no run said so.
Decision: the way to a win is a list of stages, one for each time that a goal is given or reached,
and the driver brings about only what the next one needs. A run in which a stage is passed over
fails, though the mission be won. A goal that no difficulty, each by itself, lets come fails the run
too; one that the player needn't reach isn't missed if it never comes. What the player must lose on
the way, as a hero to the enemy's mind control, the driver leaves to the enemy.
Rejected: a walk-through by hand for each mission, as before (docs/design/mission-maps.md); and the
driver of M7 with a check of the goals at the end, since it destroys at the start what a later goal
needs.
Consequences: a goal's triggers have to be named in `mission.yaml` where the game shows the goal. A
run takes longer, as a mission's own clocks run one after the other.

## D-221 — A map of the first game's brings that game's rules with it (2026-12-21, M9)
Context: the missions of M9 and M10 are maps of the first Red Alert 2, whose prices, strengths and
levels they were made for, and whose units are the only ones that belong in them. Our rules are made
of the expansion's, which changed some of those numbers and brought types, houses and mechanics of
its own. The archives still hold the first game's rules, art, sounds and lists.
Decision: `build_missions.py` lays the first game's rules over the expansion's, key by key, and the
map's over both, wherever a map isn't one of the expansion's by its name. What comes of it is part
of that map's own `rules.yaml`, which holds the difference from ours as before (D-197). Nobody
builds a type that only the expansion lists. A key that the first game doesn't know stays as the
expansion has it, since ours have the mechanics of the one alone: who resists mind control, what a
garrison adds. The names, the briefing, the speeches and the tracks of such a map come from the
first game's lists as well.
Rejected: one file with the first game's rules, which each of its maps names before its own. A map's
difference would then have to be taken from that file and not from ours, with a second way to undo
what a template brings, to spare a few hundred generated lines that nobody reads. The first game's
rules alone, since much that ours need isn't in them. The expansion's as they are, with only its
types withheld: the missions would play with other prices and strengths than they were made for.
Consequences: a map that places a unit of the expansion's keeps it, as PLAN asks; only building it
is withheld. A change of our rules reaches these missions once they are built anew, as it does all.

## D-222 — A particle system that a mission plays is an actor of its own (2026-12-21, M9)
Context: a trigger of the first game's missions puts one of the game's particle systems at a waypoint,
by its number in a list that the game makes, for smoke over a place or sparks from it. Ours had no
particle systems; the import knew only the gas that a warhead spawns (D-126).
Decision: the trigger dump names the system by its place in the rules' `[ParticleSystems]`, and a
number past the list's end leaves the action out, since no source says which system the game counts
there. `particle_systems.py` writes each system that behaves like smoke or sparks as an actor of its
name, inheriting `^SmokeSystem` or `^SparkSystem`, with the numbers of the system and of its particle
in ours, and an image of the smoke's frames. `PlayParticles` puts that actor at the waypoint, owned by
nobody; its trait puts out particles that only the eye sees, from the local random, and the actor goes
when its own time is over, counted in the simulation. Smoke that the wind moves, and keys that no
source explains, are not shown: the lint names a mission that plays such a system.
Rejected: upstream's `FloatingSpriteEmitter`, whose sprites neither slow down nor fade and whose actor
stays; a layer of the world that plays every system by name, which the lint could only check against a
list of its own; and effects shared by the simulation, as gas is, for what changes nothing in the game.
Consequences: the expansion's systems are written, and the first game's missions play those
(docs/design/mission-particles.md, open questions). A spark's light for one frame is not shown.

## D-223 — The player discovers what stands where they explored by their own means (2026-12-22, M9)
Context: the events that wait for the player to discover a carrier or something of a house's asked the
engine whether the player sees it. The engine shows the player all that an ally has, wherever it is,
what an ally's units see and what a superweapon sees that everybody sees, so such a trigger for a
friend's base sprang as the mission began. The original's own missions keep friends' bases waiting
there to be discovered, far from where the player begins, and ModEnc's page on the map events has a
thing discovered as it comes within the sight of something the player owns. Our test maps already have
the player discover what a trigger shows, and what comes where they explored before.
Decision: a thing is discovered once it stands where the player has explored the map by their own
means, and nothing hides it from them, as a cloak would. Those means are what reveals the map to them
of whatever they command, now or since the place last went dark: the sight of units and buildings, of
the cameras of their spy plane and psychic reveal and of the planes that a carrier launches, and their
spy satellite's reveal of the whole map; and what the mission shows them. `MissionDiscovery` keeps a
record of those cells beside the engine's shroud while a trigger may ask, and follows the player's
actors by the world's own events. Each marks what it reveals where and when the engine reveals it
anew, as near as its looks can tell, in the mission's tick, before a darkening and after a jump: as it
comes onto the map, as it moves into another cell or farther than its sight's threshold, and in its
own tick once its range has changed or a move has ended, measured with the engine's own functions from
the same places, which can leave out a sliver at the edge of a sight that measures from a unit's
centre; a thing is found by the cells by which the engine's shroud finds it. The mission's reveals and
darkenings change the record as they change the shroud, and so does a spy who gets into a radar of the
player's; a darkening leaves what each sight revealed at its last look, from where things stand as the
map goes dark, as the engine leaves explored what a sight covers. When a spy of the player's gets into
another house's radar, the engine shows them what that house had explored, which doesn't count, as
that house's sights and its allies' explored it.
Rejected: the distance from the player's things as they stand, which misses what the mission shows and
what the player explored before; a hidden player whose shroud gets only the player's sight, which the
game's lists would show and whose relationships change the game; a record of each source in the
engine's shroud, an engine patch for what the mod measures with the engine's own functions; and a
sight trait of ours in place of the engine's that would tell the record what it reveals, which would
have to replace the engine's on every actor of the rules, of each mission's rules and of what the
import writes, which gives most actors a range of their own. For the spy: the engine's map as the
record's bound, which would let an ally's sight bring back what a spy darkened, and an event of the
engine's shroud, which has none for a darkening but one for the screen that comes a tick late.
Consequences: a friend's base is discovered as the player's scout comes to it. What an ally's units or
another house's superweapon see, and the player sees by them, is not discovered until the player's own
sight or the mission shows it; none of the original's missions asks about a house or a thing that
everybody sees. Nor does what the engine shows by an effect count, as where a nuke strikes. The rule
rests on fog being off in the campaigns, as there what is explored is seen; with fog the record would
have to forget what the player no longer sees. It costs in each tick a look at where each of the
player's actors stands, and the engine's measure again for each that looks anew; the engine is asked
whether it hides a thing only where the player has explored, which for a unit that it hides there
makes an array in each tick, and more for a cloaked one, until the thing is discovered. The record is
let go once no trigger may ask any more; a mission with a trigger that waits for a carrier keeps it to
its end, as a tag may come to a new carrier at any time.

## D-224 — A translucent animation fades in steps that go with its frames (2026-12-22, M9)
Context: the original draws an animation that sets `Translucent` a quarter more see-through with
each quarter of its frames, and one that sets `Translucency` so many percent see-through for as long
as it lasts (ModEnc). The engine's sequences have a constant `Alpha`, an `Alpha` for each frame, or
`AlphaFade`, which fades smoothly to nothing. The import of the effects writes sequences that play a
whole file (`Length: *`) without knowing how many frames it has.
Decision: our `TheaterSpriteSequence` gets `SteppedAlphaFade`, which works the steps out from the
sequence's length as the game loads it. The import writes it for `Translucent`, and a constant
`Alpha` for `Translucency`. It refuses `Translucent` on an animation that loops, even over every
frame, both keys together, and a `Translucency` that the game doesn't know.
Rejected: `AlphaFade`, whose fade has no steps. An `Alpha` for each frame from the import, which
would have to read the frame count of every effect's file. A patch of the engine's sequence, since a
field of our own sequence does it.
Consequences: the effects that the mod had before and that set `Translucent` fade now as the
original's do. An effect that loops with `Translucent` stops the sequences import, as its other
refusals do, until a source says how such an animation fades. How the original splits a number of
frames that four doesn't divide is open (docs/design/mission-pieces.md).

## D-225 — A house plans no building that no rules describe (2026-12-22, M9)
Context: a house's plan can name a building type that the game lists and of which its rules say
nothing. The original then has a type with no rules at all, and no source says what it makes of one.
The dump of a map already lists the buildings that its triggers mean and no rules describe, from the
rules of the map's own game and the map's own, and its triggers that wait for one never fire.
Decision: the dump lists a building that a house plans there too, and `mission_data.py` leaves each
of those out of the plan, saying so. A type that the rules describe and the mod lacks stays in the
plan, so that the lint names it.
Rejected: a type of our own for it, which would have no numbers to import and nothing to copy.
Working it out again in `mission_data.py`, from rules that `build_missions.py` hands it: a second
definition, which would read other rules for a map of the first game than the dump does. Leaving out
every planned building of a type that the mod lacks, as the map's import leaves out such actors: the
plans would no longer show which types are still to come.
Consequences: such a house never puts up that building; the rest of its plan goes up in its order.

## D-226 — The missions' cargo plane takes its look from the rules import (2026-12-22, M9)
Context: the original draws the missions' cargo plane as the type that its section's `Image` names,
and upstream's sequences give the type another model. Which model it is, is a fact of Wenbo's files,
which committed sequences don't type (D-126).
Decision: an `[[actor]]` row of `tools/import/ini_mapping.toml` may name the actors of ours that it
is for (`actors`). The row of `Image` → `RenderVoxels.Image` is for the cargo plane alone, and the
committed sequences keep upstream's model for it, which the import overrides.
Rejected: following `Image` for every type, which would change the look of units that our sequences
draw right today, each a change of its own to check by eye. The model typed into our sequences
(D-126). An import of models of its own, for one unit.
Consequences: without the import the plane has upstream's model. The fidelity report compares such a
row for its own actors alone.

## D-227 — Wenbo's two skirmishes move from M5 to the end of the Mac version (2026-12-23, M9)
Context: M5's acceptance is met: the rules diff, the combat checks and the four-player game. Its plan
also asks Wenbo to play two skirmishes, judge whether they feel like Yuri's Revenge and have his notes
filed as issues before it closes. On 23 December he said he will play once everything is finished.
Decision: M5 closes now. His two skirmishes, and the issues from his notes, become a step of M11's
final check, beside his trial of the app in a second Mac account, when the campaigns, the HD art and
the finished app are all in one place.
Rejected: keeping M5 open until he plays, which leaves a finished milestone marked as in progress for
weeks; dropping the play-test, which only he can judge.
Consequences: what his notes find is fixed in M11 or later, not in M5's branches, which are merged.
*Superseded by D-248*, at his word: the skirmishes and the trial run by themselves.

## D-228 — A psychic's takeover is an attack that does no harm (2026-12-23, M9)
Context: in the original a psychic takes a unit over with a shot. A mission can be won as a house of
the player's attacks a carrier and lost at the carrier's first damage, so that the player has to take
it over unharmed: the takeover has to count as an attack and not as damage. Our player raised only the
carrier's loss to whoever took it over, and only damage was an attack.
Decision: as a controller takes a carrier over, its tag hears first that it was taken over by
the controller's house, as its first owner's (`Occurrence.Controlled`), then the loss. The events of
an attack, `AttackedBy` and `AttackedByAnyone`, hear the takeover; those of damage don't. The
mission driver brings such an attack about with a psychic of that house, not with its tanks, where
the carrier's tag would have the player lose as it is damaged (`Unharmed` in the plan).
Rejected: a tag that looks at an attack before damage: the takeover did no damage, so it never was an
attack. A takeover as an attack, with damage measured by the health that a moment records: tests
and other code make moments of attacks without health, and an occurrence of its own says it
plainly. An engineer's capture as an attack as well: he comes in, he doesn't fire. The psychic
dominator's takeover as one: it is no shot at the carrier. Tanks as for any other attack, which
end such a mission at their first hit.
Consequences: a trigger that waits for an attack on a unit that a psychic takes over springs once
more than before. A shot that takes nothing over, at a carrier that can't be controlled or at a
controller who is full, is no attack.

## D-229 — A goal that the original never gives comes with the goal before it (2026-12-24, M9)
Context: a mission's goal file names the triggers of the original that give each goal and that reach
it. In one mission the only trigger that gives a goal starts asleep, and no trigger, team or script of
any difficulty wakes it: the original never gives that goal, though a later trigger reaches it. Given
by that trigger, the goal never comes, the goal book can't reach it, and the driver finds it
unreachable, as it must: a chain that leads to a goal must not be broken.
Decision: such a goal is given by the trigger that reaches the goal before it, so that the player
has it from the moment it matters until the original's trigger reaches it. A comment in the goal file
says why. The driver's test stays as strict as it was: a goal's trigger that nothing makes spring
still fails a run to win.
Rejected: giving the goal from the start, beside a goal that comes first in the mission's own order.
Leaving it out: the original has its text and the trigger that reaches it, so it is one of the
mission's goals. Exempting from the driver's test a goal whose trigger nothing wakes: that is the
very break the test is there to find, and the next such goal would pass unseen.
Consequences: the player sees one goal that the original's map would never have shown; its text and
its end are the original's.

## D-250 — The iOS spike runs now, beside the last campaigns (2026-12-22, M12)
Context: CLAUDE.md §3 and PLAN.md put the Mac first: M12, the iOS spike, was to start after M11, once
the Mac version was complete. On 22 December M0 to M4, M7 and M11 were merged, M5, M6 and M8 were being
merged, and M9 and M10, Red Alert 2's two campaigns, were the Mac's last large work. Two weeks had
passed since the work began, and Wenbo wanted iOS under way: "you can start the ios version in
parallel".
Decision: M12 runs now, in a session and worktree of its own (`build/worktrees/m12`), beside M9 and
M10, by the parallel tracks' rules: its own numbers (D-250 to D-269, engine patches 0120 to 0129,
delegation tasks 12000 to 12999) and the shared machine lock. The Mac milestones keep their order and
their claim on the lock and the local models; M13 still waits for M12's report and Wenbo's go.
Consequences: M12 builds on the engine and the mods as `main` has them when it starts, and merges `main`
in again before its pull request. What it changes for every platform (engine patch 0120) is small and
leaves the Mac's behaviour as it was. The Mac stays first in what M12 must not break: its build, its
.NET 6 toolchain and its tests.

## D-251 — The iOS app is built by .NET 10 on Mono, beside .NET 6 for the engine (2026-12-22, M12)
Context: the engine targets `net6.0`, and every milestone builds it with the .NET 6 SDK. .NET 6's iOS
workload stops at Xcode 14, and this Mac has Xcode 27.3, whose SDK the simulator runtime and the signing for
Wenbo's devices need. CLAUDE.md §2 makes the .NET version Wenbo's call; he said yes on 22 December.
Decision: the .NET 10 SDK 10.0.405 and the iOS workload set 10.0.405.2, made for Xcode 27.3, are installed
beside 6.0 in `~/.dotnet`. Only the iOS host, `platform/ios/YRHost` (`net10.0-ios`), builds with them,
picked by `platform/ios/global.json`; the repository's `global.json` keeps the engine, the mods and the
tests on 6.0. The host references the `net6.0` assemblies that `make` builds, and runs them on Mono: every
assembly compiled ahead of time, the interpreter kept for code made at run time, and trimming off.
Rejected: moving the engine to .NET 10, an engine-wide change (projects, analyzers, CI) that the spike doesn't
need while the Mac's milestones build on 6.0; .NET 11, which moves iOS to CoreCLR, new in that release; and
Native AOT, which trims and has no interpreter, while the engine creates traits and widgets by reflection
from names in its YAML.
Consequences: two SDKs on the Mac, and the iOS build needs the network the first time for the workload's
packages. A new Xcode needs the workload set made for it, so an Xcode update can stop the iOS build until
the matching set is installed.

## D-252 — A host gives the engine the assemblies it has built in (2026-12-22, M12)
Context: the engine loads the assemblies that a mod's `Assemblies:` names, and the renderer's
`OpenRA.Platforms.<Name>.dll`, from files in its binary folder, each into a load context of its own
(`ObjectCreator`, `Game.CreatePlatform`). iOS runs only code that was compiled into the app and signed with
it: the app's assemblies are compiled ahead of time and loaded in the default context, and a file loaded
into another context would have no compiled code (docs/design/ios-spike.md).
Decision: engine patch 0120 adds `Platform.BuiltInAssemblies`, a map from those file names to assemblies,
which a host sets before the game starts. When it is set, both places take their assemblies from it and
read no file; a name it lacks raises a `FileNotFoundException` that names the file, as a missing file does.
Unset, the engine loads from files as before, so the Mac is unchanged.
Rejected: a load context of our own that hands back the app's assemblies, which would load each a second
time beside the default context's copy, the duplication `ObjectCreator`'s comment warns of; replacing
`ObjectCreator` from the host, which `ModData` creates itself, so it would need a larger patch or a copy of
the engine's mod loading; and a list of assemblies in the engine, which is the host's to know. No mod-side
alternative exists: both loads happen in the engine before any mod code runs.
Consequences: the iOS host maps the four assemblies of `yr`'s manifest and the Metal renderer's. A mod
that names another assembly must be added to the host's map, and the host says which is missing.

## D-253 — The iOS app's native libraries are frameworks named as the DllImports ask (2026-12-22, M12)
Context: the engine and its bindings call five native libraries by DllImport name: `SDL2`, `soft_oal`
(OpenAL Soft), `freetype6`, `lua51` and `yrmetal`, the Metal renderer's Swift layer. On the Mac they are
dylibs beside the assemblies. An iOS app carries native code either linked into its executable or as signed
frameworks in its `Frameworks` folder, the form that Apple's and .NET's tools build, embed and sign.
Decision: the scripts in `platform/ios/native/` build each library from its pinned source release as a
dynamic framework whose binary has the DllImport's name (`SDL2.framework/SDL2`, …) and join its device and
simulator slices into an `.xcframework`. The app embeds the five, and the host installs a `NativeLibrary`
import resolver on each binding assembly that maps a name to `Frameworks/<name>.framework/<name>`, so the
lookup doesn't depend on the runtime's probing rules. SDL 3 comes as a sixth framework, which `SDL2`
loads itself (D-254).
Rejected: linking all five statically into the executable and binding them as `__Internal`, which needs a
resolver as well, since the bindings (SDL2-CS, OpenAL-CS, Eluant) are third-party code whose names we don't
change, and leaves every function the engine calls at the mercy of the linker's dead stripping; the Swift
layer would also bring the Swift runtime's link flags into the .NET build. A framework keeps its exports as
its own build made them, and each script checks after the build that a sample of the functions the engine
calls is exported, the Metal layer's script every function its header declares.
Consequences: six frameworks to load at launch and to sign; a library that the engine asks for under a new
name needs a script and a line in the host's list of frameworks.

## D-254 — The iOS app runs SDL 3 under sdl2-compat for UIKit's scene life cycle (2026-12-22, M12)
Context: an app built with the iOS 27 SDK must run UIKit's scene life cycle, or it doesn't launch (Apple's
TN3187), and .NET's iOS SDK refuses to build one whose `Info.plist` has no scene manifest (MT7199). The
engine calls SDL 2 through `SDL2-CS`, and SDL 2, only maintained now, has no scene support. SDL 3 has it
since 3.4.0.
Decision: the iOS app carries SDL 3.4.22 and, as its `SDL2.framework`, sdl2-compat 2.32.76, SDL's own
implementation of the SDL 2 API on SDL 3; its `Info.plist` names SDL 3's scene delegate. sdl2-compat had
never been built for iOS, so `platform/ios/native/patches/sdl2-compat-ios.patch` makes it build there and
find SDL 3 in the app's `Frameworks` folder (docs/design/ios-spike.md). The Mac keeps SDL 2.
Rejected: SDL 2 with SDL 3's scene support backported, about 240 lines of SDL's UIKit layer that every
later iOS fix would have to follow by hand; moving the engine to SDL 3, an engine change beyond a small
patch and Wenbo's call (CLAUDE.md §2); and an app delegate of our own with SDL kept out of UIKit, which
would take over the window, input and view handling that the engine gets from SDL.
Consequences: the Mac and iOS run different SDLs, so a behaviour that differs between SDL 2 and
sdl2-compat shows only on iOS; each SDL call on iOS passes through one more function. The patch is ours
until upstream builds sdl2-compat for iOS; its fixes are of the kind upstream takes.

## D-255 — On iOS a map folder shows the maps it holds at startup (2026-12-22, M12)
Context: the engine's map cache watches each folder that a mod's `MapFolders` names with a
`FileSystemWatcher`, so that maps added, changed or deleted while the game runs appear at once
(`MapDirectoryTracker`). .NET has no `FileSystemWatcher` on iOS: its constructor throws a
`PlatformNotSupportedException`, and the first run on the simulator stopped there as the mod loaded.
Decision: engine patch 0121 lets `MapCache` go on without a watcher for a folder where the platform can't
watch one. On iOS each folder then shows the maps that it holds when the game starts; the Mac is unchanged.
Rejected: a mod-side fix, which doesn't exist: the cache creates the watchers for every folder, the mod's
own and the player's, before any mod code runs, and `mod.yaml` is the same on every platform; and a test of
`OperatingSystem.IsIOS()`, which would name one platform where the runtime itself says which ones can't
watch.
Consequences: on iOS a map that reaches the player's folder while the game runs, such as one copied in
through the Finder, shows after the next start.

## D-256 — On iOS a game starts without compacting the large object heap (2026-12-23, M12)
Context: once a game has loaded, `Game.StartGame` has the garbage collector compact the large object heap,
so that the garbage of loading leaves no holes in it. Mono, which runs .NET on iOS, never moves a large
object: setting `GCSettings.LargeObjectHeapCompactionMode` throws a `PlatformNotSupportedException`
there, and on the simulator it kept the shell map, the first game, from starting.
Decision: engine patch 0122 sets the mode where the runtime takes it; on Mono the collection runs without
it. The Mac, on CoreCLR, is unchanged.
Rejected: a mod-side fix, which doesn't exist: the call is in the engine's game start, before any code of
the mod runs; and CoreCLR on iOS, which can compact, and comes only with .NET 11.
Consequences: on iOS a long session's large objects may leave memory fragmented where the Mac's are
compacted; the spike measures the memory of one skirmish, not of a session of many games.

## D-257 — The iOS host is C# that calls only .NET and SDL (2026-12-23, M12)
Context: D-014 makes all of our Apple-native code Swift and names the iOS host app among it. .NET's iOS
SDK builds an app around a managed `Main`, with a native launcher of its own making that starts the runtime
(D-251), and SDL runs UIKit's application and scene delegates (D-254). What is left for the host is to
start SDL, tell the engine where its files are and how large the screen is, and run it. Its first form
asked Foundation and UIKit, through .NET's bindings, for the Documents folder, the frameworks folder and
the screen's size.
Decision: the host stays C#, `platform/ios/YRHost/Program.cs`, and calls no Apple API itself: .NET gives
it `Documents/` (`Environment.SpecialFolder.MyDocuments`) and the app's folder (`AppContext.BaseDirectory`),
and SDL gives it the screen's size. Our Apple-native code stays Swift behind a C API, as D-014 has it:
the Metal layer now, and a C function of that layer for whatever Apple API the host may need later.
Rejected: a Swift host that starts the runtime itself, which would replace the launcher that .NET's SDK
generates, signs and keeps in step with each Xcode, for a few lines that need no Apple API; and calls into
UIKit through .NET's bindings, which are Apple-native code outside Swift.
Consequences: of D-014's list, the iOS host app holds no Apple-native code now; CLAUDE.md §7 still names
it among the Swift parts, which the M12 report puts to Wenbo. An app's own folder and its Documents are
found the same way on the device and in the simulator.

## D-258 — iOS builds start from scratch (2026-12-23, M12)
Context: .NET's iOS SDK builds an app incrementally, judging by file dates, and `build-app.sh` kept the
app's output between builds, as the SDK's stamps of what it has signed in `YRHost/obj` must go with it.
The engine's assemblies in `engine/bin` don't keep to file dates: `make check` builds the engine in Debug
into that folder, and `make` puts the Release build back with the older dates its files have in
`obj/Release`. The first signed device build, on top of an unsigned one from hours before, kept that
build's module of `OpenRA.Game`, compiled ahead of time against the Debug assembly, and that assembly in
the app, while it compiled the generic code that all assemblies share and the yr mod's module against the
Release one. Mono checks the identity (MVID) of each assembly a module was compiled against, and aborted
as the app started: a dependency "cannot be found or it is out of date".
Decision: `build-app.sh` deletes the target's output and its runtime's folder in `YRHost/obj` before each
build.
Rejected: keeping incremental builds and starting afresh only when the contents of `engine/bin` change,
which is more code for no gain, as a device build compiles the shared generic code and runs LLVM over it
again after any change, most of its twenty minutes (the incremental build took 20 minutes, the first full
one 18); and having `make` give the files in `engine/bin` new dates, which changes the Mod SDK's build for
one consumer of it.
Consequences: every simulator build takes its minute and a half, and every device build its twenty
minutes, as before.

## D-259 — A device plays M12's unit order through XCUITest, with the game as the app under test (2026-12-23, M12)
Context: M12's acceptance asks for units that move when ordered on a real device. `devicectl` installs,
starts and photographs an app but can't touch its screen, and a person's taps can't be run again.
XCUITest's taps reach an app as a finger's do, but Xcode installs UI tests on a device only with an app
under test that its project builds, and the game is built by .NET's SDK. A free team may register ten
app identifiers a week, and Xcode can't register one while the Mac's screen is locked, as it can't read
the Apple account from the keychain then.
Decision: `device-test.sh` writes a project whose app under test is an empty stand-in with the game's
bundle identifier, which signs with the game's profile; it builds the tests, puts the game in the
stand-in's place and runs them without building, so that the run installs the game. The test starts the
game on a map, taps the MCV and the ground, and keeps the screen from before and after.
Rejected: an empty app under test with an identifier of its own, beside which the tests drive the game by
the game's identifier: it costs an identifier, which Xcode registers only while the Mac is unlocked;
WebDriverAgent or idb, tools from outside Apple that work through XCUITest too; and asserting where the
unit went, which the test can't read from a view that Metal draws without a hook in the game that tells
it, more than the spike needs.
Consequences: a second app, the runner, stays on the device beside the game; the device needs UI
Automation on in its Developer settings; a person compares the two screens.

## D-260 — M13e measures the devices from inside the app, under the engine's benchmark (2026-12-24, M13)
Context: PLAN's step 4 asks for 60 frames a second in a mid-game skirmish on Wenbo's devices, 30 on low battery,
and memory measured against the iPhone's limits, and M13's acceptance wants the numbers in the report. The engine's
benchmark mode writes its times on the CPU by tick, which leave out the presenter's pacing and the memory that iOS
counts against an app.
Decision: the scene is the `perf-skirmish` map (D-027), run in the engine's benchmark mode by an XCUITest that
`device-test.sh` starts (`PerformanceTests`). While `Launch.Benchmark` is set, the iOS host writes
`<prefix>device.csv` beside the engine's series: each second, the frames that the engine drew (`Game.RenderFrame`),
and from the Swift services (`yrs_read_device_load`) the app's footprint, the memory left to it before iOS ends
it, the thermal state and Low Power Mode. `tools/perf/device_summary.py` sums up three windows: the early game (the
first three minutes), the mid-game (minutes 5 to 8) and the late game (the last three).
Rejected: Instruments' traces, read by hand; `XCTMemoryMetric`, memory alone; the engine's performance text, on
the screen only; a frame count in the Metal presenter, which the engine's own count makes needless.
Consequences: the runs need the devices connected and unlocked, with Auto-Lock set to Never, as the life-cycle check
leaves a device alone for ten minutes. Low Power Mode, which no test can switch, is recorded, and its cap shows in a
run that Wenbo switches it on for.

## D-261 — An automated skirmish by touch stands in for Wenbo's own (2026-12-24, M13)
Context: M13's acceptance is that Wenbo plays a full skirmish on his iPhone and iPad with no keyboard or mouse. On
24 December he asked for tests to do it instead: "Can you automate these tests? I don't want to play myself".
Decision: `touch-skirmish`, a test map, holds a short skirmish: the player's MCV and a purse, an enemy's reactor
with no AI on the same screen, and short build times. `SkirmishTests` plays it by touch alone on both devices: it
deploys the MCV, builds a power plant and barracks and places them, sets the barracks' rally point and trains
soldiers, sends the app to the background and back, then selects the soldiers with a box and sends them against
the reactor until the game declares the victory. The map's script writes each step's verdict to `lua.log`, as
M13b's touch test does. With the frame rate and memory of the four AIs' game (D-260), it stands for the full
skirmish.
Rejected: a skirmish against an AI, whose moves differ from game to game, so that taps planned ahead miss, and whose
defeat takes far longer than a test should.
Consequences: the test proves each step of a skirmish by touch, not a long game's play; D-260's run carries a long
game's load.

## D-270 — The engine measures an SDL window in points on iOS as on macOS (2026-12-23, M13)
Context: on iOS the engine drew at one pixel per point and the drawable stretched the frame two or three
times, so text and the UI were soft (M12's risk 1). SDL measures windows and the positions of input events
in points on macOS and iOS alike, but the engine takes a window's scale from its drawable, and keeps input
positions in points, only where its platform is macOS, and on iOS its platform is unknown.
Decision: engine patch 0130 gives the SDL window a flag for "measured in points", true on macOS and iOS,
and uses it where the window's scale is set, where input positions are scaled, and where the hardware
cursor is doubled on dense screens, which only a window measured in pixels needs. Taking the scale again
as the window changes size, and the workarounds for macOS's legacy full screen, stay macOS-only: an iOS
app's screen keeps its density, and its window keeps its size.
Rejected: reporting iOS as macOS, which would also bring those workarounds, which turn the dense screen
off, and the macOS ways of opening folders and links; and scaling in our Metal platform, which can't
change the scale that the engine's layout and fonts take from the window.
Consequences: layout still counts in points, so nothing changes size; fonts and the UI are drawn at the
screen's density. The world's buffer keeps its own resolution; only the drawables grow.

## D-271 — iOS shows at most 60 frames a second, 30 in Low Power Mode or while hot (2026-12-23, M13)
Context: the engine's frame limiter is off by default and VSync on, so the display set the frame rate: 60
on an iPhone, 120 on a ProMotion iPad. PLAN.md asks for 60 in a mid-game skirmish and 30 on low battery,
and M12's risks ask whether to opt in to 120 Hz on the iPhone.
Decision: on iOS the Metal layer's window presenter presents each frame at least a sixtieth of a second
after the last, or a thirtieth in Low Power Mode or at a thermal state of serious or critical, which it
reads once a second. No `CADisableMinimumFrameDurationOnPhone`: 120 Hz isn't offered.
Rejected: the engine's frame limiter, a saved setting that would keep a value lowered for Low Power Mode;
a display link that drives the frames, where the engine runs its own loop; and 120 Hz, since the
simulation ticks 25 times a second at the default speed and more frames would only smooth scrolling, at
up to twice the energy.
Consequences: the engine draws at least once per tick, so at 30 frames a second speeds faster than "fast"
run slower in Low Power Mode; the default speed (D-245) keeps its pace. The Mac is unchanged, and so is
the simulator, whose Metal can't hold a frame back: frame rates are measured on the devices.

## D-272 — The iOS app's own Swift layer, a framework beside the Metal layer's (2026-12-23, M13)
Context: the app must keep the game's archives out of backups, set up its audio session and keep OpenAL's
output going across interruptions, and ask for time to save as it leaves the screen. All are Apple APIs,
which the C# host doesn't call (D-257).
Decision: a second Swift package, `platform/apple/services`, built as `yrservices.framework` and called by
the host through the C header `yrservices.h`. It links OpenAL Soft's framework to pause and resume its
device (`ALC_SOFT_pause_device`). `common.sh` builds both Swift packages' frameworks with one function.
Rejected: adding these to the Metal layer, which is the renderer and is also the Mac's; finding OpenAL's
functions at run time, which a link checks at build time; and .NET's own iOS bindings, against D-257.
Consequences: the audio session's state machine and the backups' mark are tested on the Mac with `swift
test`; the iOS-only glue is checked on the simulators and the device.

## D-273 — A single-player game is saved as the iOS app leaves the screen and resumed at the next start (2026-12-23, M13)
Context: iOS suspends an app in the background and may end it there without warning; PLAN.md asks for an
autosave in the background and a restore on relaunch. OpenRA saves a game as its orders, which the
server writes and the client hears of as `GameSaved`.
Decision: the host watches SDL's app events. As the app resigns active it asks iOS for background time,
and the world trait `ResumableGame`, through the state machine `TimeAway`, saves the game as
`autosave.orasav`, pauses it unless the player had, and marks the save once it is written, when the host
gives the time back. As the app becomes active
again, the game it saved goes on and the mark goes. At a start without a game in the launch arguments,
a marked save is loaded once the menu's map has loaded, the mark deleted first.
Rejected: saving only on entering the background, which leaves a locked phone little time; a launch
argument for saves, an engine patch where a call once the menu's map has loaded does; and loading the
autosave by itself when a game's loopback connection dies in the background, which nothing here can
test: the autosave stays in the Load menu.
Consequences: resuming plays the game again from its start, as every OpenRA save does, which takes time
in a long game; the Mac carries the trait unused; the state machine is tested with NUnit, apart from the
world.

## D-274 — Touch follows the scheme Wenbo approved, read from SDL's finger events by a gesture recognizer in C# (2026-12-23, M13)
Context: M13 makes the skirmish playable by touch, and PLAN.md asks for the scheme to be approved before
it is built. M12 let SDL turn one finger into a mouse, which gives no camera, zoom, hold or deselect.
Decision: the scheme of `design/touch-controls.md`, which Wenbo approved on 23 December with its three
choices as proposed: a press and hold on the map opens a ring of four commands, one finger dragged on the
map draws a selection box, and a two-finger tap deselects. On iOS SDL stops making mouse events of
touches; a gesture recognizer in C# takes the finger events out of SDL's queue and gives each gesture as
the mouse input, or the context-menu key, that it stands for, so that the engine's own widgets do the
rest.
Rejected: UIKit's gesture recognizers, which would fight SDL over every finger, split a gesture's timing
between Swift and C#, and can't be tested on the Mac; touch events handed to every widget, a large engine
patch where mouse input and one key say everything the gestures mean.
Consequences: the recognizer is pure logic, tested with NUnit by scripted touches; a mouse, trackpad or
keyboard on an iPad never passes through it; the ring of commands and the control-group strip are widgets
of `OpenRA.Mods.YR`.

## D-275 — A finger drags a list through engine patch 0131 (2026-12-23, M13)
Context: On a touch screen a list is scrolled by dragging its items, but an OpenRA scroll panel can't be:
an item takes a press before the panel sees it, and the moves that follow, so a finger dragged over a
list moves nothing, and the scroll bar's thumb is too small for a finger. The settings, the lobby, the
map chooser and the save browser are all such lists.
Decision: patch 0131 makes `Widget.HandleMouseInputOuter` virtual and gives `ScrollPanelWidget` a switch,
`ScrollByDragging`, that the iOS host turns on. A panel with more than it shows then holds back a press
on its items: a drag up or down past the engine's scroll deadzone scrolls the list, and a release before
it, or a drag across, gives the item the press and then what followed, so a tap clicks and a slider's
thumb still slides. A touch tap comes as a press and a release together, so holding a press back never
delays one.
Rejected: a panel of the mod's own, for which every list of the engine's and the ra2 mod's chrome would
have to be replaced; a recognizer that knows the widgets and turns a drag over a list into wheel steps,
which would make the platform depend on the mods' widgets and move the list in steps, not with the
finger.
Consequences: with the switch off, as on the Mac, nothing changes. A mouse on an iPad drags lists too,
and clicks an item when it is released rather than when it is pressed.

## D-276 — The touch test map reaches the app through its user maps, for one run (2026-12-23, M13)
Context: M13b's gestures are proved on the touch test map, whose Lua checks what each gesture orders, but
the app's bundle leaves the test maps out (`game-data.sh`), so that a player never finds them among the
missions, and the bundle is signed and read only. XCUITest can't read the game's view, which Metal draws,
and the engine saves at every start the settings that launch arguments change, such as the zoom that the
test needs to know where the units stand.
Decision: `device-test.sh TEAM DEVICE TouchTests` puts the map into the game's folder of user maps in its
Documents for the run, keeps the game's settings aside and puts them back after it, and reads the map's
verdicts back from `Logs/lua.log`. On a simulator the folder is this Mac's; on a device `devicectl`
copies to and from the app's container, and as it removes nothing, the map's folder is emptied after
the run. The lobby's tests, `KeyboardTests` and `ListTests`, also keep aside the skirmish lobby that the
engine saves at each change in it (`skirmish.yr.yaml`), with an empty file in its place for the run, which
the engine takes for no lobby saved: they start from the engine's own lobby, and Wenbo's comes back after.
Rejected: a build of the app that keeps the test map, which would test another bundle than the one that
Wenbo plays; leaving the map, which would show among his missions; the private XCTest classes that
synthesize any touch, which could also play the two-finger drag, but which a new Xcode may change.
Consequences: on a device an empty folder of maps stays, which the engine skips at each start with one
line in `debug.log`. The two-finger drag, which XCUITest's public API can't make, is tested by NUnit, by
the simulator's two fingers by hand, and by Wenbo on his devices. (D-281 corrects the device's part: what
empties a folder there empties the whole container.)

## D-277 — The touch window reads its fingers from an SDL event watch, and the keyboard follows touches (2026-12-23, M13)
Context: the review of M13b found that a finger's lift could be lost. The touch window took the fingers out of
SDL's queue after its own pump, but SDL pumps again on the engine's first poll of the frame, and the engine
throws away every finger event that it finds; SDL 2's compatibility layer also drops the event of a touch that
iOS cancels. A lost lift left the recognizer waiting for that finger, and every gesture after it with it. The
review also found that the keyboard, which followed the engine's keyboard focus, came up uninvited: the lobby's
chat field takes the focus as the lobby opens.
Decision: an SDL event watch, an `UnmanagedCallersOnly` method passed as a function pointer, copies each finger
event as SDL queues it, in whichever pump; once a frame the window gives the recognizer SDL's list of the fingers
on the screen, and a counted finger that has gone ends its gesture as a cancel does. The keyboard comes up for a
press that lands on the widget with the keyboard's focus once the engine has handled it, for a release or a move
that gives the focus to a widget it lands on (a list that a finger drags holds the press on its items back until
then), and for a key that gives a widget the focus; it goes down for any other press, for the return key, or when
that widget loses the focus. The engine's focus itself is left as it is.
Rejected: a delegate passed to SDL2-CS's `SDL_AddEventWatch`, which native code on iOS calls through Xamarin's
`MonoPInvokeCallback` mark, which the Metal platform doesn't reference; patching SDL 2's compatibility layer to
pass the cancel on, a native fork for one event; clearing the engine's focus when a field takes it unpressed,
which would take an iPad's hardware keyboard away from the field until it is tapped.
Consequences: a text field that the engine focuses by itself shows no on-screen keyboard until it is tapped, and
takes no typing from an iPad's hardware keyboard either until then, since iOS gives text only to a field that takes
it; its keys, such as return, still reach the engine.

## D-278 — On iOS the game is drawn inside the screen's safe area, with black around it (2026-12-23, M13)
Context: the approved touch scheme (D-274) says that nothing is drawn under the Dynamic Island or an iPhone's
rounded corners, and the iPad's home indicator takes the bottom of its screen too. The engine lays out the
world's view and the chrome in one space, the window's.
Decision: `TouchWindow` reports UIKit's safe area as the window, from insets that the app's Swift layer reads,
and moves the fingers' and the mouse's positions by them; the Metal layer's window pass draws the engine's
frame into the safe area's rectangle of the drawable, cleared black first (`design/adaptive-ui.md`).
Rejected: the world to the screen's edges with only the chrome inside, as many games do, which needs two
spaces in the engine and draws under the island; substitutions such as `SAFE_LEFT` that every widget sees, an
engine patch that leaves the world under the island as well.
Consequences: the game loses the insets' width on each side of an iPhone and their height at the bottom; no
engine patch; nothing changes on the Mac, whose insets are zero. *Superseded by D-285*, at Wenbo's word: the world
fills the screen, and only the UI keeps inside the safe area.

## D-279 — A screen under 600 points high takes the compact layout, said in chrome YAML (2026-12-23, M13)
Context: the iPhone's safe area, about 380 points high on the smallest of Wenbo's devices and the simulators, is
smaller than any screen the engine's windows were laid out for; the iPad's isn't. The widget loader refuses a
widget id that two chrome files define, so yr can change common's or ra2's chrome only by taking whole files.
Decision: a layout is compact when `WINDOW_HEIGHT`, the safe area's height over the UI scale, is under 600, and
chrome YAML says so in the layout expressions, which have no conditional but count a comparison as 1 or 0:
`26 * (WINDOW_HEIGHT >= 600) + 44 * (WINDOW_HEIGHT < 600)`. yr takes its own copies of the files it lays out
again, ra2's in-game player chrome in M13c1 and the menus on a skirmish's path in M13c2; on a screen that isn't
compact they keep the upstream positions and sizes. M13c comes in those two PRs, as one would pass 3,000 lines.
Rejected: a layout by the device's model, which a new device or another UI scale would break; laying the
iPhone's widgets out again in C# at run time, which the chrome YAML can say; an engine patch that merges chrome
files or picks variants of a widget by the screen, where copies in the mod do; one that adds a conditional to the
expressions, which say the same with what they have.
Consequences: on an engine update yr's copies need the upstream files' changes brought over by hand; the
design note lists the copies and where each came from.

## D-280 — The iPhone's drawer shows the sidebar's two parts side by side, and doesn't slide (2026-12-23, M13)
Context: ra2's sidebar is fixed art, a top part over the production, at least 541 points high; the iPhone's
safe area is about 380. Its power meter places its bars on the screen by its own bounds, outside its parent's,
and the engine only lays widgets out once. ra2's command bar is a strip of icons over one picture of the bar.
Decision: on a compact screen the two parts stand side by side at the right edge, 468 points wide, in one
container that the drawer shows while open and hides while closed. A rail with the game's menu and the drawer's
tab moves to the open drawer's edge, and the control-group strip, which reaches under the open drawer, hides
while it is open. ra2's own command and stance buttons are laid out again by the compact rule, 44 points each;
their picture hides, and ra2's dark tooltip panel stands behind them.
Rejected: one column, which doesn't fit; a drawer that slides by moving its container, which would leave the
power meter's bars on the map; copies of the command bar and stance bar for the iPhone, which would repeat twelve
buttons' YAML; a smaller UI scale on the iPhone, which would shrink its targets under 44 points.
Consequences: the open drawer leaves about 190 points of the map beside the command column on the smallest
iPhone; it closes by itself as a placement starts. A hidden sidebar takes no keys, so a keyboard's production
hotkeys work on the iPhone only with the drawer open. It goes on ticking while hidden, as a
`TickWhileHiddenContainer`, since its ticks play the radar's and the cash counter's sounds.

## D-281 — On a device the touch test removes no file, and empties its map's map.yaml after it (2026-12-23, M13)
Context: the first two runs of M13b's touch test on Wenbo's iPhone left the game with no files: each started
on the screen that asks for the content, and the game's data container was empty after it. A probe on the phone
showed why: `devicectl device copy to` with `--remove-existing-content`, which `device-test.sh` passed
to put the map in and to empty its folder after (D-276), empties the game's whole container wherever it is
pointed, its game files, settings and saves with it. The simulators, whose container is a folder of this Mac's,
never ran that path.
Decision: on a device `device-test.sh` copies over what is there and removes nothing: a copy of the map's
folder replaces its files in place, as a probe showed. After the run it empties the map's `map.yaml`, and the
engine, which passes over a map that doesn't load, shows it nowhere; the next run copies the map in again.
Rejected: leaving the map whole, which would show among Wenbo's missions; a launch argument with which the game
deletes the map itself, which would put test code in the app that he plays.
Consequences: on a device the map's folder stays with an empty `map.yaml`, which the engine logs once at each
start as a map that failed to load. The game's files, settings and saves survive a run, as a run after the fix
showed. Each run leaves its replay, which every local game records: it shows in the replay browser, which can't
play it without the map.

## D-282 — The host asks for Wenbo's pick, a UI scale of 125 %, at an iPad's first start (2026-12-23, M13)
Context: PLAN's step 2 scales the chrome from the screen's points, and the touch scheme left the UI scale to
Wenbo's pick from screenshots. The engine resets a scale above 1 that leaves the safe area, divided by it, under
1024 by 720 points (`MinEffectiveResolution`): that leaves 1 or 1.25 on a 13-inch iPad, and 1 alone on the smaller
iPads and the iPhones. Wenbo picked 1.25 for the iPad.
Decision: the iOS host adds `Graphics.UIScale=1.25` to the engine's arguments when no settings are saved yet and
the screen isn't compact (D-279's 600 points). The engine saves it with the first start's other settings, and the
settings menu changes it from then on. Where 1.25 leaves the safe area too small, the engine's load screen drops
it to 1 before any of the UI is laid out, as it does for a scale set by hand; only the load screen's first frame
is drawn at 1.25.
Rejected: the argument at every start, which would undo the settings menu's change; the host computing which
iPads allow it, which would repeat the engine's limit before the window knows its safe area; a new default in the
engine's settings, an engine patch that every platform would take.
Consequences: a 13-inch iPad's chrome starts at 125 %; the smaller iPads' and the iPhones' at 100 %, at iPadOS's
default display zoom. The settings panel's reset sets the engine's default, 100 %; only deleting the settings
brings 125 % back. The touch and lobby tests ask for 1: a device whose first start is one of them keeps that
test's settings, and so 100 %, as the test can't remove a file from a device (D-281), and there the settings menu
sets 125 %. M12's unit-order test asks for no scale and plays at the device's.

## D-283 — The menus on a skirmish's path take compact layouts in yr's copies of their files (2026-12-24, M13)
Context: the main menu, the first start's prompts, the lobby, its map chooser, the settings, the game menu and
the game's info window are taller or wider than an iPhone's safe area, 750 by 381 points at the smallest, or
stand partly off its left edge; Wenbo's iPhone showed the main menu and the lobby cut off. The observer's view,
which takes the player's place at the end of every game, has statistics up to 760 points wide beside a radar
250 wide, which they cover on any screen under about 1020 wide. D-279 lays the game screen out by the compact
rule in yr's copies of whole chrome files.
Decision: yr copies the twelve files that hold those windows and gives each widget that moves both layouts in its
bounds, as D-279 does. On a compact screen the lobby, the map chooser and the settings fill the safe area; the
prompts and the info window take its height less 20 points; the menus stand 20 points from its left edge. Buttons
and tabs on that path are 44 points high where their window has the room. The lobby shows its map only with its
options (`CompactLobbyMapLogic`), so that the players' rows, 661 points wide, take the screen's width, and hides
its chat and title; the main menu hides the player profile, which covers its first button. The observer's view
stands its radar, the view's selector and its timer in a column at the right, 200 points wide, and its tables and
graphs take the width they need above the timer. On any screen a table or a graph that shows over the radar or the
selector hides it (`HideWhileCoveredLogic`), as only one of them can show there. On iOS a tap on its minimap moves
the view, as a tap on the player's does (`MinimapTouchWidget`).
Rejected: a smaller UI scale for the menus, 0.64 to fit the lobby, which would leave 9-point text; an engine patch
that merges a mod's chrome over common's, an engine change for a layout; a fourth lobby tab for the map, as the
lobby's panel is LobbyLogic's private state; 44-point dropdowns in the lobby's rows, which keep a square as high
as themselves for their arrow; the observer's statistics beside the radar on a phone, which would leave them 400
points for tables up to 760 wide.
Consequences: an engine update brings the twelve files' changes over by hand. The controls inside lists (the
lobby's rows and options, the settings' rows, the map filters), the info window's tabs and the dialogs' buttons
keep 25 points; the game menu's buttons 36 and the settings' tabs 31, inside the strides that their logics fix.
The multiplayer chat has no place on an iPhone, nor the player profile; the windows off the path stay as they are.
The observer's widest tables run past the right edge of a screen under 770 wide, by 15 points on an iPhone 750
wide and by about 170 on a folded iPhone's outer screen; a replay's controls, off the path, don't fit the column.
On the Mac a table no longer draws over the radar in a window under 1020 wide; nothing else changes there.


## D-284 — On iOS the settings hide the input settings that the host forces, and undo their reset (2026-12-24, M13)
Context: the iOS host gives the engine five input settings at every start, which the touch gestures need (no edge
scrolling, the classic mouse style, the standard scroll, no alternate scroll button, no zoom key). The settings
window and the first start's prompt offered them, and the input panel's reset set the engine's defaults, the
modern style among them, under which a tap no longer orders units, until the next start.
Decision: `ForcedInputSettingsLogic`, a second logic on the settings window and on the prompt, hides on iOS the
widgets that its arguments name, lays the settings' lists out again, and, where its arguments name the settings
themselves, gives them back the values they had when the window opened when it closes.
Rejected: copies of the input panel and the prompt's rows without those settings, which the Mac needs; a watch on
the settings in the world's tick, which would act outside the window that changes them.
Consequences: on iOS the input panel keeps the scroll and zoom speeds and the mouse lock; its reset changes the
forced settings only until the settings window closes.

## D-285 — On iOS the world fills the screen, and the UI keeps inside its safe area (2026-12-24, M13)
Context: D-278 drew all of the game inside UIKit's safe area, with black bands around it. Wenbo asked for the game
to take the whole screen, and for the menus to move clear of the Dynamic Island or the notch. The engine lays the
world's view and the UI out in one space, the window's, and its windows count from `WINDOW_WIDTH` and
`WINDOW_HEIGHT`.
Decision: engine patch 0132 gives a platform window a safe area, `IPlatformWindow.SafeArea`, all of the window on
SDL 2. The UI's root stands at the safe area's corner, `WINDOW_WIDTH` and `WINDOW_HEIGHT` are its size, and
`SAFE_INSET_LEFT`, `SAFE_INSET_TOP`, `SAFE_INSET_RIGHT` and `SAFE_INSET_BOTTOM` reach the window's edges from
there; dropdowns, tooltips and the production palette's rows turn back at the safe area's edges. `TouchWindow`
reports the whole window, gives UIKit's safe area, and hands fingers on where they are; the Metal layer draws the
whole drawable. yr's copies of common's `ingame.yaml` and `ingame-fmvplayer.yaml` stretch the world's two
controllers and the video's backdrop over the whole window, and its copies of `mainmenu.yaml` and
`ingame-menu.yaml` the frame that the menus draw at the screen's edges.
Rejected: D-278's bands, which Wenbo turned down; the safe area as the window, as D-278 has it, with a world larger
than the window, which needs a second size for the world's buffer and view all through the renderer; the insets
added by hand to every window of every chrome file, which would need the same substitutions and leave the windows
that the engine lays out in code, its dropdowns and tooltips, under the island.
Consequences: the world shows under the island, the corners and the home indicator, and takes fingers there; every
window that a mod lays out keeps clear of them with no change to its file, and only a widget meant to fill the
screen names the insets. ra2's power meter, whose bars have no parent, stands them from the root's corner. The
compact rule of D-279 counts the safe area's height, as before. Nothing changes on the Mac, nor wherever nothing
covers the screen.

## D-286 — The game follows its window as a foldable iPhone opens and closes (2026-12-24, M13)
Context: Wenbo asked for the game to run well on an iPhone Duo, which folds: closed, its outer screen is 678 by
466 points with the camera at one side; open or half open, its inner screen is 951 by 669. SDL's window on iOS
follows the screen it shows on, but the engine took its window's size once, as it started, and laid each window
of the UI out once, as it opened: after a fold the world drew at the old size and the UI stood where the old
screen had it.
Decision: engine patch 0133 has SDL's iOS window take its new size, drawable size and scale as SDL reports a
change, and once more as SDL makes it, since SDL 2's layer on SDL 3 drops a window's first change of size: an open
Duo's window is made at the display mode's size, the outer screen's, and takes the inner screen's at once. The
patch also has the viewport follow the renderer's size, ra2's production palette count its rows again once a tick,
and the radar place the map again once its widget moves or changes its size: it did so only while its opening
animation ran, and after a fold drew the map, and took its taps, where the old screen had it.
yr's `FollowWindowLogic`, on the roots of the main menu, the game and the first notice, lays the UI out again
once the window's size or safe area changes: `WidgetRelayout` evaluates each widget's layout for the old window
and the new one and moves it by the difference, so what a logic set in code stays set, and logics that place
widgets in code (`INotifyRelayout`) place them again after it. `RelayoutTemplatesLogic` does the same for the
row templates that the lobby, its options and the map chooser take out of the UI's tree. The compact rule's
logics read the screen at every frame, the drawer closes as the screen turns compact, and ra2's power meter
stands its bars where the meter now stands: they stayed where it had stood, a fix that upstream would take.
Rejected: loading every window again for the new screen, which loses what the player set in it (a typed chat
line, a list's scroll, an open dropdown, the drawer's state) and needs every logic's state rebuilt; a layout for
the larger screen only, which doesn't fit the outer one; a radar of yr's own, as the map's rectangle is the
engine radar's private state, which only a copy of the whole widget could reach.
Consequences: a fold in a menu or a game keeps the game running, with its UI laid out for the screen it now shows
on. A logic that lays widgets out in code needs `INotifyRelayout`, or a template outside the tree
`RelayoutTemplatesLogic`, to follow a fold; a window that has neither keeps the layout it opened with until it
opens again. A logic that sets a widget's size outright, where the file's layout follows the window, sees it moved
by the layout's change: yr's copies give such a widget a fixed size there, as the observer's statistics panel,
whose width ObserverStatsLogic sets to its table's.


## D-287 — A compact screen under 700 units wide closes the menus' columns up (2026-12-24, M13)
Context: the closed screen of an iPhone Duo leaves a safe area of about 594 by 433 units. It is compact by
D-279, but narrower than the phones the compact layouts were made for, the narrowest 750 units wide: the lobby's
columns, the map chooser's filter row, the first start's prompts, the main menu's news, the info window's tabs
and statistics, and the control groups' strip ran past their windows or into each other.
Decision: a second rule, the narrow screen: one under 700 units wide, which is compact too in practice. yr's
copies close their columns up by `- c * (WINDOW_WIDTH < 700)`, and cap a window's width at the screen's less 20
(`a * (WINDOW_WIDTH >= b) + (WINDOW_WIDTH - 20) * (WINDOW_WIDTH < b)`, as the layouts have no minimum); yr takes
a copy of common's `lobby-players.yaml` for its columns. On a narrow screen the control groups' strip stands at
the top left and the support powers below it, clear of the rail's menu button. On any screen under 1100 wide,
where common's game menu covers the info window's left edge, the menu stands at the left edge, 160 wide, and the
compact info window reaches from it to the safe area's right edge less 10.
Rejected: separate copies for narrow screens, which would double the copies; a smaller UI scale there, which
would shrink the 44-point touch targets of D-279; lobby rows that scroll sideways, which the engine's lists
don't do.
Consequences: the windows on a skirmish's path fit the closed screen. The iPhone's and the iPad's layouts don't
change, but for the compact info window's width; the game menu moves on any window under 1100 wide, a Mac's small
window included, where it overlapped the info window. ra2's debug tab, a developer panel, keeps its layout,
which phones cut off.
Amended on 24 December 2026 (M13e): yr's copy of the debug tab, the cheats tab, fits phones after all. On a compact
screen it hides its visualizations, a developer's overlays, and on a narrow one its columns close up, the buttons
two to a row (adaptive-ui.md).

## D-288 — On a touch screen the world's tooltip stays hidden (2026-12-24, M13)
Context: the engine raises a tooltip for what lies under the pointer, after a short delay. A finger leaves the
pointer where it lifted, so after every tap on the map the world's tooltip named what lay under the tap's spot,
the shroud's included, over the map until the next touch elsewhere.
Decision: yr's copy of common's `ingame.yaml` gives the tooltips' container `HideTooltipsOnTouchScreenLogic`,
which on iOS keeps it hidden while it holds the world's tooltip. The tooltips of the widgets, the production
palette's and the buttons', show as before.
Rejected: hiding every tooltip on a touch screen, which loses what a tap on an icon tells, its cost and its time;
moving the pointer off the screen as a finger lifts, which would also move the placement's preview and the map's
hover marks that follow the pointer; a copy of common's `tooltips.yaml` with the world's tooltip hidden, 356
lines for one.
Consequences: a tap on the map shows no text at the tap's spot; a widget's tooltip stays where a tap left it
until the next touch, as M13c1's drawer clears its own. On an iPad with a pointer the world's tooltip doesn't
show either.

## D-289 — On iOS the content installer asks for the game's folder in the Files app (2026-12-24, M13)
Context: the plan asks for an "Install game files" screen that opens the iOS document picker for a folder,
checks the archives as `install_content.py` does and copies them. An iOS app may read only what the player
gives it, so the installer's folders (D-241) find nothing there, and Wenbo keeps his copy in the Files app.
Decision: the engine's installer stays the screen. `GameFolderSourceResolver` tries its folders and then, where
the host has set `FolderAccess.Current`, asks the player for a folder: on iOS the Files app's folder picker, which
the services layer shows and waits on, on the installer's task; any failure of the host's gives no folder. The ID
files, and each file that `CopyWholeSourceAction` copies, are downloaded first where they are only in iCloud
Drive, by their own names in their own case where iCloud shows them as hidden stand-ins, and each copy is compared
with the game's file before it takes its name, as `install_content.py` compares its copies. The engine found each
name of a path without regard to case by listing every folder from the root, which an iOS app may not do above the
folder that the player gives it: engine patch 0134 takes a path that is there as written as it is, and resolves
any other below the deepest of its directories that is. `yr-content`'s prompt says where the folder goes on a Mac
and on an iPhone or iPad, and its messages for a release that isn't found and a failed copy say what to do next.
The log that the second names is, on an iPhone or iPad, among the app's files, which a Mac's Finder shows.
Rejected: a screen of our own beside the engine's, which already tells the release by its hash, shows the
progress and serves the Mac; the picker's copy of the whole folder, videos included; the app's `Documents`
shown in the Files app; a prompt for each platform, which would need a copy of `common-content`'s layout and a
logic for one screen; each archive's hash, which would come from Wenbo's files into the repo; a check of the ID
files and a copy of our own that find the files without the engine's helpers, which would repeat both.
Consequences: the content screens keep their 32-point buttons on an iPhone, for a screen seen once. The access
to the chosen folder lasts until the next choice or the app's end. iCloud Drive's downloads can't be tried on
the simulators, which have no account: Wenbo's devices try them.

## D-290 — iOS didn't suspend the app under Xcode's tests, so a suspension was checked without them (2026-12-24, M13)
Context: `LifecycleTests` sends the game to the background for ten minutes, where iOS should suspend it, and the
summary judged the game's loopback connection to its server (Technical Note TN2277) by the ticks after the gap
that a suspension leaves in the host's log. On the iPhone 17 Pro Max, under `xcodebuild test-without-building`,
iOS never suspended the app: the log went on through the ten minutes without a frame, while the paused game ticked
on, and the summary failed a run whose test, save, return and restore had all passed; nor did iOS suspend it later
on the iPad Pro 11-inch (M4). An answer on Apple's developer forums says that iOS relaxes its suspension for an
app attached to Xcode ("Force background suspension", https://developer.apple.com/forums/thread/776754); that this
covers an app under XCTest is a reading of these two runs, not established.
Decision: `device_summary.py` counts two kinds of stretch away: a gap in the log, as iOS suspended the app, and
over five seconds without a frame in which the game ticked on at half its speed or more, which a game that hangs
or loads doesn't, reported as not suspended. Both are judged from the first line back. Whether the connection
survives a real suspension was checked once without Xcode: devicectl alone launched the game on the benchmark map,
brought Settings to the front for ten minutes and the game back for one. iOS suspended the game for the ten
minutes, and after the return the game played on at its full speed.
Rejected: waiting in the test for the state `runningBackgroundSuspended`, which never comes under Xcode;
`devicectl device process suspend`, which stops the process without iOS's own suspension, the one that may take
sockets back; a mode of `device-test.sh` that drives the game with devicectl in place of XCTest, a second way of
running the game in the script for a check made once; a column for the app's state in the host's log, which would
make the stretches exact, at the cost of the log's format, for what its frames and ticks already show.
Consequences: `LifecycleTests` checks under Xcode what it can: the save as the app leaves, the game going on after
ten minutes away, and the restore; its pass doesn't test the connection, and the summary says so by marking the
stretch as not suspended. The connection's survival rests on one run on the iPhone, unlocked, as its Auto-Lock is
off for the tests: a suspension with the screen locked wasn't tried.

## D-291 — The iOS layouts that Wenbo picked: the game's option A, the main menu's 2 (2026-12-24, M13)
Context: after M13c's adaptive screens Wenbo asked for menus and a battlefield that fit a phone the way recent
phone games do, on iOS and iPadOS. The layout is his to judge (CLAUDE.md §2), so the Design canvas "YR remaster:
phone and iPad layout options" drew three in-game options and two main menus on the iPhone, the iPad and the open
and closed iPhone Duo, with placeholders for the game's art.
Decision: he picked in-game option A, the minimap in a corner and the build bar along the bottom edge, and main
menu 2, a list at the left with the chosen mode's preview at the right. Asked then about two things that the
canvas left out, he picked the unit commands in a column at the right edge, under the game's menu button, with the
four most used and a button that opens the rest, and placing a building by dragging its outline and confirming
with a check mark or cancelling with an X, in place of tap-to-place. M13f builds all four
(`design/ios-layouts.md`).
Rejected: option B, the minimap and build cards in a column at the right, closest to the original's sidebar;
option C, the battlefield alone with a build panel on demand; main menu 1, a Continue card and a card for each
mode; the commands in a row above the build bar while units are selected, or in the long-press ring alone; keeping
tap-to-place.
Consequences: M13c's drawer from the right edge and its command column give way to the bottom bar on phones and
the iPad; the menus' screens follow menu 2's list and preview.

## D-292 — A touch layout that the engine's layout expressions can read, and a palette's columns set at run time (2026-12-24, M13)
Context: option A (D-291) is a HUD unlike ra2's sidebar, on every touch screen and on no other, so the layout must
know whether the screen is one; the phone's compact rule (D-279) can't say it, as an iPad and a Mac window of the
same size want different HUDs. Its build bar shows one row of ra2's production palette as wide as the screen,
whose number of columns ra2 reads from YAML once.
Decision: engine patch 0135 adds a graphics setting, `TouchLayout`, which the iOS host turns on and a test run on
the Mac may, and a layout substitution, `TOUCH_LAYOUT`, which `Widget.AddWindowSubstitutions` takes as a parameter
beside patch 0132's window substitutions, so that yr's relayout of a foldable phone's change (D-286) evaluates it
as the engine did; and it makes the palette's `Columns` settable, which `ProductionBarLogic` sets from the
palette's width. yr loads the classic or the touch HUD by the setting, and its touch controls follow the setting
rather than the platform.
Rejected: a yr setting or a launch argument of the host's own, which the engine's layout expressions can't read;
reading the setting inside `AddWindowSubstitutions`, which yr's unit tests call without the engine's settings; a
palette widget of yr's own, a copy of about 500 lines of the engine's queue clocks, texts, hotkeys and clicks for
one field's access; a fixed number of columns for each class of screen, which leaves a gap or cuts a card on
screens of the same class.
Consequences: the Mac draws a device's touch HUD in a window of its safe area (`run_test_map.py --touch-window`);
a mod without a touch layout ignores the setting.

## D-230 — The films are decoded by a Bink decoder in C# (2026-12-24, M14)
Context: the original's films are Bink videos, and the engine plays only VQA and WSA. PLAN.md's M14 asked for the
options with effort estimates first: converting with ffmpeg at import time for a small native player, or into a
format the engine plays already. ffmpeg isn't on the Mac, and on iOS (M13d) the game's files are installed on the
device, where there is no ffmpeg at all.
Decision: Wenbo chose, on 24 December ("Go with C"), a third option: a decoder in C# in `OpenRA.Mods.YR`, an
`IVideoLoader`, ported from FFmpeg's Bink decoder (LGPL-2.1-or-later, carried as GPL-3.0 under the LGPL's section
3, `docs/CREDITS.md`). The engine plays the original films from the mounted archives (`design/bink-films.md`).
Rejected: ffmpeg into H.264 or HEVC for a Swift decoder (needs ffmpeg on the Mac, and iOS can't convert); ffmpeg
into VQA (needs an encoder of our own too, and VQA's 256 colours lose picture); FFmpeg's libraries built for both
platforms (a native library for one decoder, with the LGPL's relinking terms in the iOS app).
Consequences: about 3,000 lines of decoder and tests, which run unchanged on the Mac and on iOS; the decoder came
to 1,923 lines written by hand and FFmpeg's 502 lines of tables, with 1,815 lines of tests. Nothing is converted
and nothing needs installing. Decoding costs CPU time, which acceptance 4 of the design note bounds.

## D-231 — Where the films of `[Basic]` play (2026-12-24, M14)
Context: a mission names its films in `[Basic]`: `Intro` before the briefing, `Brief` with it, `Win` after a won
mission, `PostScore` after the score screen, `Lose` after a lost one. The
engine's `MissionData` has a briefing film for its mission browser, a start film, and one film for a game's end.
Decision: `Brief` is `BriefingVideo`; `Intro` is `StartVideo`, full screen as the mission starts; `Lose` is
`LossVideo`. `Win` and `PostScore` go to `MissionFilms`, an `IGameOver` on the world, which plays them one after
the other, full screen, after the tick that ended the game. The film actions play through `MissionFilms` too:
full screen through the engine's `Media`, in the radar by a player of its own (D-234).
Rejected: `PostScore` dropped, which loses films that bridge one mission to the next; `PostScore` as the next
mission's start film, which collides with that mission's own `Intro`; a mission browser of our own, to play
`Intro` before the briefing as the original does.
Consequences: `Intro` plays after the briefing's text rather than before it, as the engine's browser plays its
start film once the player presses Play. The game-end view waits behind the win films. `Action` and
`PreMapSelect` stay dropped, as ours has no second film as a mission starts nor a map-selection screen: a film
named there doesn't play.

## D-232 — The decoder reads Bink 1's revisions f to i and RDFT sound (2026-12-24, M14)
Context: FFmpeg reads Bink 1's revisions b, f, g, h, i and k, and two codings of sound, RDFT and DCT. Revision b
needs a second decoder of its own; k changes a handful of details; DCT sound needs a second sound decoder.
Decision: `BinkLoader` takes revisions f to i and declines any other, which the engine treats as "not a film this
loader reads". A DCT sound track plays as silence, with one line in the log. `--check-films` fails a film of any
other revision or with DCT sound, so its run over Wenbo's copy shows whether a film needs more.
Rejected: porting b and k, and DCT sound, before a film needs them.
Consequences: a smaller decoder. Bink 2 (`KB2`) is declined as well.

## D-233 — A padded Bink frame is the size the film widget uploads (2026-12-24, M14)
Context: `IVideo.CurrentFrameData` is BGRA. With padding asked for, `VqaVideo` makes its frame a square,
`NextPowerOf2(max(Width, Height))` wide, while `VideoPlayerWidget` uploads it as `NextPowerOf2(Width)` by
`NextPowerOf2(Height)`. The two agree only when the film is wider than tall.
Decision: a padded Bink frame is `NextPowerOf2(Width)` by `NextPowerOf2(Height)`, with its rows that width apart:
the layout the widget reads.
Rejected: `VqaVideo`'s square, which would scramble a film taller than wide.
Consequences: the frame is as small as the widget allows. Nothing else in the engine reads padded frames.

## D-234 — A mission's film plays only where it can reach its end (2026-12-24, M14)
Context: the engine's film players move a film on only as they draw it, and the full-screen one holds the game
until its film ends; its `PlayThen` never calls back without a video. Nothing draws on the test maps' headless
platform, whose window is always suspended, nor while the window is minimized. The engine's radar helper,
`Media.PlayFMVInRadar`, ignores the film its player loaded last, and the engine's pause isn't counted.
Decision: the film actions and `MissionFilms` hand a film to the players only if the window shows pictures, the
mounted packages hold the film and `BinkLoader` takes its header (`FilmPlayer.CanPlay`); any other film is passed
over. The radar's films load as the engine's do, but through `MissionFilms`: a film plays again when it is named
twice, a new film takes the place of the one shown, of two asked for close together the later plays, and the game
stays held until the last film that holds it ends. The radar's player sees its film's end only as it draws it,
which it doesn't while the radar is hidden, so a radar film ends by its length at the latest (`FilmSchedule`). No
film plays while a saved game loads, as its films played when the game was first played.
Rejected: playing every film and letting one that can't end hold the game, which would stop every headless run of
a mission with a film; the engine's radar helper, under which a film named twice would hold the game for ever;
handing a film to the radar only while its player is drawn, which would drop the film's sound, all that a hidden
radar gives of it, and would still let a film hidden after it starts hold the game for ever.
Consequences: a film that starts while the window is minimized is passed over, and the mission goes on without it.
A radar film whose end its player doesn't see holds the game up to a second past its length.

## D-235 — Films are named in lower case (2026-12-24, M14)
Context: the engine finds a file in a `.mix` only by a name from its list of known names (`global mix database.dat`)
or from the archive's own list, matched exactly, case included. The game itself hashes the upper case of the name
it asks for, so it finds a file named in any case. A map's `[Basic]` and its film actions may name a film in any
case, while the engine's list spells films in lower case.
Decision: `build_missions.py` writes `[Basic]`'s films in lower case, and the film actions turn their film's name
into its file the same way (`FilmPlayer.FileOf`).
Rejected: an engine patch that finds a name missing from the list by its hash, as the game does. Lower case does
the same for every name on the list, with no patch.
Consequences: a film whose name the list lacks still isn't found by name; only such a patch would find it.

## D-293 — Placing by drag, then confirm through a subclass of the engine's placement (2026-12-24, M13)
Context: Wenbo picked placing by drag, then confirm for the touch layout (D-291): the outline follows a finger,
a check mark places it and an X cancels. The engine's `PlaceBuildingOrderGenerator` puts the footprint under the
mouse pointer, which a finger only moves while it is down, and places at the left button's press, which is what a
tap gives; the production palette creates it with `new`. Its placing has many rules: legality and the base's
reach, plugs, walls' lines, variants, the refusal's speech and the orders that move blockers off.
Decision: engine patch 0136 makes the generator's `TopLeft` `protected virtual` and its `Order` `virtual`, and has
the palette create its order generator in a `protected virtual` method. yr's `TouchPlaceBuildingOrderGenerator`
keeps the footprint's cell, moves it by a finger's drag by as many cells as the finger moves, puts its lowest cell
where a tap outside it lands, and places through the engine's `Order` with a left press at the footprint when the
check mark is tapped; `TouchProductionPaletteWidget`, the touch HUD's palette, creates it. The map's interaction
widget lets the pointer go after each event of a placing, so `PlacingDragWidget`, over the map's widgets and under
the HUD, holds a press on the map until it lets go and hands it over: a press lifted over a build card still ends,
and a mouse's moves, given by the frame, still follow. It answers no cursor, which would hide the map's widgets'
order cursors on every layout. The buttons hang under the outline's lowest point, where they follow it, and above
its highest where the screen ends below. A finger held on them presses them, which the command ring gives as a left
click there; the right button goes through them to the map, where two fingers pan and a two-finger tap cancels.
Rejected: a generator of yr's own, a copy of the engine's 300 lines of placing rules; telling a press's moves from
another's by their deltas, which a mouse's moves don't keep; the buttons taking the right button as a press, which
stopped a pan that started on them and confirmed at a two-finger tap; moving `Viewport.LastMousePos`, which every
widget reads as the pointer; swapping the palette's generator a tick after it is made, which draws a frame of the
engine's placing first and needs the queue's private item; the finger's cell always under the footprint's middle,
which hides the footprint under the finger and makes the outline jump when the finger touches the building's
picture above its footprint; fixed buttons in the command column, which Wenbo's pick puts beside the outline.
Consequences: a mouse on an iPad places the same way, with the check mark; a mod without the touch HUD keeps
the engine's placing.

## D-294 — The main menu offers the game left in the background instead of loading it at the start (2026-12-24, M13)
Context: since M13a the app's start loaded the save of a game that iOS had ended the app with (D-273,
`ios-port.md`). Main menu 2, which Wenbo picked (D-291), opens on a "Last game" card with a Continue button,
which a start that loads the game would never show.
Decision: the start no longer loads the game. While a marked save waits, the main menu's first entry is
Continue, chosen as the menu opens, whose card names the map and whose button loads the save as the start did.
The save is read when the menu opens; one that can't be read, or whose map has gone, is forgotten with its mark,
as the start forgot it. Starting another game leaves the mark, so the card stays until that game is continued or a
later game left in the background takes its place.
Rejected: keeping the start's load and showing the card only when it was skipped, which no start does, so the
card would never show; forgetting the waiting game whenever another starts, which loses a game the player only
put aside; Apple's advice to restore an app's state at its start, which the card follows at one tap's distance; a
second save for the game put aside, which would need its own place in the Load menu and its own clean-up.
Consequences: `LifecycleTests` taps Continue after the app's end; the lobby's device tests still refuse to run while
a game waits, as Continue moves the entries that they tap. With one autosave, a later game that leaves the screen
even for a moment saves itself over the waiting game's save and its return takes the mark away: the game put aside
is gone without the app's end. The Load game panel can delete or rename the autosave while the menu waits behind
it, so Continue looks for the save again as it is tapped, and leaves the list as the panel closes.

## D-295 — Main menu 2's entries, and buttons that click the classic menu's (2026-12-24, M13)
Context: the classic main menu nests its buttons in three menus (main, single player, extras) and a map editor's,
and the engine's `MainMenuLogic` opens each panel and returns to the right menu with private methods. A phone's
list has room for six entries of 52 points.
Decision: the touch menu's entries are Continue, Campaign, Skirmish, Load game, Settings and Extras, whose preview
holds Replays, Multiplayer, Music, Credits and the game's files. Each preview button clicks the hidden classic
button that does the same, whose handler `MainMenuLogic` has set, and takes its greyed-out state; the touch menu
shows wherever a classic menu would. The map editor, the asset browser, Quit and the news stay out of it.
Rejected: a subclass of `MainMenuLogic`, whose panels open from private methods that a subclass can't call; a
copy of those methods, about 150 lines that would drift from the engine's; the board's Replays as an entry of its
own, which would push Settings or Extras off a phone's list.
Consequences: a panel opened from the touch menu comes back to it, chosen entry and all. D-297 gives the Mac the
same menu, so the classic menus are hidden there too.

## D-296 — An engine patch for the cell under a point of an isometric map (2026-12-24, M13)
Context: the touch-placing test map's taps at cells' middles put the outline one cell lower than the cell tapped.
The engine's `Viewport.ViewToWorld` tests the outlines of candidate cells from half a cell to the left of the
point down to the lowest that raised ground could lift over it. Half a cell to the left of a point in the middle of
a cell's lower half lies in the next row down, so that cell was never tested, no outline held the point, and the
nearest middle of the others won: the cell below. That is a quarter of every cell, its middle included, on every
isometric map, for a click as for a tap; upstream OpenRA's bleed branch has the same lines.
Decision: engine patch 0137 starts the candidates half a cell up as well, at the cell up and to the left, whose row
is above the point's. The added cells come last, after the lower ones that raised ground could lift over the point.
Rejected: a mod-side picker, which every widget and order generator that asks the viewport would bypass; the
engine's tolerance of the device tests' checks, two cells, which hid the error rather than fixing it.
Consequences: a tap or click picks the cell under it everywhere; the touch-placing map checks the exact cell.

## D-297 — The Mac's main menu becomes main menu 2 as well (2026-12-24, M13)
Context: Wenbo picked the list-and-preview menu for the Mac too, the canvas's board "Main", option 1: iOS's main
menu 2 in the Mac's window, with Multiplayer, Replays and Quit among its entries, a hint for the keyboard at the
list's foot, and amber, never red, as its accent.
Decision: one chrome, `mainmenu.yaml`, lays the menu out on both platforms by the screen's classes, and hides the
classic menus on both; each entry and each extras button names the layouts that show it. The Mac's entries are the
board's (Continue, for which the Mac never marks a game; Campaign, Skirmish, Multiplayer, Load game, Replays,
Settings and Quit) and Extras, whose buttons keep what the classic menu offered and the board leaves out: Music,
Credits, the map editor's New map and Edit a map, the asset browser and the game's files. On both platforms the
arrow keys choose and Return presses the preview's button; the Mac's list says so at its foot, beside the version.
The board's shortcuts work as the Mac's own do: Cmd+O chooses Load game and opens it, Cmd+comma Settings and Cmd+Q
Quit (`yr|hotkeys.yaml`), and the Mac's list shows each at its entry's right, the command key drawn as its sign,
which the game's fonts lack. Like the Mac's own shortcuts they aren't rebound: their type, `MainMenu`, is in no
group of the settings' hotkeys panel, which lists the engine's `Menu` type among the game's commands. The
preview's window has the board's rounded corners, 24 points, and every text that the menu draws stands at least
4.5:1 against its ground.
Rejected: keeping the classic menu on the Mac, against his pick; a second chrome for the Mac, which would repeat
the menu's widgets and the ids that the logic looks up; leaving out what the board leaves out, which would make
the map editor, the asset browser, the music player and the credits unreachable; entries of their own for them,
which would push the list past the board's eight; the board's logo, 256 points square, more than a phone's list
has room for, so the mod's title stands in its place on both platforms; the board's Inter, a font file that the
game doesn't have, where the game's own sans serif serves.
Consequences: D-295's touch menu is both platforms' menu; `preview-menu` draws it in the Mac's window as well as
at the devices' sizes; an iPad's keyboard has the three shortcuts too; the panels that the menu opens keep ra2's
look. The panel still checks a key against every hotkey of the menu's context: one listed there, such as the
screenshot's, given Cmd+O, Cmd+comma or Cmd+Q, reports a clash with a hotkey that the panel doesn't show, and
overriding it leaves that shortcut without its key until the settings are reset.

## D-400 — A 3× speed beside the 2× one, each named for its multiple (2026-12-25, M11f)
Context: Wenbo asked on 25 December for games at two or three times the pace. The lobby's speed menu and the
mission browser's both list `mod.yaml`'s GameSpeeds, whose fastest, "Fastest", ticks each 20 ms: twice the
40 ms of Normal, which D-245 keeps as the default. Nothing ran faster. (M11's decision numbers are used up and
M13 goes on past D-299, so Mac work after M11e numbers its decisions from D-400.)
Decision: a speed `triple` ticks each 13 ms, about 3.08 times Normal, as near as whole milliseconds come. Its
OrderLatency of 9 ticks keeps a multiplayer order's delay where the others put it, about 120 ms; a skirmish or a
mission always runs with a latency of 1 (`Server.cs`), so the value matters only to games over the network and
their replays. The two fastest take yr's own names, "2× speed" and "3× speed": the engine's names give no
multiple, and its "Fastest" would no longer be the fastest. The key `fastest` stays, so that saves, replays and
lobby settings that name it stay valid; the other speeds keep the engine's names, and Normal stays the default.
Rejected: a button that changes the pace during a game, as a replay's bar does: a game's speed is a lobby
setting that every player's simulation shares, and changing it while playing needs an order and an engine patch
for a single player's benefit; and 12 ms (3.33×) or 14 ms (2.86×), further from three.
Consequences: the engine draws at least once per tick, so a display slower than 77 frames a second
holds the 3× speed back: about 2.4× on a 60 Hz screen, such as an external monitor, and on iOS, which D-271
holds to 60 frames a second; at 30 frames a second, in iOS's Low Power Mode or when a device is hot, the 2× and
the 3× speed both run at 1.2×. A MacBook Pro's 120 Hz screen keeps the full pace. A four-AI game's simulation
keeps up at 3× on the M5 Max: run without a window, its first 3000 ticks took about five seconds.

## D-298 — The panels take main menu 2's flat look through flat art for ra2's chrome collections (2026-12-25, M13)
Context: Wenbo asked on 24 December for panels without red, and on 25 December picked the canvas's board 1A: the
panels that the menu opens take main menu 2's flat look, dark navy with rounded corners and amber for what is
chosen, rather than ra2's art re-tinted to steel (1B). Every panel draws its frames from a few chrome collections,
which ra2 cuts from one sheet of red art.
Decision: yr gives those collections flat art of its own drawing. `tools/art/flat_chrome.py` draws one sheet at
1x, 2x and 3x into `mods/yr/uibits/generated/`; `mods/yr/chrome-flat.yaml`, loaded last, cuts the collections from
it, and `mods/yr/metrics.yaml` gives the text menu 2's colours. The engine tiles a panel's middle and its edges
along a widget at every frame, a quad for each tile, so each piece's middle is as large as its widgets need: 64
points for a window, a card, an inset and a tooltip, 32 for a button, a field, a row or a bar, 16 for a scroll bar's
button, a box or a slider's thumb. A 900 by 600 dialog takes 176 quads, where middles of 4 points took 32,266, and
the 3x sheet stays 1,024 pixels square. The game menu dims the world with a veil of one colour, the windows' ground
at 60 per cent, in place of common's metal frame. The look changes on the Mac as on iOS: the menu that opens the
panels is one on both (D-297), and the game menu and its info window are panels too. The Mac's sidebar, the flags
and the content installer keep their art; the touch HUD's buttons that take each side's sidebar art, red on the
Soviets' side, go flat with M13g2's work on the touch HUD.
Rejected: ra2's art re-tinted (1B), not picked; panels drawn in code by widgets of yr's own, which would need a
subclass of every widget type and a copy of every panel; one sheet at the largest density, scaled down, which
blurs a 1x corner; the flat look on iOS alone, which would give the Mac's menu red panels.
Consequences: `make` draws the sheets into an ignored folder, since the repository keeps no image of its own and
the commit script refuses one; the collections are committed, and a test keeps them as the tool writes them;
D-297's "the panels keep ra2's look" no longer holds; an upstream change to ra2's collections must be checked
against the flat ones.

## D-299 — On a compact screen the panels are full-screen sheets with the way back at the top left (2026-12-25, M13)
Context: Wenbo picked the canvas's board 4A for an iPhone: each panel fills the screen with the way back at the top
left, like an iOS app's screens, rather than larger dialogs over the dimmed menu (4B). M13c2 had made the lobby, the
map chooser and the settings fill a compact screen; the missions, the saved games, the replays, the server browser,
the music and the credits stayed dialogs too big for a phone.
Decision: on a compact screen a ground of one colour, `ColorBackground@SHEET`, which yr's `ColorBackgroundWidget`
fills in one quad and which takes the mouse as a background does, covers the screen past the safe area; a bar of
44-point buttons runs 10 points below the top, the panel's own back or cancel button at its left as a
`SheetBarButton` with a chevron, its text in amber, and the title at its centre; the other buttons stand in a row at
the foot, 44 points high, the main action at the right. yr takes copies of the six panels that M13c2 left and of the
server browser's list of a game's players (D-279) and lays them out by the compact rule; on a screen that isn't
compact every widget stands where common has it, which a test holds. A panel's filters fold behind one button where
its columns wouldn't fit, as the build bar's tabs.
Rejected: larger dialogs (4B), not picked; a logic that lays common's panels out without copies, which can't give
each panel its rows; a second back button of yr's own, which the engine's panel logics wouldn't wire.
Consequences: seven more copies to bring an engine update over by hand; the back button's look follows the screen's
class at each frame, so a Duo that folds turns it as the panel relays out.

## D-300 — The closed Duo folds its control groups into a pad behind one button (2026-12-25, M13)
Context: Wenbo picked the canvas's board 3A for the closed iPhone Duo, where the strip of ten group buttons crossed the
battlefield's middle below the credits: one Groups button in the top row whose tap opens the ten groups in a pad of
2 × 5 that folds again after a pick, rather than only the groups in use in the top row with a "+" (3B).
Decision: where the screen is compact and narrow, the strip's logic shows a Groups button 8 points right of the minimap,
with a badge of the groups in use, and the pad below it: keys 44 points square, an in-use key's border amber with its
units' count. A tap selects and folds, a hold makes the selection that group and folds, and a tap on a group that is
already the selection centres the view on it, the strip's double tap; the button folds the pad, a tap on the world
doesn't. The support powers and their timers move below the credits there, and their places on every screen are the
chrome's: the touch controls' trait stops moving them below the strip, which the chrome's sums have matched since
M13f1.
Rejected: 3B, not picked; one row of ten keys, the strip's width again; folding at a tap on the world, which would take
the tap from the world or need it twice.
Consequences: a key's two meanings, a tap and a second tap, depend on the selection, which a pad that folds can show
only by the view's move; the badge counts groups, not units.

## D-301 — The touch HUD draws flat frames and line icons, not each side's sidebar art (2026-12-25, M13)
Context: Wenbo asked on 24 December for the HUD and the panels without red. M13g1 made the panels flat (D-298); the
touch HUD's production tabs, sell, repair, commands, stances and its credits' and power's icons kept ra2's sidebar art,
each side's own, red on the Soviets' side.
Decision: those buttons take a flat chrome collection of their own, `hud-button`, the panels' button for its normal
states and amber for its highlighted ones, and their icons are line icons drawn in code by `LineIconWidget`, an
`ImageWidget` to the engine's logic, which names each image by its state (`infantry-alert`, `sell-active`,
`power-critical`): the name's stem picks the icon and its suffix and the button's state the ink. `ButtonArtLogic`, which
drew a button as its parent's art, goes with the art.
Rejected: the Allies' art for both sides, a bevelled sidebar's art in a flat HUD; ra2's icons tinted, drawn for their
frames' bevels; widgets of yr's own for the tabs and orders, which would copy the engine's logic for a change of look.
Consequences: about twenty more line icons in `MenuIcons`; the Mac's sidebar keeps each side's art.

## D-302 — The menu shows a base of yr's own, which an engine patch lets the engine choose (2026-12-25, M13)
Context: Wenbo picked board 2B for main menu 2's preview: a lively base built from upstream's Blank as the test maps
are, rather than the empty field (2A). The engine picks a shellmap at random among the maps that it can show, and yr
plays ra2's maps (`SupportsMapsFrom: ra2`), whose Blank shellmap would come up as often as a map of yr's own.
Decision: `maps/menu/base`, on the chrono-miner test map's ground (Blank with two ore fields), holds a small Allied
base, its miner at work, patrols that its script sends round and an allied patrol of another colour; main menu 2
centres the view so that the map's waypoint `MenuFocus` stands at the preview's middle. Engine patch 0139 keeps each
map's `RequiresMod` in its preview and has the engine choose among the shellmaps made for the running mod where there
are any. A twin in the test maps, kept equal to it by a test, draws it under the menu at every screen's size.
Rejected: editing ra2's Blank, upstream's and ra2's own shellmap; naming ra2's maps one by one, which the manifest's map
folders can't; a world trait that builds the base on Blank, a map in code; a load screen of yr's own that picks the
map, which needs the engine's internal `StartGame`.
Consequences: one more engine patch to carry across engine updates; a mod that borrows maps never shows the lender's
shellmap while it has one of its own.

## D-303 — An iPhone's controls are touch targets in the sheets, the lobby and the dropdowns (2026-12-25, M13)
Context: PLAN's M13 asks an iPhone for hit targets of at least 44 points. M13g1's sheets gave their bars and feet that
height; the controls inside them, the lobby's rows and a dropdown's rows kept common's 20 to 31 points.
Decision: on a compact screen each grows to 44 points by a compact term in its sums, as the sheets' others have.
Checkboxes and the music player's slider become `TouchCheckbox` and `TouchSlider`, which draw their box and thumb 24
points across inside the 44, where common's draw them as high as the widget. The settings' tabs stand in a column 10
apart by `StackLogic`, as the settings' logic stacks them by a fixed stride of 35 points; the replays' filters stand in
two columns inside their card, and the buttons that manage replays move to the foot beside Watch; yr copies common's
`dropdowns.yaml` for its rows. On a narrow screen the lobby's ready checkbox is as wide as its box, which ends where the
list's scroll bar begins.
Rejected: boxes and thumbs 44 points across, which looked heavy when drawn; engine patches to the settings' stride and
to the checkbox's drawing, where a logic and two widgets of the mod's do; a larger UI scale on an iPhone, which would
shrink what shows of the battlefield and of every list.
Consequences: the narrow lobby's team and spawn dropdowns stay 40 points wide (D-287); the controls inside the settings'
five panels and the lobby's music tab, in common's files, keep common's sizes until a later part; one more of common's
files to carry across engine updates.

## D-304 — On a device the import's test chooses a folder of the test runner's (2026-12-25, M13)
Context: M13d's `ImportTests` (D-289) set the game's content aside and put its two folders in the simulator's own
storage, so it played on a simulator only. The simulators have been stuck since 24 December until a restart of the
Mac, which Wenbo has put off. `devicectl` removes no single file on a device: its removal empties the app's whole
container (D-281). It can't reach the Files app's own storage either, which it refuses as no container it knows.
Decision: the installer asks for the game's files when a file that a required package tests for is missing. So
`device-test.sh` keeps the game's `Documents` aside, all but those archives, as `yr-content`'s `mod.yaml` names them,
and copies them back as the game's whole `Documents` with the removal. First it checks that the game's folder holds
each archive at the device's size, as the archives come back from there alone. It compares each copy with the
device's listing, and the listing again just before the copy that empties `Documents`, in case a game left running
has saved since (`tools/ios/import_stage.py`, with its tests). The optional packages stay, so the import installs the
required ones, which the installer ticks. The test's folders, one with those archives and an empty one, go into the
`Documents` of the app that runs the tests. The Files app shows them once that app's `Info.plist` has
`UIFileSharingEnabled` and `LSSupportsOpeningDocumentsInPlace`, which Xcode's template for the app doesn't take from
the project: the script adds them to the built app and signs it again with the identity and the entitlements that
Xcode signed it with. It installs that app before Xcode does, which keeps its data, and empties it after the test.
Then the installed archives come back to the Mac and are compared byte for byte with the game's folder; any that
isn't the game's own is copied over from there. Last, the game starts once: the copy with the removal brought
`Content` back without the mark that keeps it out of the device's backups, which the game sets as it starts, and its
console says that it loads `yr` with all of its files. A run that stops in between leaves the kept `Documents` and
prints the copies that put them back, and the next run refuses to start until then; one that stops before the copy that
empties `Documents` has changed nothing of the game's and puts nothing back, as the device's files may be the newer.
A simulator takes the same steps with plain copies and starts nothing.
Rejected: the game's `Documents` shown in the Files app (D-289), or shown in a build for the test alone, which players
don't have; a launch argument for a second support folder, which would leave a second copy of the archives on the
device for good; uninstalling the game, which on 23 December took iOS's trust in the developer away with the
developer's last app on the device, a trust that only Wenbo can give back; an app of our own for the folders, as a
free team registers few app IDs a week; iCloud Drive, which would upload the game's files; the whole game folder as
the test's, 1.8 GB a run where the import reads 629 MB of it.
Consequences: each run copies the rest of the game's `Documents` to the Mac and back, about 150 MB on Wenbo's devices
with the optional packages' archives, and the five archives, 629 MB, to the device and back; `devicectl` keeps the
files' dates, so the saves keep theirs. The emptied container loses the game's caches in `Library`, which it makes
again. Files only in iCloud Drive stay tested by the unit tests alone.

## D-401 — The deploy button deploys a mixed selection's undeployed units first (2026-12-25, M11g)
Context: a friend of Wenbo's who played the Mac version found that a group of infantry of which some had deployed
swapped on the deploy key: those deployed stood up, the others deployed, and the group could never stand deployed
together. The engine's command bar gives every selected unit the same deploy order, and `GrantConditionOnDeploy`
toggles; the original deploys the rest first and only undeploys a group that has all deployed.
Decision: a chrome logic of ours, `MixedSelectionDeployLogic`, listed after `CommandBarLogic` on the command bar of
both layouts, takes over the deploy button's click, through which its key goes too. Only the toggles decide: where
some would deploy their units and others undeploy theirs, every order goes but those that undeploy; any other
selection goes on to the engine's click. An order that is no toggle's, a transport's unloading or an aircraft's
return, never makes a selection mixed and is always given, so that a transport in a drag-box can't keep a group
deployed. A unit undeploys on the order if its toggle has deployed or is deploying, since a deploy under way
finishes first. A press with Shift, which queues, goes to the engine: a queued order acts on the state a unit will
be in by then.
Rejected: an engine patch to `CommandBarLogic`, which would need a deploy state on `IIssueDeployOrder` that the
engine's other deployers, one-way, have no use for; and a copy of the command bar's logic, a few hundred lines to
change a few.
Consequences: a mixed selection's press flashes the button as the engine's does, by the command bar's own
`HighlightOnButtonPress`. A unit standing up counts as one the order deploys again, which needed the engine to say
so (D-404). `mixed-deploy` presses the real button twice, with an empty IFV among the selection.

## D-402 — Harvesters look for ore as far as the original's scans say (2026-12-25, M11g)
Context: the same friend found harvesters that "keep going to dig where there is nothing": once a field ran out,
the engine's harvester looked only 12 cells around the last cell it took ore from and 24 around its refinery, and
waited at the empty field where all the ore left was further out. The original's `[General]` has both of a
harvester's scans, `TiberiumShortScan` and `TiberiumLongScan`, which our import left out.
Decision: two `[[general]]` rows import them into `Harvester`'s `SearchFromHarvesterRadius` and
`SearchFromProcRadius`, both in cells, for every harvester that is no slave, through a new row option,
`without_trait`: a slave keeps its own scan around its miner, `SlaveMinerSlaveScan`.
Rejected: a search of the whole map, which the original doesn't do and which would send a harvester across it;
and a harvester of ours that searches from where it stands instead of its refinery, an engine change for a
difference no one has seen.
Consequences: a harvester whose field runs out goes on to the nearest ore within the original's reach; beyond
it, it waits as the original's does.

## D-403 — What keeps a player in the game is the original's (2026-12-25, M11g)
Context: the same friend found an enemy that "wouldn't surrender" with two gun turrets left and every unit dead.
In the original a defence is a building like any other and keeps its owner in, in a short game or a long one,
unless its section says `Insignificant`, as its rules say of no defence; our conquest already did the same. What
differed: the import ignored `Insignificant`, so a type the original leaves uncounted still kept its owner in
here, and upstream's submarine went uncounted where the original counts it in a long game.
Decision: a `[[removal]]` row takes `MustBeDestroyed` away from every type whose section says `Insignificant`,
and the submarine counts again. `conquest` gains `defences-hold`: a side left with two defences stays in until
they fall. The types the original counts that no player builds stay uncounted, as before; a mission decides who
has lost by its script.
Rejected: having a beaten AI surrender, which the original never does; and leaving defences out of the count,
which would end games the original lets go on.
Consequences: the friend's game went as the original's would; the answer is to destroy the turrets.

## D-404 — A deploy toggle that is undeploying says so (2026-12-25, M11g)
Context: the second review of D-401 found that the engine's `GrantConditionOnDeploy` sets its state to
`Deploying` when its unit starts to undeploy, as when it starts to deploy, though the state has an `Undeploying`
that the deploy activity and a new actor's init already handle. A unit standing up thus seemed to be deploying,
and the deploy button's mixed selection held it back, though the order deploys it again once it has stood up.
Decision: engine patch 0138 sets `Undeploying` there. Every other reader of the state in the engine and in our
code treats the two moving states alike or asks only whether the unit is undeployed, so the simulation doesn't
change; the scripts' `DeployState` now says `Undeploying` while the unit stands up.
Rejected: telling the two apart in our logic by the trait's condition tokens, which are private, or by the
animation, which not every toggle has; and leaving the case as a known gap, when the fix is one line and
upstream-able.

## D-405 — The original's key layout is the default, the engine's a choice (2026-12-25, M11h)
Context: Wenbo's word of 25 December asks for the original's commands; the plan's M11h makes its keys the default and
keeps the engine's. His folder holds no keyboard settings (the original keeps its defaults in its program), so the
layout comes from the public key lists of the original's manual. Decision: `mods/yr/hotkeys.yaml` overrides the
engine's and upstream ra2's definitions with the original's keys, so the hotkeys panel's reset gives back the
original's; an engine command whose key the original gives to another loses its key. `mods/yr/hotkey-layouts.yaml`
lists the engine's keys for those commands, and a Key layout dropdown in yr's copy of the hotkeys panel sets them or
the defaults through the engine's `HotkeyManager`, so the layout is the keys themselves. The view bookmarks keep the
engine's keys: the original's F1 to F4 belong to the spectators' statistics and the editor's overlays. Rejected:
writing the original's keys into the settings on the first start (the reset would undo them, and the game would
write settings unasked), and a layout setting beside the keys (two sources of truth). Consequences: one more copy of
an engine panel to bring over by hand at an engine update; a unit test reads the mod's hotkey files as the engine
does and fails on a key bound twice in one context.

## D-406 — Guard area is an order of its own, sharing the missions' measures (2026-12-25, M11h)
Context: the original's G has a unit guard the area where it stands. The engine's Guard follows an actor, and a stance
neither walks home nor ends with the next order. Our missions' `MissionPosture` already guards areas, but only for
the computer's houses and only in a mission, with teams, slaves and hunts besides. Decision: `AreaGuard`, a trait of
the player's units, resolves the order `AreaGuard`: it takes the cell as a post, sets the unit to attack anything,
calls it back once it follows an enemy past its guard range and a leash, walks it home when idle, and ends with any
order that isn't queued, giving back the stance it had; a stance the player picks meanwhile stays. The guard range,
whether a unit fights and whether it has gone too far moved into `GuardPost`, a static class both use. Rejected:
reusing `MissionPosture` for players (its teams and hunts don't apply) and a stance (it would not end with the next
order). Consequences: `MissionPosture`'s behaviour is unchanged, as its test maps show.

## D-407 — Waypoint loops close on the first waypoint; the waypoint key is a switch (2026-12-25, M11h)
Context: in waypoint mode the original closes a path into a loop when the player clicks its first waypoint again; the
community pages reached for M11h don't spell this out, so it rests on the Tiberian Sun and Red Alert 2 manuals'
description as commonly given. The original's Z is held while clicking. Decision: `WaypointLoop` remembers the cells of
a unit's move and the queued moves after it (a queued move given to an idle unit begins a path, so that a unit moved
before still closes its loop on the first waypoint clicked), offers `LoopWaypoints` above the engine's move over the
first cell, and gives the moves again through the engine's own queued move order whenever the looping unit falls idle,
so the moves wrap as a player's do; any order that isn't queued forgets the path, and the loop holds back while the unit
refuses moves, as a berserk one does. Z presses the engine's Queue Orders button, which is a switch: pressing it again,
or Escape, ends the mode, and units set off at the first click rather than at the release. Rejected: a held key, which
the engine's hotkeys don't offer for buttons. Consequences: the rocketeer, which flies, has no loop.

## D-408 — No power switch: the original Red Alert 2 has none (2026-12-25, M11h)
Context: the audit of 25 December listed a building's power switch among the original's commands. Tiberian Sun had
one; Red Alert 2 took it out, and only the Ares extension brought it back, as its documentation says. Decision: the
plan's item goes, and nothing is built. Consequences: the engine's power-down order and button stay unused in yr.

## D-409 — The original's skirmish lobby: Random deals every country, no fog, superweapons (2026-12-25, M11i)
Context: the original's Random can deal the Yuri side, its skirmish has the shroud but no fog of war, and its lobby can
forbid superweapons; upstream's Random picks between two sides, its fog is on and it has no such option. Decision:
`Faction@random` lists every country, so each is equally likely; the lint pass `CheckRandomFactions` fails rules where
a country the lobby offers can't be dealt; the fog checkbox is off by default and stays free; a
`LobbyPrerequisiteCheckbox@SUPERWEAPONS`, ticked by default, grants `global-superweapons`, which every superweapon
building requires. The test maps' shared rules no longer force the fog off, so a test map can keep the skirmish
default. Rejected: a random that picks a side and then a country (the original weighs countries). Consequences: Random
deals the Yuri side about one game in ten. Design: `docs/design/original-mechanics.md`.

## D-410 — A sound for each promotion, heard by the owner (2026-12-25, M11i)
Context: the original plays one sound for a veteran and another for elite, from `[AudioVisual]`; upstream plays one
level-up notification. Decision: the conditional trait `RankSound` on `^GainsExperience` plays its rank's sounds to the
owner when the rank's condition is granted, the importer writes each rank's sound, and `GainsExperience`'s
`LevelUpNotification` is cleared. A unit made with a rank is silent, since the condition is granted before it first
comes into the world; a unit promoted in a garrison or a transport is heard at the transport. Rejected: a second
notification on `GainsExperience` (it has one field, played for any level). Consequences: dogs, which have no
experience, take the traits out; a unit that gains two ranks at once plays both sounds.

## D-411 — Low power slows building by the original's sliding rule; engine patch 0140 (2026-12-25, M11i)
Context: the original slows building by the shortage of power times a penalty, between a least and a most pace
(ModEnc); the engine slows each queue by one flat modifier whatever the shortage, and the import set that modifier
from the least pace. Decision: engine patch 0140 adds `IProductionLowPowerModifier`, a player trait that answers the
modifier for every queue; the queues, their items and the production tooltip ask the queue, which asks the trait when
there is one. The player trait `LowPowerProduction` applies the rule in integers with the three numbers the import
writes. Why the mod-side alternative failed: the engine reads `ProductionQueueInfo.LowPowerModifier` directly in three
places, a queue's info is shared and read-only, and no modifier interface reaches it. Our mission houses' unlisted
buildings read it through the queue too. Rejected: a fixed modifier from the import (can't follow the shortage).
Consequences: without the trait the engine behaves as before, which keeps the patch upstream-able.

## D-412 — Spies: the Yuri refinery, and veterans for every side (2026-12-25, M11i)
Context: the original lets a spy into every building its rules mark spyable, with an effect that follows from what the
building is. A check of Wenbo's rules found the Yuri refinery spyable but without an effect here, and upstream gives a
spied barracks' or war factory's veterans only to a list of Allied and Soviet units. Decision: the Yuri refinery steals
as the other refineries do; `ProducibleWithLevel` moves to the infantry and vehicle templates, and to the aircraft the
war factory builds, and an import row takes it from a soldier or vehicle whose `Trainable` is off, since the engine
gives the levels directly; the war factory's aircraft are all trainable in Wenbo's rules, and a row over every aircraft
would flag the airfield's, which no spy's bonus reaches. Ships keep none: the shipyard takes no spy. A mission team's
rank counts from what its member already has. Rejected: making buildings spyable from `Spyable` at the import (every
spyable building already has its effect) and lists per side. Consequences: civilians and other unbuilt units carry the
trait unused, and the engine's trait goes by the owner's prerequisites rather than the factory, so a unit that its owner
gets another way after the spy, by a deploy, a crate or a script, also comes as a veteran, or a rank higher where a
deploy carries its experience over; the original's comes so only from a factory. Gating it on production would take an
engine change for a rare case, so it stays a known gap. Design: `docs/design/original-mechanics.md`.

## D-413 — The skirmish crate gives the original's powerups (2026-12-26, M11i)
Context: upstream's skirmish crate gives one of three sums, the map or a rank to its finder, while the original's draws
one of its powerups by the shares in Wenbo's rules, gives the rank and the bonuses to everyone near the crate, and gives
one vehicle of those its rules mark as a crate's goodie. Decision: the skirmish `crate` has one action for each powerup
the original's skirmish crate gives, and the import writes every share, the money's sum, the reach of the gifts around
the crate, the vehicles and the spawner's numbers; the around-gifts reuse the missions' crate traits. A new importer row
kind, `[[flagged_types]]`, lists our actors for the types of a list whose flag is set, and a new crate action,
`GiveRandomUnitCrateAction`, gives one unit picked among those with room, since the engine's gives every unit of its
list. Rejected: one crate actor per powerup drawn by the spawner, and the engine's unit crate with one vehicle.
Consequences: upstream's MCV for a player without a base stays. Design: `docs/design/original-mechanics.md`.

## D-414 — Ore grows and spreads as in the original (2026-12-26, M11i)
Context: the original's ore grows denser and spreads to its neighbours at a rate and under switches that Wenbo's rules
set, while upstream's lies as the map laid it. Decision: a world trait, `OreGrowth`, follows the released Red Alert
source's rule: a scan of the map a few cells a tick, two samples of the cells it sees, each half a map row long and
kept by the original's even-chance rule, and at the scan's end a step of growth for one and a seed in a neighbour for
the other. The import writes the scan's length and both switches; a new `boolean` conversion reads a yes or no as the
original does, and a `period_minutes` one refuses a rate under a tick. A scan takes exactly its ticks on any map, where
the source's rounding was only close on its fixed map size. A test-only Lua global, `Resources`, lets a map lay ore and
read it. Rejected: the engine's `SeedsResource` on every ore cell, and growing every cell every scan. Consequences:
Red Alert's rule stands in for Yuri's Revenge's, which no source we may read documents; the per-ore growth keys and a
map's own switch aren't read (known gaps).
Design: `docs/design/original-mechanics.md`.

## D-415 — High bridges can be destroyed and repaired (2026-12-26, M11i)
Context: the original's high bridge falls a section at a time under fire, kills what stands on a fallen section, and
comes back when an engineer enters the repairers' hut; the engine's elevated bridge is a fixed layer. Decision: each
piece of a deck is a section with health from the imported bridges' strength against heavy armor; destroyed, it makes
its cells of the layer impassable, kills what stands there and leaves a dead section, and both join the engine's
bridge layer so that the engine's bridge hut repairs and demolishes them, every hut, low bridges' too, looking a step
farther round itself than upstream's to reach a high bridge beyond its ramp: the missions' maps put every hut near a
high bridge within that reach, and no hut's reach spans two bridges. Engine patch 0141 is needed because nothing can
tell a locomotor that a custom layer's cell has changed, and a mod can't implement the bridge segment interface or
reach the bridge layer, both internal to the engine; the engine's own comment on the layer awaited bridge destruction.
Rejected: a layer of our own (a copy of the engine's, which still couldn't reach the locomotors), and the engine's low
bridge segments (buildings on the ground's cells). Consequences: a section falls after the strength's damage rather
than by the original's chance on each hit, the same on average; only force fire aims at it, and any warhead harms it
where the original's walls-only rule would; a section falls alone unless the blasts of what dies on it bring the next
down; broken ends, the falling explosions, a map's switch, the repair's sound and the units too tall to pass beneath
are known gaps. Design: `docs/design/original-mechanics.md`.

## D-416 — Checkpoints and a quick save; saving is tested end to end (2026-12-26, M11j)

A playtester wanted to save more often. Saving and loading from the menus work as upstream's do, which a new test map
now proves end to end (save, load, the replay's check, Resume, the game going on). On top, a single-player game saves
itself every five minutes of game time at the default speed, keeping the newest ten checkpoints in the Load menu, and
Command-S saves at once as a new save. Both are ours, after upstream's later AutoSave and quick-save key, because
upstream's AutoSave isn't in our engine and keeps its settings in the engine's settings file. The timer is in game
time and unsynced, since a save's orders never reach the simulation. Rejected: an engine patch backporting upstream's
AutoSave with its settings page, and checkpoints at mission objectives, which the original doesn't have either.
Consequences: no setting for the interval; quick saves pile up until the player deletes them in the Load menu.
Design: `docs/design/original-mechanics.md`.

## D-417 — The game menu's speed slider changes a single player's pace (2026-12-26, M11j)

A playtester missed the original's speed slider during play. The game menu now shows one in a single-player game, its
steps the mod's speeds. It changes only the pace: engine patch 0142 lets a world set a local timestep that the order
manager ticks by, while the simulation keeps reckoning game time by the lobby's speed, so timers, saves and replays
don't change. This revisits D-400's rejection: the patch is two lines, and the pace touches no simulated state, so no
order is needed for a single player. Rejected: changing the speed itself, which every player's simulation and the
saves share. Consequences: a loaded game opens at its lobby speed; multiplayer games keep no slider.
Design: `docs/design/original-mechanics.md`.

## D-418 — The game info window shows a score table once a game is over (2026-12-26, M11j)

A playtester found no statistics after a game, where the original shows each side's score. Once a game is over, the
info window's skirmish and mission panels show a table in place of their lists: the game's length, and for each side
the units and buildings it destroyed and lost and the credits it earned. It is mod-side chrome and logic over the
engine's statistics, with no engine patch. Rejected: opening the observers' statistics at the end, which needs a patch
and shows only once the menu is closed. Consequences: a mission's objectives are no longer listed at its end (its status
line still says whether it was accomplished); test maps gain two Lua helpers for what the screen shows, as the world
pauses at a game's end. Design: `docs/design/original-mechanics.md`.

## D-419 — Prism towers support each other, as the original's (2026-12-26, M11j)

A playtester found that our prism towers never linked up. `AttackPrismTower`, a port of the engine's sealed
`AttackTesla` with support added, replaces it on the tower: while a tower charges, its owner's idle towers in reach
beam it support one a tick, up to a cap, each adding a percentage to the shot, after which each rests. The import sets
the bonus, cap and rest from `[General]` and the reach from the tower's secondary weapon; a supported shot is drawn
thicker. Rejected: chains of support and allies' support, which only Ares has, and an engine patch to open
`AttackTesla`, since the port is small. Design: `docs/design/prism-support.md`.

## D-420 — Homing missiles fly at the original's speed (2026-12-26, M11j)

A playtester found that the Allied anti-aircraft missiles never caught aircraft. D-153 left shots' speeds
hand-written for want of a source for their unit, and upstream's missile speed is slower than some aircraft. The
import now reads `Speed` for weapons whose projectile is one of our missiles, as leptons a frame, the reading it
already gives a leaping unit's weapon; read so, the original's anti-aircraft missile outruns every aircraft, which
the original's play shows it does. Upstream's lock-on misses go from the anti-aircraft missiles. Rejected: importing
every shot's speed, whose unit no source confirms; a hand-written faster missile, which would be a number of ours in
place of the game's. Consequences: every missile's speed changes to the original's.

## D-421 — The AI gathers waves and keeps a base to defend (2026-12-26, M11j)

A playtester found the Normal AI aggressive but blind to an attack on its base. Upstream's squad settings send any
five units off at once and rush often, leaving the base empty, so the engine's defence squad found no one. Ours
gathers ten, waits a minute between waves, rushes a fifth as often and calls units from its whole base to its
defence. These are numbers of ours, as upstream's were: the original's AI teams live in its AI files, which no
import reads yet. Rejected: a module of ours that keeps a home guard, more code than the settings need.
Consequences: all three bots attack later and in larger waves. Design: `docs/design/bots.md`.

## D-422 — Shadows fall on a high bridge's deck (2026-12-26, M11j)

A playtester saw units on a high bridge cast their shadows on the water below. Every shadow-drawing site in the
engine measures down to the ground with `Map.DistanceAboveTerrain`, and a mod can't reach into it: the sprite
animation, the voxel renderable, the projectiles and the shadow traits each call it directly. Engine patch 0143 adds
an optional world trait interface, `IShadowSurface`, and `World.DistanceAboveShadowSurface`, which falls back to the
ground; the shadow sites call that. `ShadowsOnDecks` answers with the deck where it stands below the thing, else the
ground. The patch also gives the deck's layer `IsDestroyed`, since its terrain index can't tell a destroyed part
from one impassable by its art, which should still take shadows. Rejected: changing `DistanceAboveTerrain` itself,
which the simulation uses for flight and landings; replacing every shadow trait with ours, which can't reach the
sprite animation's built-in shadow frames.

## D-423 — The interface in Chinese: a language setting, fallback fonts and CJK line breaks (2026-12-26, M11k)

A friend's play-test asked for a Chinese version; Wenbo chose the Chinese interface first and a China faction after
it. The engine has no language choice (its `FluentCulture` is fixed, with a TODO), its fonts draw only the
characters of their own file, and `WrapText` breaks lines only at spaces, which Chinese doesn't have; none of the
three can be changed from the mod, so engine patch 0144 adds them as small, general pieces: `Player.Language`, a
`FluentLanguages` module that loads each language's files after the mod's own (Fluent lets a later file override a
message), `Fallbacks` on a font with `IFont.HasGlyph`, and `WidgetUtils.CanBreakBetween`. The mod translates only
its interface: upstream's common files, the RA2 interface and our own, into `mods/yr/fluent/zh/`; the game's own
text (unit names, briefings) comes from his string table and stays as his copy has it. The Chinese characters come
from the system's Hiragino Sans GB, mounted read-only from `/System/Library/Fonts`, so no font is downloaded or
committed; a machine without it leaves the fallback out. The choice takes effect when the game starts again, which
the settings offer at once. Rejected: switching every font to a CJK font when Chinese is chosen, which would change
the look of the English interface's Latin letters and digits; downloading Noto Sans CJK, which would put tens of
megabytes of font into the repository where macOS has its own; a live language switch, which would have to
rebuild every open widget's text.

## D-424 — China, a fourth side of Soviet twins (2026-12-26, M11l)

A play-testing friend asked for China, stronger than Russia, and Wenbo chose a full side of its own over a Soviet
country with a bonus. No file of the game has a China side, and no art is drawn for the remaster, so every China
type is a twin of a Soviet type (`docs/design/china-side.md`): it inherits the Soviet type, names its art, and asks
for China's buildings where the Soviet type asks for Soviet ones, so its numbers, sounds and art come from his
files through the Soviet type and the importer's values follow it. The twins are named `cn` and the Soviet name (a
building's without its `na`) and written by hand, each beside its Soviet file, and a pytest checks that every type
the whole Soviet side builds has one, with the Soviet prerequisites mapped exactly. The sidebar is the Soviet
side's (a `FactionSuffix` metric), the announcer and engineers speak as the Soviet side's, and the lobby flag is
drawn from the national flag's published geometry at import time, since it is in no file of his. China's name and
description are ours, in English and Chinese. What makes China stronger (its own units and a side bonus) comes in
M11m, as multipliers on the Soviet numbers, never as numbers of ours. Rejected: inheriting the Soviet buildings'
own names as prerequisites, which would let a China player build Soviet units and the Soviet side China's;
generating the twins, which would put a generator between the reader and the rules; a committed flag picture, which
would be the only picture in git.

## D-425 — China's own units and its side's bonus, as multipliers (2026-12-26, M11m)

The friend asked for a China stronger than Russia. Five of China's twins become units of its own
(`docs/design/china-side.md`): a heavy tank whose shots do 115 %, a super-heavy tank that mends itself as an elite
unit does from the day it is built, a conscript at 80 % of the price, a rocket launcher that reaches 120 % as far,
and a wall that takes half the damage; and every China type takes 90 % of the damage, from a template `^ChinaSide`
that each twin inherits. Each is an engine multiplier on the Soviet number, or for the mending a mechanic of the
original's whose pace the importer reads from the elite mending's own key (the tank drops the elite mending itself,
which would otherwise add a second one on promotion), so no number of the game's is typed and the import's values
still reach China. The names and descriptions are ours, in English and Chinese. Rejected: a bonus on the China
player (a condition granted by faction), which would follow captures both ways and put China's armour on a China
player's captured Allied units; a pace of ours for the Fortress tank's mending; and new weapons, which would need
art the remaster doesn't draw. A test map compares each type with its Soviet one, and a balance test has a China
bot play a Russian bot to the end five times, each from a corner its seed draws; China must win at least four (the
runner's new `--min-passed`), since a control with China's differences taken away won three of five; five runs
measure only roughly, so a doubtful verdict means playing it again.
