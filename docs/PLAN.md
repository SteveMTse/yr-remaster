# YR Remaster — Milestone Plan

This is the master plan for Claude Code. Work through the milestones in order, one
branch per milestone, with whole-milestone autonomy (CLAUDE.md §2). Every milestone
lists its **goal**, **tasks**, **what the local model writes** (docs/LOCAL_LLM.md),
**acceptance criteria** (all must pass before you report), and **ask Wenbo** points.

**The Mac comes first.** Wenbo wants a complete, polished macOS version (M0–M11)
before any iOS work starts (M12–M13). Keep the code portable from day one anyway:
no macOS-only APIs in game code, platform specifics behind small interfaces, and
nothing that assumes a mouse or keyboard deeper than the input layer. That keeps
the later iOS port cheap.

**Claude Code setting** is the model and effort Wenbo should select (`/model`,
`/effort`) for that milestone. Max is for the milestones with the most new,
unproven engineering.

| # | Milestone | Main risk it retires | Claude Code setting |
|---|-----------|----------------------|---------------------|
| M0 | Bootstrap repo, toolchain, CI, delegation | — | Opus 5.5, high |
| M1 | Stock OpenRA RA2 mod runs natively on the Mac with Wenbo's content | build chain | Opus 5.5, high |
| M2 | Current engine, `yr` mod skeleton, importers for rules and strings | data pipeline | Opus 5.5, high |
| M2b | Native Metal renderer (`OpenRA.Platforms.Metal`) and Apple frame pacing | rendering performance, iOS graphics | Opus 5.5, **max** |
| M3 | Yuri's Revenge Allied + Soviet additions | — | Opus 5.5, high |
| M4 | Yuri faction | new mechanics | Opus 5.5, **max** |
| M5 | Skirmish complete: AI, countries, superweapons, faithfulness harness | balance fidelity | Opus 5.5, high |
| M6 | HD art pipeline | art quality, memory | Opus 5.5, high |
| M7 | Campaign framework + YR Allied campaign (7) | mission tooling | Opus 5.5, high |
| M8 | YR Soviet campaign (7) | — | Opus 5.5, high |
| M9 | RA2 Allied campaign (12) | — | Opus 5.5, high |
| M10 | RA2 Soviet campaign (12) | — | Opus 5.5, high |
| M11 | macOS .app packaging and polish: **the Mac version is complete** | — | Opus 5.5, high |
| M11c | Cheats: the engine's developer mode as a Cheats tab, with god mode, promotion and a mission's win | — | Opus 5.5, high |
| M11d | A disk image that installs the game on Wenbo's other Macs; the cheats in every game; text input only for the focused widget | — | Opus 5.5, high |
| M11e | Fixes from his play-test: airships in crowds, shadows of models in the air, a short game's victory, trackpad controls | — | Opus 5.5, max |
| M12 | iOS feasibility spike: the engine boots to the main menu on iPad and iPhone | iOS runtime | Opus 5.5, **max** |
| M13 | iOS full port: touch controls, adaptive UI, content import, performance | touch UX | Opus 5.5, **max** |
| M14 | (stretch) Cutscenes and briefing videos | video playback | Opus 5.5, high |

---

## M0 — Bootstrap

**Goal:** a private repo based on OpenRA/ra2 with this kit in it, a verified
toolchain, and working LM Studio delegation.

Wenbo does the GitHub repo creation and the first push himself (docs/GETTING_STARTED.md).
You then:

1. Merge `kit.gitignore` into `.gitignore` and delete `kit.gitignore`. Confirm that
   `engine/`, `generated/`, `build/`, `.delegation/`, `mods/yr/**/imported/`,
   `mods/yr/maps/`, and all game-data extensions are ignored.
2. Add a pre-commit hook (`tools/git/pre-commit`, installed by `make hooks`) that
   rejects staged files with game-data extensions (`.mix .shp .vxl .hva .tmp .pal
   .csf .aud .bag .idx .bik .wav .map .mpr .yrm` and upscaled `generated/` art) or
   paths under the ignored folders. Upstream ra2 may already track a few small
   files with these extensions (its own art, palettes or sounds): list them with
   `git ls-files` and put exactly those paths in `tools/git/allowlist.txt`, so the
   hook blocks only new additions.
3. Record the toolchain in `docs/STATUS.md`: macOS, Xcode, Xcode CLT, .NET SDKs and
   workloads (`dotnet --info`, `dotnet workload list`), Python, Homebrew, `gh`, `lms`.
4. Install the missing build dependencies the engine's `INSTALL.md` asks for on
   macOS (via Homebrew and the official .NET installer), but nothing that needs
   `sudo` without asking.
