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

## Referenced (read, not copied yet)

Planned for M2 (docs/PLAN.md). Add a row here, with the license checked, before
porting anything.

| Project | Why | License | Source |
|---------|-----|---------|--------|
| cookgreen/Yuris-Revenge | YR content on an older OpenRA engine | _check in M2_ | https://github.com/cookgreen/Yuris-Revenge |
| Romanov's Vengeance | RA2 plus YR units on OpenRA | _check in M2_ | _find in M2_ |

## Developer tools

Used to build and check the project; none of their code is in the repository:
.NET SDK (MIT), Python (PSF-2.0) with ruff, mypy, pytest and the MCP SDK (MIT),
ShellCheck (GPL-3.0), Luacheck (MIT), GitHub CLI (MIT), LM Studio (proprietary,
local only).
