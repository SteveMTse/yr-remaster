# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M2 done; PR open with base `m1-stock-ra2` ([report](reports/M2.md)).
  Waiting for Wenbo to merge M0, M1 and M2 in order. Per his standing instruction,
  M2b starts stacked on this branch.
- **Branch:** `m2-yr-skeleton`, stacked on `m1-stock-ra2` (PR #4), which is stacked
  on M0 (PR #3)
- **Next action:** M2's visual play-test (Chrono Miner, survivors) and the
  survivors' test map once the screen is unlocked; then M2b (Metal renderer), branch
  `m2b-metal-renderer`.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ PR open | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ PR #4 open | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ PR open | [M2](reports/M2.md) |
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
- [x] Installer follows the new content-installer mod (`ra2-content`)
- [x] `mods/yr` layered on `ra2` (D-016) + `OpenRA.Mods.YR` + NUnit project
- [x] YR archives in the content definitions; `--list-package` access check
- [x] CSF → Fluent strings importer; extraction through the engine
- [x] INI reader, conversions, mapping table, rules importer (D-017, D-018)
- [x] `make import` (0.8 s) and the `make` gate; CI placeholders
- [x] `docs/FEATURES.md` (585 rows, all with notes) and the reference study
- [x] Clean-clone `make`/`make check`/`make test`; game launches as `yr`
- [x] Review pass 1 fixed; Chrono Miner guard and its self-checking test map
- [ ] Visual play-test of the Chrono Miner and survivors, plus the survivors' test
      map (needs the screen unlocked; carried into M2b's start)

## Blockers / waiting on Wenbo

- **Merge the M0 PR, then M1 (PR #4), then M2**, in that order. Each is stacked on
  the one before and retargets to `main` once it merges.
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