5. Check delegation: `python3 tools/llm/delegate.py --list-models`; run one trivial
   delegation (for example "write a Python function that validates a .mix filename")
   and log it; confirm the `lmstudio` MCP server shows up in `/mcp` (needs
   `python3 -m pip install mcp`).
6. Create `docs/CREDITS.md` (OpenRA, OpenRA/ra2, and later any referenced mods).
7. Install the developer tooling (`python3 -m pip install -r requirements-dev.txt`,
   `brew install shellcheck luacheck`). Run `ruff`, `mypy` and `pytest` locally,
   and confirm the CI workflow (`.github/workflows/ci.yml`) is green on the M0 PR.
   Keep the CI's .NET version in step with the engine.
8. Do a first end-to-end rehearsal of the review loop (docs/LOCAL_LLM.md) on a
   small real task, for example the pre-commit hook itself: spec, model draft,
   review comments, revised draft, `code-reviewer` subagent pass.

**Acceptance:** the hook rejects a staged dummy `test.mix`; the delegation round
trip and one full review loop work; CI is green; the toolchain table is filled in;
`docs/STATUS.md` shows M1 next.


---

## M1 — Stock RA2 mod on the Mac

**Goal:** the unmodified upstream `ra2` mod builds and runs natively on Apple Silicon
with Wenbo's own game files.

1. Read `mod.config` (`ENGINE_VERSION`, `MOD_ID`) and the Mod SDK `Makefile`. Build
   with the engine version the mod pins, as-is.
2. Confirm the build is native arm64: the .NET runtime is `osx-arm64`, and `file` on
   every native dylib (SDL2, FreeType, OpenAL, Lua) shows `arm64`. If the fetched
   native libs are x86_64-only, build or fetch arm64 ones (Homebrew) and document how.
3. Write `tools/import/install_content.py`:
   - input `--source $YR_ORIGINAL_DIR`, output the OpenRA content folder for a mod id;
   - knows the required files for RA2 (`ra2.mix`, `language.mix`, optional
     `theme.mix`) and, for later, YR (`ra2md.mix`, `langmd.mix`, `thememd.mix`, plus
     whatever else the mod's content definitions list). **Discover the real list**
     from the mod's content-installer YAML and Wenbo's folder, rather than trusting
     this list;
   - copies (never moves); records name, size and SHA-256 in
     `generated/content-manifest.json`; `--verify` mode; `--dry-run`.
4. Run the game, start a skirmish against the AI, play for 2 minutes, and take
   screenshots of the main menu, the skirmish lobby and in-game.
5. Record the **OpenGL baseline** for the Metal renderer (M2b): the engine's frame
   time and FPS (its perf graph / `Debug.PerfText`), CPU and memory of the game
   process, at the display's resolution, in the skirmish scene, written down so
   it can be repeated.

**Local model writes:** argparse/CLI scaffolding and hashing code for the
installer; the README section for the installer.

**Acceptance:** `make` succeeds from a clean clone; the game launches from
`./launch-game.sh`; a skirmish runs at the display's resolution with sound;
screenshots in `docs/reports/M1/`; the installer is idempotent and `--verify` passes.

**Ask Wenbo:** only if his game folder is missing expected files.


---

## M2 — Current engine, `yr` mod skeleton, importers

**Goal:** the project runs on the current OpenRA stable release, has its own `yr`
mod that loads both RA2 and YR content, and has the data pipeline that turns
Wenbo's INI and CSF files into OpenRA data at import time.

1. **Engine upgrade.** Find the newest OpenRA stable release tag (it was
   `release-20250330` when this plan was written; check GitHub for newer). Upgrade
   `ENGINE_VERSION` and run the engine's mod-update rules
   (`./utility.sh ra2 --update-mod <old-release> --apply`, or whatever the current
   utility calls it). Fix what remains by hand. Check the engine's target .NET
   version. Record it, and note that iOS will need a supported .NET with a
   maintained iOS workload (.NET 10 LTS as of late 2026). **Ask Wenbo before
   retargeting the engine's .NET version.**
2. **Mod skeleton.** Create `mods/yr` by copying `mods/ra2` (keep `mods/ra2`
   untouched as the reference). Set `MOD_ID="yr"` in `mod.config`, give it a new
   title, and create a C# project `OpenRA.Mods.YR` that references
   `OpenRA.Mods.RA2`/`Common`. Add the YR archives to the mod's content definitions
   and package list, in the same load order the original game uses (expansion
   archives override base ones).
3. **Archive and file access.** Confirm the engine can list and read files inside
   Wenbo's YR `.mix` archives (the utility's list or extract commands). Build a tiny
   `tools/import/mixls.py` only if the utility can't do it.
