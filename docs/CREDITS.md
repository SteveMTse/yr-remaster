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
| OpenRA engine shaders and SDL2 platform | `platform/apple/metal/Shaders/` ports the engine's GLSL programs (`glsl/`) to MSL; `engine-patches/0001` changes `OpenRA.Platforms.Default` | GPL-3.0 (`engine/COPYING`) | https://github.com/OpenRA/OpenRA |

## Referenced (read, not copied yet)

Studied in M2; the traits that could be ported are listed in
`docs/design/reference-mods.md`. Before porting anything, move the project to
"Used" and name the files and the commit copied from.

| Project | Why | License | Source |
|---------|-----|---------|--------|
| cookgreen/Yuris-Revenge | YR mechanics on engine `release-20200503`: slave miner, tank bunker, tractor beam, berserk, missile spawners | GPL-3.0 (`COPYING`, checked 2026-12-12) | https://github.com/cookgreen/Yuris-Revenge |
| electronicarts/CnC_Remastered_Collection | The original Red Alert source: how its INI reader (`INI.CPP`, `READLINE.CPP`, `SEARCH.H`) and fixed-point numbers (`FIXED.CPP`, `CCINI.CPP`) work, which `tools/import/ini.py` and `conversions.py` reproduce. No code copied | GPL-3.0 with additional terms (`LICENSE.md`, checked 2026-12-12) | https://github.com/electronicarts/CnC_Remastered_Collection |
| Romanov's Vengeance | RA2 and YR units on a fork of the engine: infection, temporal erase, missile spawners | GPL-3.0 (`LICENSE`, checked 2026-12-12) | https://github.com/MustaphaTR/Romanovs-Vengeance |

## Developer tools

Used to build and check the project; none of their code is in the repository:
.NET SDK (MIT), Python (PSF-2.0) with ruff, mypy, pytest and the MCP SDK (MIT),
ShellCheck (GPL-3.0), Luacheck (MIT), GitHub CLI (MIT), LM Studio (proprietary,
local only).
