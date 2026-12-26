# Credits

This remaster is built on other people's open-source work. Every project whose
code or assets are used, or that we copy code from, is listed here with its
license (CLAUDE.md hard rule 6). Check a project's LICENSE file before copying
anything from it, and add it here in the same commit.

The original game data (Red Alert 2 and Yuri's Revenge) belongs to Electronic
Arts. None of it is in this repository: it is read from Wenbo's own installed
copy at import time and run time.

## Used

| Project | What we use | License | Source |
|---------|-------------|---------|--------|
| OpenRA | The engine: fetched by the Mod SDK at `ENGINE_VERSION`, built into `engine/` (not committed) | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA Red Alert 2 mod (OpenRA/ra2) | The base of this repository: `mods/ra2/`, `OpenRA.Mods.RA2/`, the Mod SDK scripts and packaging. Authors are listed in `mods/ra2/CREDITS` | GPL-3.0 (`LICENSE`) | https://github.com/OpenRA/ra2 |
| OpenRA/ra2 pull request #814 (penev92) | The port of the mod to engine `release-20250330`, merged in M2 (D-015), including `mods/ra2-content/` | GPL-3.0 (same project) | https://github.com/OpenRA/ra2/pull/814 |
| OpenRA Red Alert mod (`engine/mods/ra`) | The spy plane power's setup in `mods/yr/rules/`: an airstrike power that flies its plane over the target and leaves a camera, and its placeholder charge time | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA engine (`OpenRA.Mods.Common`) | `OpenRA.Mods.YR/StrikeTeam.cs` copies the placement arithmetic of `AirstrikePower.SendAirstrike`: where a team of planes enters the map and the offsets of its formation | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA engine (`OpenRA.Mods.Cnc`) | `OpenRA.Mods.YR/Traits/World/UniformVoxelCache.cs` loads an image's voxels as `VoxelCache` does, whose class is sealed; `OpenRA.Mods.YR/VoxelNormals.cs` maps one of the tables of `VoxelNormalsPalette` to the other (D-137, D-138) | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA engine (`OpenRA.Mods.Common`, `OpenRA.Game`) | `tools/art/` follows the engine's loaders, colour maths and sheet packing (`ShpTSLoader`, `TmpTSLoader`, `ImmutablePalette`, `PlayerColorRemap`, `Color`, `SheetBuilder`, `DefaultTileCache`) so that classic and HD art match what the engine draws, and their memory what it takes; `docs/design/classic-art-formats.md` describes the formats as those loaders read them | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA engine (`OpenRA.Mods.Cnc`) | `OpenRA.Mods.YR/Traits/Attack/AttackPrismTower.cs` ports `AttackTesla`'s charge-then-fire attack and adds the prism towers' support (D-419) | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OkLab (Björn Ottosson) | `oklab` in `tools/art/colour.py`: the conversion from linear sRGB and its matrices, from "A perceptual color space for image processing" (2020) | Public domain, or MIT (the post's own words, checked 2026-12-19) | https://bottosson.github.io/posts/oklab/ |
| Scale2x (Andrea Mazzoleni, 2001, for AdvanceMAME) | The rule of the algorithm, from its own page; `tools/art/pixel_scale.py` is written here and copies no code | No code copied | https://www.scale2x.it/algorithm |
| OpenRA engine (`OpenRA.Mods.Common`) | `OpenRA.Mods.YR/Widgets/TouchCheckboxWidget.cs` and `TouchSliderWidget.cs` draw as `CheckboxWidget` and `SliderWidget` do, with a box and a thumb of a size of their own (D-303); the files in `mods/yr/chrome/` whose headers name one of common's are laid out again from `engine/mods/common/chrome/` | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| OpenRA engine shaders and SDL2 platform | `platform/apple/metal/Shaders/` ports the engine's GLSL programs (`glsl/`) to MSL; `engine-patches/0001` changes `OpenRA.Platforms.Default` | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |
| SDL 3 (Sam Lantinga and contributors) | The iOS app's window, input and UIKit scene life cycle: release 3.4.22, built from its source release by `platform/ios/native/build-sdl2.sh` into the git-ignored `build/` (M12) | zlib (`LICENSE.txt`, checked 2026-12-22) | https://github.com/libsdl-org/SDL |
| sdl2-compat (Sam Lantinga and contributors) | The SDL 2 API that the engine calls, on SDL 3, in the iOS app: release 2.32.76, built from its source release by `build-sdl2.sh`; `platform/ios/native/patches/sdl2-compat-ios.patch` changes it for iOS, with a few of its lines as context (M12) | zlib (`LICENSE.txt`, checked 2026-12-22) | https://github.com/libsdl-org/sdl2-compat |
| OpenAL Soft (Chris Robinson and contributors) | The iOS app's audio: release 1.23.1, built from its source release by `platform/ios/native/build-openal.sh` (M12) | LGPL-2.0-or-later (`COPYING` and the source headers, checked 2026-12-22) | https://openal-soft.org |
| FreeType (The FreeType Project) | The iOS app's font rendering: release 2.13.0, built from its source release by `platform/ios/native/build-freetype.sh` (M12) | FreeType License or GPL-2.0-or-later, at the user's choice; we take the GPL (`LICENSE.TXT`, checked 2026-12-22) | https://freetype.org |
| Lua 5.1 (Lua.org, PUC-Rio) | The iOS app's script runtime: release 5.1.5, built from its source release by `platform/ios/native/build-lua.sh` (M12) | MIT (`COPYRIGHT`, checked 2026-12-22) | https://www.lua.org |
| FFmpeg (Konstantin Shishkov, Peter Ross, Daniel Verkamp and the FFmpeg developers) | `OpenRA.Mods.YR/FileFormats/Bink/` ports the Bink 1 demuxer (`libavformat/bink.c`), video decoder (`libavcodec/bink.c`, `binkdsp.c`, `binkdata.h`) and RDFT sound decoder (`libavcodec/binkaudio.c`, with the critical frequencies it takes from `libavcodec/wma_freqs.c`) at revision ae122d90 (M14, D-230) | LGPL-2.1-or-later (the files' headers, checked 2026-12-24), carried as GPL-3.0 under its section 3 | https://github.com/FFmpeg/FFmpeg |

## Tools run, not shipped (M6)

Programs the offline HD art pipeline runs on this Mac. They are never committed or shipped;
each lives in the worktree's git-ignored `build/` and is fetched from its project's own release.

| Project | What we use | License | Source |
|---------|-------------|---------|--------|
| Real-ESRGAN ncnn Vulkan (Xintao Wang) | `realesrgan-ncnn-vulkan` 20220424, macOS universal build, from release v0.2.5.0 of Real-ESRGAN (`realesrgan-ncnn-vulkan-20220424-macos.zip`, SHA-256 `e0ad05580abfeb25f8d8fb55aaf7bedf552c375b5b4d9bd3c8d59764d2cc333a`), run by `tools/art/upscale.py` | MIT (Real-ESRGAN-ncnn-vulkan `LICENSE`); built on ncnn (BSD-3-Clause) | https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan |
| Real-ESRGAN models (Xintao Wang et al.) | `realesrgan-x4plus-anime` and `realesr-animevideov3`, bundled in that build | BSD-3-Clause (Real-ESRGAN `LICENSE`) | https://github.com/xinntao/Real-ESRGAN |

## Referenced (read, not copied yet)

Studied in M2; the traits that could be ported are listed in
`docs/design/reference-mods.md`. Before porting anything, move the project to
"Used" and name the files and the commit copied from.

| Project | Why | License | Source |
|---------|-----|---------|--------|
| cookgreen/Yuris-Revenge | YR mechanics on engine `release-20200503`: slave miner, tank bunker, tractor beam, berserk, missile spawners | GPL-3.0 (`COPYING`, checked 2026-12-12) | https://github.com/cookgreen/Yuris-Revenge |
| Phobos-developers/YRpp (from Ares-Developers/YRpp) | The community's description of Yuri's Revenge's own classes: how a tag is found by its type (`TagClass.h`) and what enabling a trigger does (`TriggerClass.h`), for the mission player; that a turn rate is held to 127 (`Facing.h`, D-156) and what a radiation site holds (`RadSiteClass.h`, D-157). No code copied | None stated (checked 2026-12-21) | https://github.com/Phobos-developers/YRpp |
| electronicarts/CnC_Remastered_Collection | The original Red Alert source: how its INI reader (`INI.CPP`, `READLINE.CPP`, `SEARCH.H`) and fixed-point numbers (`FIXED.CPP`, `CCINI.CPP`) work, which `tools/import/ini.py` and `conversions.py` reproduce; how a type's `Speed` becomes leptons a frame (`_Scale_To_256`, `DRIVE.CPP`, `DISPLAY.H`; D-153); and how its triggers and teams work (`TRIGGER.CPP`, `TEVENT.CPP`, `TACTION.CPP`, `TEAM.CPP`, `TEAMTYPE.CPP`, `TECHNO.CPP`) and whose units the player commands and sees through (`DISPLAY.CPP`, `MAP.CPP`), for the mission player; how many a building's crew is, where a destroyed one's survivors come out and who leaves a sold one (`BUILDING.CPP` `How_Many_Survivors`, `Drop_Debris`, `Mission_Deconstruction`; D-155); how ore grows and spreads (`CELL.CPP` `Grow_Tiberium`, `Spread_Tiberium`, `MAP.CPP` `Logic`; D-414). No code copied | GPL-3.0 with additional terms (`LICENSE.md`, checked 2026-12-12) | https://github.com/electronicarts/CnC_Remastered_Collection |
| Ares-Developers/Ares | What Yuri's Revenge's own crew functions do, as Ares's hooks of them describe them by name and address (`BuildingClass_GetCrewCount`, `TechnoClass_GetCrew`, `BuildingClass_GetCrew`, `BuildingClass_Mi_Selling_Crew`, `BuildingClass_Mi_Selling_EngineerFreeze`; D-155), the derrick's pay (`BuildingClass_Update_ProduceCash`, `BuildingClass_ChangeOwnership_ProduceCash`; D-156) and the radiation site (`Hooks.RadSite.cpp`; D-157). Facts only, in our own words; no code copied | No license file (checked 2026-12-22), so nothing may be copied | https://github.com/Ares-Developers/Ares |
| electronicarts/CnC_TS_and_RA2_Mission_Editor | FinalAlert 2's tables of a mission's events, actions and script steps, and what each value stands for, for `tools/import/trigger_types.toml`, in our own words. No code copied | GPL-3.0 (`LICENSE.md`, checked 2026-12-19) | https://github.com/electronicarts/CnC_TS_and_RA2_Mission_Editor |
| Phobos-developers/Phobos | How Yuri's Revenge reads a type's `Speed` (`src/Utilities/INIParser.h` `ReadSpeed`, `docs/Fixed-or-Improved-Logics.md`), which `conversions.py` reproduces (D-153), and that the same page says survivors of a destroyed object come by chance (D-155); how the original's radiation site is made, fades, is strengthened and harms (`src/Ext/RadSite`, `src/Ext/Bullet/Body.cpp`), which our own `RadiationLayer` follows (D-157). No code copied | GPL-3.0 (`LICENSE.md`, checked 2026-12-21) | https://github.com/Phobos-developers/Phobos |
| ModEnc | The community's documentation of the original's INI keys, triggers, teams and scripts: facts, in our own words | Public wiki, nothing copied | https://modenc.renegadeprojects.com |
| Romanov's Vengeance | RA2 and YR units on a fork of the engine: infection, temporal erase, missile spawners | GPL-3.0 (`LICENSE`, checked 2026-12-12) | https://github.com/MustaphaTR/Romanovs-Vengeance |

## Developer tools

Used to build and check the project; none of their code is in the repository:
.NET SDK (MIT), Python (PSF-2.0) with ruff, mypy, pytest and the MCP SDK (MIT),
ShellCheck (GPL-3.0), Luacheck (MIT), GitHub CLI (MIT), LM Studio (proprietary,
local only).