4. **Rules importer** (`tools/import/rules_from_ini.py`):
   - reads `rulesmd.ini` and `artmd.ini` (from the YR archives) and `rules.ini` /
     `art.ini` (RA2) out of Wenbo's content;
   - uses a committed mapping table `tools/import/ini_mapping.yaml`: INI key →
     OpenRA trait field, plus unit conversions;
   - writes `mods/yr/rules/imported/values.yaml` (git-ignored), loaded **last** in
     `mod.yaml`, so it only overrides numeric fields (HP, cost, build time, speed,
     sight, armor type, weapon damage, ROF, range, warhead versus-percentages,
     prerequisites, tech level, owners);
   - the hand-written `mods/yr/rules/*.yaml` hold structure (traits, templates)
     with neutral placeholder values, so the mod still loads (with odd balance)
     before import;
   - `make import` runs every importer; `make` fails with a clear message if the
     imported files are missing.
   - **Unit conversions:** derive cell distance (RA2 leptons vs OpenRA WDist), time
     (RA2 frames vs OpenRA ticks at the chosen game speed), speed and ROF from the
     engine and the original's documented formulas. Write the derivation in
     `docs/DECISIONS.md`, and put unit tests on the conversion functions.
5. **Strings importer** (`tools/import/csf_to_fluent.py`): parses Wenbo's `.csf`
   string tables into a git-ignored Fluent file
   `mods/yr/fluent/imported/game.ftl`, keyed by the original label names
   (sanitized). Committed YAML, Lua and chrome refer to these keys only.
6. **Feature inventory.** Generate `docs/FEATURES.md` from the type lists in
   Wenbo's `rulesmd.ini` (`[InfantryTypes]`, `[VehicleTypes]`, `[AircraftTypes]`,
   `[BuildingTypes]`, `[SuperWeaponTypes]`, countries/sides). One row per type, with
   columns: owner side(s), exists in upstream ra2? (Y/partial/N), mechanics needed,
   milestone, status. Commit only the type IDs and your own notes, no descriptions
   from the game.
