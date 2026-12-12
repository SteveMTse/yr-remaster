# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M2 — current engine, `yr` skeleton, importers (in progress)
- **Branch:** `m2-yr-skeleton`, stacked on `m1-stock-ra2` (PR #4), which is stacked
  on M0 (PR #3)
- **Next action:** create `mods/yr` and `OpenRA.Mods.YR` with its NUnit project.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ PR open | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ PR #4 open | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | 🔄 in progress | |
| M2b | Metal renderer in Swift (D-013, D-014) | ⬜ | |
| M3 | YR Allied + Soviet | ⬜ | |
| M4 | Yuri faction | ⬜ | |
| M5 | Skirmish complete + fidelity | ⬜ | |
| M6 | HD art | ⬜ | |
| M7 | Campaign framework + YR Allied | ⬜ | |
| M8 | YR Soviet campaign | ⬜ | |
| M9 | RA2 Allied campaign | ⬜ | |
| M10 | RA2 Soviet campaign | ⬜ | |
| M11 | macOS .app — Mac version complete | ⬜ | |
| M12 | iOS feasibility spike | ⬜ | |
| M13 | iOS full port | ⬜ | |
| M14 | Cutscenes (stretch) | ⬜ | |

## Current milestone tasks (M2)

- [x] Engine `release-20250330` (newest stable; .NET 6 unchanged) via upstream
      OpenRA/ra2#814 (D-015); `make`, `make check`, `make test` clean
- [x] Fix the PR's dead Chrono Miner teleport and world-actor survivor nudge
- [x] Installer follows the new content-installer mod (`ra2-content`); real
      `--dry-run`/`--verify` on `~/Games/RA2` unchanged (release `origin`)
- [x] Game starts on the new engine and loads the menu world from the installed
      content, with no content prompt
- [ ] Play-test: Chrono Miner teleport and survivors (needs the screen unlocked)
- [ ] `mods/yr` + `OpenRA.Mods.YR` + NUnit project
- [ ] YR archives in the content definitions; archive access check
- [ ] Rules importer (INI → `values.yaml`, mapping table, unit conversions)
- [ ] CSF → Fluent strings importer
- [ ] `docs/FEATURES.md`, reference study (licenses first)
- [ ] `make import`; report, reviews, PR

## Blockers / waiting on Wenbo

- **Merge the M0 PR, then the M1 PR** (M1 is stacked on M0; it retargets to `main`
  once M0 merges). M2 is stacked on M1.
- While the Mac's screen is locked, the game can't show a window, and with VSync
  on it stops at the first frame: SDL's Cocoa swap waits for a display-link tick
  that never comes, and the main thread waits for the render thread. With
  `Graphics.VSync=False` it runs. Visual checks wait for an unlocked screen; the
  M2b Metal renderer's frame pacing must not block like this.
- `screencapture` has no Screen Recording permission. Screenshots go through the
  dev app (`platform/macos/dev-app.sh`) and computer use instead; nothing needed
  unless you want full-screen captures.

## Toolchain

Checked 2026-12-11 on the MacBook Pro (Apple M5 Max, 64 GB).

| Tool | Version | Notes |
|------|---------|-------|
| macOS | 27.2.1 (26B8132), arm64 | |
| Xcode | 27.2 (27B52) | installed; `xcode-select` points at the CLT. Switching needs sudo, not needed before M12 |
| Xcode CLT | xcode-select 2418, Apple clang 21.0.0 | |
| .NET SDK | 6.0.428 (runtime 6.0.36), osx-arm64, in `~/.dotnet`, on PATH via `~/.zprofile` | matches the pinned engine; no workloads installed (iOS workload comes in M12) |
| OpenRA engine | `release-20250330` since M2 (targets .NET 6, `net6.0`; D-015) | native libs SDL2, FreeType, OpenAL Soft, Lua 5.1 are arm64 |
| Python | 3.12.16 venv for tooling (`.venv`); Homebrew default 3.15.3; system 3.9.6 | D-008 |
| Python tooling | ruff 0.17.7, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, mcp 2.3.0 | |
| Homebrew | 7.0.21 | |
| git / gh | 2.50.1 (Apple) / 2.107.0 | `gh` signed in |
| ShellCheck / Luacheck / Lua | 0.12.0 / 1.2.0 / 5.5.1 (`luac -p` for `make check-scripts`) | |
| LM Studio / `lms` | 0.4.30+2, server on `localhost:1234` | |
| Model | `qwen4-35b-a3b-uncensored`, loaded with 128k context, 1 slot (D-010) | reasoning model; ~37 GiB resident |