7. **Reference study.** Read (don't copy yet) the GPL community projects that
   already have YR content on OpenRA: `cookgreen/Yuris-Revenge` (pinned to an old
   engine) and Romanov's Vengeance (RA2 plus YR units). Note in `docs/FEATURES.md`
   which of their traits could be ported. Check their LICENSE files first.

**Local model writes:** CSF binary parser (spec: header, label and string
records; UTF-16 strings stored bit-inverted; give the model the format spec you
wrote, never real file bytes); INI parser with duplicate-key handling; mapping-table
→ YAML emitter; unit tests for conversions; first draft of `ini_mapping.yaml` rows
for simple numeric keys.

**Acceptance:** the game launches as the `yr` mod, at the current engine, with YR
archives loaded (prove it with a YR-only asset visible in the map editor or a debug
listing); `make import` produces `values.yaml` and `game.ftl` with no warnings;
conversion unit tests pass; `docs/FEATURES.md` is complete; the importers run in
under 30 s.

**Ask Wenbo:** the .NET retarget (if needed).


---

## M2b — Native Metal renderer and Apple frame pacing

**Goal:** the game renders through Metal instead of OpenGL on the Mac, as fast or
faster than the OpenGL baseline measured in M1, with the same pictures. Wenbo wants
Apple's own graphics and game APIs for the best performance (D-013). This comes
right after M2 because the renderer interfaces change between engine releases.

The engine picks its renderer by name: `Game.Platform=<Name>` loads
`OpenRA.Platforms.<Name>.dll` (engine `Game.cs`). So this is our own assembly, not
an engine fork.

1. **Design note** `docs/design/metal-renderer.md`: map every member of the
   engine's `IPlatform`, `IPlatformWindow`, `IGraphicsContext`, `IVertexBuffer<T>`,
   `IShader`, `ITexture`, `IFrameBuffer` (engine `PlatformInterfaces.cs`) to Metal;
   threading (the engine's `ThreadedGraphicsContext`); blend modes, scissor and depth
   as the GL backend uses them; how window, input and audio stay on SDL2.
2. **Native layer** `platform/apple/metal/` (Swift, a Swift package built by a
   script into `libyrmetal.dylib`, arm64; D-014): a small C API exported with
   `@_cdecl` over Metal (device, command queue,
   `CAMetalLayer` from `SDL_Metal_CreateView`, buffers, textures, pipelines,
   render passes, present with `CAMetalDisplayLink`/`CADisplayLink` pacing for
   ProMotion). The same sources must build for iOS (M12). Every exported
   function is plain C types only, so the C# side can P/Invoke it.
3. **Shaders:** port the engine's four GLSL shaders (`glsl/combined.*`,
   `glsl/model.*`) to Metal Shading Language, compiled into a `.metallib` at build
   time.
4. **`OpenRA.Platforms.Metal`** (C#): implements the interfaces by P/Invoke into
   the native layer; window, input, cursor and audio reuse the Default platform's SDL2 and
   OpenAL code by composition, not by copying.
5. **Pixel parity:** a capture mode that renders the same replay frames with
   `Default` and `Metal`, and a script that diffs them; differences above a small
   tolerance fail.
6. **Performance:** frame time (CPU and GPU) and memory on the M1 baseline scene and
   a large late-game skirmish, both renderers, in the report.
7. Make `Metal` the default on Apple platforms; keep `Default` (OpenGL) selectable
   as the fallback.

**Local model writes:** MSL shader ports (from the GLSL, verified by the parity
test); the C# P/Invoke declarations and wrapper classes behind your interfaces;
the native layer's buffer and texture functions behind your Swift API; the diff script.

**Acceptance:** skirmish and map editor render through Metal with no visual
regressions (parity diffs within tolerance, screenshots); frame time is no worse
than OpenGL on both scenes and the numbers are in the report; Xcode's Metal API
validation (`MTL_DEBUG_LAYER=1`) reports no errors during a 10-minute skirmish.

**Ask Wenbo:** only if parity can't be reached for some effect; present the closest
Metal result side by side.


---

## M3 — Yuri's Revenge Allied + Soviet additions

**Goal:** every YR-era Allied and Soviet unit, structure and mechanic from
`docs/FEATURES.md` that upstream ra2 lacks is in the `yr` mod and works in skirmish.

Typical items (check against FEATURES.md): Guardian GI (deploy, anti-armor mode),
Robot Tank (needs a Robot Control Center; mind-control immune), Battle Fortress
(passengers fire out), Tank Bunker, Siege Chopper (deploy into artillery), Boomer
(missile sub), Industrial Plant (cost and build-time reduction), plus any YR changes
to existing RA2 units.

For each item: structure YAML → imported values → C# trait if needed → a test map in
`mods/yr/maps/test/` that exercises it → screenshot. Reuse upstream ra2 traits
wherever possible.

**Local model writes:** actor YAML blocks from a filled-in spec; NUnit tests;
small TraitInfo/Trait pairs once you've written the design and interfaces.

**Acceptance:** every M3 row in FEATURES.md is ✅ with a test map; `make check` and
`make test` pass; a full skirmish (both sides AI) runs 20 minutes without
exceptions.


---

## M4 — Yuri faction

**Goal:** a complete, playable Yuri side.

Mechanics to design and implement (list from FEATURES.md, likely including):
mind control with capacity, and the Mastermind overload; the Grinder (units in →
credits); Cloning Vats (copies infantry); Bio Reactor infantry garrison for power;
Slave Miner deploy/undeploy with slaves that harvest; Gattling weapon spin-up;
Magnetron lift and drag; Floating Disc that drains power and money; Chaos Drone
berserk gas; Virus poison cloud; Genetic Mutator (infantry → Brute); Psychic
Dominator; Psychic Radar; Psychic Tower; Brute melee; Yuri Prime / Yuri Clone
psychic abilities; plus the Yuri sidebar and chrome.

Mind control also settles what becomes of a controlled transport's passengers. The
engine hands them to the controller with the transport, and one unloaded while it is
controlled stays the controller's when the control ends. M3b left that as it is for
every passenger, Boris included (`docs/design/m3b-spawned-actors.md`, the row on a
transport carrying Boris).

Approach: first write a design note for each mechanic in `docs/design/<mechanic>.md`
(behaviour, edge cases, OpenRA traits to reuse, new traits needed, interactions with
existing traits such as Capturable and Mobile). Then implement the mechanics in order
of how many units depend on them: mind control first, then the economy (Slave
Miner), then the rest.

**Local model writes:** design-note first drafts (from your bullet points); unit
tests per mechanic; YAML for units once their traits exist; sidebar/chrome YAML
boilerplate.

**Acceptance:** all Yuri rows ✅ with test maps; skirmish Yuri vs Allied and Yuri vs
Soviet with AI on all sides runs 30 minutes without exceptions; screenshots of each
superweapon and of mind control in action.


---

## M5 — Skirmish complete + faithfulness harness

**Goal:** the skirmish plays like the original: countries, AI, superweapons, tech
buildings, and numbers that match.

1. Country bonuses and unique units for every country.
2. Tech buildings (oil derrick, hospital, machine shop, airport and so on) and
   their effects.
3. Superweapons and their timers, warnings and EVA notifications (by string ID).
4. Bot AI: tune OpenRA's modular bot for each side, including Yuri-specific
   behaviour (using the Grinder, mind-control targeting).
5. **Faithfulness harness** `tools/fidelity/`:
   - **rules diff**: for every actor and weapon, compare effective OpenRA values
     (from the merged rules via the engine) against the imported INI values; report
     mismatches and missing mappings;
   - **combat checks**: scripted Lua test maps (unit A vs unit B, building vs
     unit) that log time-to-kill; compare with the value expected from the INI
     formulas (damage × versus% / ROF); tolerance ±10 %;
   - generate `docs/reports/fidelity.md`.

**Local model writes:** Lua combat-test map scripts from a template; report
formatting; AI YAML variants.

**Acceptance:** the rules diff has no unexplained mismatches (explained ones are
documented); at least 40 combat checks pass within tolerance; a 4-player FFA with
mixed sides runs to completion.

**Ask Wenbo:** play two skirmishes (he decides if it "feels like YR"); collect his
notes into issues before closing.


---

## M6 — HD art pipeline

**Goal:** optional HD versions of the 2D sprites, generated locally from Wenbo's own
files and stored only in the content folder.

Facts to design around:
- Vehicles and many aircraft in RA2 are **voxels** (VXL/HVA) rendered in 3D by the
  engine, so upscaling doesn't apply to them; improve them, if at all, through render
  settings (resolution, lighting).
- Infantry, buildings, terrain tiles, overlays, animations, cameos and UI are
  **palette-indexed SHP/TMP** sprites. A fixed palette range carries player colour
  (check the exact remap indices in the mod's palette definitions; RA2 is commonly
  16–31). Index 0 is transparent, and shadow frames are stored separately (see
  `ShadowStart` and the like in the sequences).

Pipeline (`tools/art/`):
1. Decode frames + palette → RGBA, a player-colour **mask** (from the remap
   indices), and a shadow mask, one PNG set per sequence.
2. Upscale RGBA ×2 or ×4 with a local upscaler on the Mac (candidates:
   `realesrgan-ncnn-vulkan` macOS build, or PyTorch on MPS with an ESRGAN-family
   model suited to pixel art). Upscale the masks with nearest-neighbour and clean
   alpha edges.
3. Recombine into the format the engine's HD sprite support expects. **Study how the
   engine already loads HD art** (it gained better HD support in release 20250303,
   for example the Tiberian Dawn HD content) and copy that mechanism, including how
   player colour is applied to HD sprites (often a separate mask or tint pass).
4. A setting to switch between classic and HD art at run time.
5. **Prototype first:** one infantry type, one building, one terrain theatre tile
   set. Make a side-by-side comparison sheet for 2–3 offline upscalers plus
   MetalFX spatial upscaling of the classic art at run time (through the M2b
   renderer; no extra files on disk), then **stop and ask
   Wenbo to pick** before batch processing.
6. Batch with resume support, a progress log, and per-sequence error reports.
   Keep the scale factor a setting: the later iOS port (M13) will likely need ×2 at
   most on iPhone for memory.

**Local model writes:** the SHP/TMP decoders (from the format spec you write);
batch orchestration; comparison-sheet generator; unit tests with synthetic sprites.

**Acceptance:** HD toggle works on the Mac; player colours remap correctly in HD; no
halo artifacts on transparent edges at 100 % zoom (screenshots); texture memory use
measured and reported for ×2 and ×4.


---

## M7 — Campaign framework + YR Allied campaign (7 missions)

**Goal:** the tooling to rebuild any original mission, plus the first campaign.

1. **Map importer.** Check whether the ra2 mod/engine utility already imports RA2
   maps (look for an import command in `./utility.sh yr --help`). If not, write one
   in `OpenRA.Mods.YR` modelled on the engine's Tiberian Sun map importer:
   terrain, overlays, structures, units, waypoints, cell tags.
2. **Trigger dump** `tools/import/triggers_dump.py`: parse a mission map's INI
   sections (`[Triggers] [Events] [Actions] [Tags] [TeamTypes] [TaskForces]
   [ScriptTypes] [AITriggerTypes] [VariableNames] [Waypoints] [CellTags]`) into a
   readable JSON graph with event and action **type names** (write the
   ID → meaning table yourself from public modding documentation). Output goes to
   `generated/missions/<id>/triggers.json` (git-ignored, because it's derived from
   EA data).
3. **Mission framework** `mods/yr/scripts/campaign.lua`: shared helpers for
   reinforcements, teams following scripts, timers, objective wiring, cell-tag
   triggers, EVA announcements by string ID, and briefing display.
4. **Assembly.** `make missions` combines each imported map with our committed
   `mods/yr/missions/<id>/<id>.lua` and overlay YAML into a playable map in
   `mods/yr/maps/campaign/` (git-ignored).
5. Rebuild the seven Allied missions one at a time: dump triggers → write the Lua
   (draft through delegation, then review) → play-test to victory **and** check the
   main failure conditions → screenshot.
6. Campaign menu, mission order, briefing screen with the original briefing text
   (by string ID).

**Local model writes:** first-draft Lua for each mission from the trigger JSON
plus the framework API doc; the event/action table formatting; teamtype → Lua
conversions.

**Acceptance:** all 7 missions can be won and lost as designed; every original
objective is present; no Lua errors in the log; a play-through note per mission in
the report.

**Ask Wenbo:** where the original relies on something the engine can't reproduce
exactly, propose the closest substitute and ask.


---

## M8 — YR Soviet campaign (7)
## M9 — RA2 Allied campaign (12)
## M10 — RA2 Soviet campaign (12)

Same process and acceptance as M7, reusing the framework. The RA2 campaigns use
RA2-era tech (no YR units unless the mission had them): add a per-campaign rules
overlay that restricts the tech tree to the original's. Delegate the first-draft
Lua heavily. Review and play-test every mission yourself before marking it done.


---

## M11 — macOS app packaging and polish (Mac version complete)

1. Build a self-contained `YR Remaster.app` (arm64) with the Mod SDK's macOS
   packaging scripts, ad-hoc signed (`codesign --force --deep -s -`). It's for
   Wenbo's own Mac only, so there's no notarization. (Superseded: a script of our
   own packages it, see D-242.)
2. Retina-correct rendering through the Metal renderer (M2b), full-screen and
   windowed modes, the macOS Game Mode category (`LSApplicationCategoryType`
   `public.app-category.strategy-games` in Info.plist), Game Controller framework
   support (optional), and a settings screen for classic/HD art.
3. A first-run content check that points to `install_content.py` (or an in-app
   folder picker, sharing logic with iOS). (Superseded: the engine's installer
   looks in folders, see D-241.)

**Acceptance:** the .app runs from `/Applications` on a clean user account after
the content install; no dependency on the repo checkout.


---

## M11c — Cheats

Added at Wenbo's request of 24 December (D-246, `docs/design/cheats.md`).

1. The game menu's Debug tab and the lobby's checkbox are called Cheats, with
   every cheat of the engine's developer mode.
2. God mode: while it is on, weapons do no harm to the player's units and
   buildings.
3. Promote selected: each of the player's selected units that can rise a rank
   rises one.
4. Win mission: a mission ends at once, won. The button shows only in a mission.

**Acceptance:** test map `cheats` passes; a drawn run shows the Cheats tab in a
skirmish and in a mission, god mode keeping the player's units unharmed, and a
mission won by the cheat; `make check`, `make test` and the unit tests pass.

## M11d — A disk image for his other Macs

Added at Wenbo's requests of 24 December (D-249, D-246 amended, D-262; `docs/design/mac-app.md`).

1. `platform/macos/make-dmg.sh` makes a disk image of the app, the game's files
   from the account's content folder, a script that installs them for the
   account that opens it, and a read-me. The image is for his own Macs: it
   never goes into git or online.
2. Signing and Gatekeeper stay as they are: the app is ad hoc signed, and
   nothing takes the quarantine flag away.
3. Every game has the cheats, a skirmish as well as a mission.
4. On a Mac the game takes text only while it has the keyboard and a widget
   has the keyboard's focus, with SDL's caret on that widget: it took text from
   its start, with its caret at the window's corner, where macOS brought up its
   input UI, and the pointer flickered on his second MacBook.

**Acceptance:** an image made with the real tools installs the game on his
second MacBook, into an account that hasn't got its files, and leaves them as
they are on a second run; the app in the image is signed whole; the maker's
and the installer's tests, `shellcheck` and `make test` pass; a drawn run of
`cheats-tab-skirmish` opens the Cheats tab from the start of a skirmish; the
game brings up no input UI before a text field has the focus, and the lobby's
chat field still takes text; the window's tests pass.

---

## M11e — Fixes from his play-test

Added at Wenbo's play-test video and requests of 24 December (D-263 to D-266;
`docs/design/trackpad.md`).

1. Airships bomb their target in a crowd: aircraft that push each other apart
   kept them from coming close enough.
2. The shadow of a model in the air falls straight below it, and a model's
   shadow is drawn into the sheet that holds it.
3. A short game's victory comes once the last enemy building and construction
   vehicle are gone, whatever units are left: a test map proves it.
4. A trackpad moves the map by a two-finger swipe and zooms it by a pinch; a
   mouse wheel still zooms.

**Acceptance:** `airship-crowd` passes, and failed before the fix; render parity
passes with the airships' and tanks' shadows staged; `conquest` passes, and
fails when units count for the short game; the trackpad's tests pass, and a
trial that posts trackpad scrolls into the game's own queue moves the map;
`make check` and `make test` pass.

## M11f — A game at three times the pace

Added at Wenbo's question of 25 December, "Is there a way to play with fastward. Like 2x or 3x" (D-400).

1. The speed menus of the skirmish lobby and the mission browser offer a speed three times Normal.
2. The two fastest speeds say their multiple, so that 2× and 3× can be found.

**Acceptance:** the speed is in `mod.yaml` with its label; `make test`, whose Fluent check resolves every
speed's name, passes; a four-AI game's simulation runs faster than the new speed asks.


## M11g — What a friend of Wenbo's found

Added at Wenbo's messages of 25 December, "More bugs found by my friend", with his friend's notes. Each finding
gets an automated test that would have caught it.

1. The deploy button deploys a selection's undeployed units first, and undeploys only a selection that has all
   deployed (D-401).
2. A harvester whose field runs out looks for ore as far as the original's scans say (D-402).
3. A unit ranks up as the original's rule says, also by what it destroys from inside a building.
4. What keeps a player in the game is what the original counts: defences do, types it calls insignificant
   don't (D-403).
5. A script that presses a stance by a name no stance has gets a script error, as the engine's own setter gives.

**Acceptance:** `mixed-deploy`, `harvester-reach`, `conquest`'s `defences-hold`, `promotion`'s
`garrison-earns-rank` and `mission-teams`' `refuses-unknown-stance` pass; `harvester-reach` fails with
upstream's search radii; the importer's tests cover the new row option and rows.

## M11h — The original's commands

Added at Wenbo's word of 25 December, "You will need to recover all features, actions, 玩法 from the original
game", after an audit of every command and mechanic against the original.

1. The original's key layout is the default, the engine's stays as a choice.
2. Waypoint mode, with paths that loop; follow a unit; next and previous unit; guard an area.

The audit's third item, a building's power switch, went: the original Red Alert 2 has none (D-408).

**Acceptance:** a test map gives each command through its key or button and checks what the units do.

## M11i — The original's mechanics

Added with M11h, from the same audit.

1. Ore fields grow and spread as the original's rules say.
2. High bridges can be destroyed and repaired.
3. Random deals the Yuri side too; a skirmish starts without fog, and the lobby has the original's options.
4. A spy in each building does what the original's does, the Yuri side's included; low power slows building by
   the original's rule; skirmish crates are the original's kinds; promotion is announced.

**Acceptance:** each mechanic has a test map that passes, and the faithfulness harness finds no new difference.

---

## M12 — iOS feasibility spike

**Goal:** prove that the engine and the `yr` mod can boot to the main menu and render
a skirmish map on **iPad and iPhone** (simulator first, then a real device signed
with Wenbo's free Apple ID). This is a spike: ugly is fine, it just has to work.

Key problems and the intended approach (verify each before committing to it):

1. **.NET on iOS.** Create `platform/ios/YRHost` as a `net*-ios` app project
   (`dotnet workload install ios`). OpenRA is reflection-heavy and loads mod
   assemblies dynamically, and iOS forbids JIT:
   - build with the Mono AOT compiler **plus the interpreter as fallback**
     (`UseInterpreter=true`) and **trimming off** at first;
   - replace runtime assembly loading (the engine's ObjectCreator loads the
     `Assemblies:` listed in `mod.yaml` from disk) with a static map from assembly
     name to already-referenced assembly. Do this through a small engine patch with
     a platform hook, not a rewrite;
   - look for `Reflection.Emit`, `Expression.Compile`, and dynamic codegen in the
     engine; confirm the interpreter handles them or patch them out.
2. **Native libraries.** Build SDL2, OpenAL Soft, FreeType and Lua 5.1 for
   `ios-arm64` and `ios-arm64-simulator` as `.xcframework`s with scripts in
   `platform/ios/native/` (pinned versions, reproducible). Map the engine's
   `DllImport` names to them (for static linking that's `__Internal` plus a
   `NativeLibrary` resolver; otherwise embedded frameworks). Pick one approach and
   write down why in DECISIONS.
3. **Graphics.** Plan A: the M2b Metal renderer, with its Swift native layer built for
   `ios-arm64` and the simulator. Plan B, only if Plan A is blocked: SDL2 with
   OpenGL ES 3 (deprecated by Apple) or ANGLE. Record which one works.
4. **Files.** The mod's files are bundled read-only in the app; the support folder
   (settings, logs, replays, content) is the app's `Documents/`. For the spike,
   copy the content in with the simulator's file system or Finder file sharing
   (`UIFileSharingEnabled`), not committed anywhere.
5. **Lifecycle.** Handle SDL background/foreground events: pause, and don't render
   in the background.
6. **Signing.** Development signing with Wenbo's free Apple ID team in Xcode. He has
   to add the account in Xcode himself; **ask him** when you get there. Note the free
   tier limits (profiles expire after 7 days; only a few side-loaded apps per device).

**Local model writes:** native-lib build scripts (CMake toolchain flags per
library) as drafts; Info.plist and entitlements boilerplate; GLSL → GLSL ES shader
ports (each one verified by compiling it on device); the DllImport mapping table.

**Acceptance:** on the iPad simulator, iPhone simulator, and at least one real
device: the main menu renders; a skirmish map loads and units move when ordered
(mouse/trackpad on the simulator is fine); a crash log, if any, is understood.
Report includes measured FPS, memory use, and a go/no-go recommendation with the
remaining iOS risks.

**Ask Wenbo:** Xcode account setup; and, if the spike shows iOS is infeasible with
.NET, present the alternatives with effort estimates and wait.


---

## M13 — iOS full port

**Goal:** the skirmish is fully playable by touch on iPhone and iPad.

1. **Touch control scheme.** Draft it in `docs/design/touch-controls.md`, then
   **ask Wenbo to approve it** before you implement. Starting proposal:
   - tap a unit: select; tap ground: move or context action; tap enemy: attack;
   - drag on the map: selection box; two-finger drag: pan; pinch: zoom;
   - long-press: force-fire / force-move menu;
   - double-tap a unit: select all of that type on screen;
   - on-screen modifier toggles: queue (shift), force-fire (ctrl), guard,
     deploy, stop, scatter;
   - edge-scroll is off; a minimap tap jumps the camera;
   - control groups: a collapsible strip with 1–0 buttons (tap = select, long-press
     = assign).
2. **Adaptive UI.** iPad: full sidebar. iPhone: a collapsible build drawer, larger
   hit targets (≥ 44 pt), safe-area aware, landscape only. Scale the chrome from the
   screen's points, not its pixels.
3. **Content import.** An in-game "Install game files" screen that opens the iOS
   document picker for a folder, verifies the required `.mix` files by name and
   hash (same manifest logic as `install_content.py`), and copies them into the
   content folder; with clear errors.
4. **Performance and thermals.** Target 60 FPS on Wenbo's devices in a mid-game
   skirmish; cap at 30 FPS on low battery; measure memory against iPhone limits;
   cut texture atlas sizes as needed.
5. **Lifecycle.** Autosave on background; restore on relaunch.
6. **Re-signing helper** `platform/ios/resign.sh`: rebuild and reinstall on a
   connected device (`xcodebuild` + `xcrun devicectl`), for the 7-day expiry of
   free-account profiles.

**Local model writes:** gesture-recognizer glue code from your design; UI layout
YAML variants; the re-sign script draft.

**Acceptance:** Wenbo can play a full skirmish on both his iPhone and iPad with no
keyboard or mouse; FPS and memory numbers in the report; the content import works
from the Files app.

**Ask Wenbo:** approve the control scheme (before implementation) and test it on his
devices (after).


---

## M14 — (stretch) Cutscenes and briefing videos

The originals are Bink videos, which the engine doesn't play. Options to evaluate
and **bring to Wenbo** with effort estimates: convert at import time with `ffmpeg`
(which decodes Bink) into a format a small native player (AVFoundation) can show
between missions, or into a format the engine can already play. Converted videos
live only in the content folder.


---

## Definition of done (every milestone)

- All acceptance criteria verified by running things, not by reading code.
- `make`, `make check` and `make test` pass from a clean clone (plus `make import`
  with content present). CI is green.
- Every quality-bar item in CLAUDE.md §7a holds: zero warnings, coverage reported,
  test maps and screenshots for every feature, design notes up to date.
- The `code-reviewer` subagent's final pass has no blocking findings, and its
  summary is in the PR body.
- The delegation table is in the report, with the share of lines drafted by the
  local model.
- No game data in git (the pre-commit hook passes; double-check `git ls-files`).
- `docs/STATUS.md`, `docs/FEATURES.md` and `docs/DECISIONS.md` are up to date.
- `docs/reports/M<N>.md` is written, the PR is open, and you've stopped.
