# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M4 (the Yuri faction) is under way. Its first part, M4a, mind control (the
  Mastermind, the psychic tower, Yuri's and Yuri Prime's control, and the psychic dominator),
  is done and up as two stacked PRs on `main`, #25 and #26 ([report](reports/M4a.md)).
  M0 to M3 are merged into `main` (PRs #3 to #24).
- **Branch:** `m4a-mind-control` (M4a's part 2), on `m4a-1-importer-and-traits` (part 1), on
  `main`.
- **Next action:** M4b, the economy (the slave miner, its slaves and the grinder), on a branch
  stacked on M4a's until M4a is merged ([plan](reports/M4a.md#next-m4b-plan)).
- **The local-model runner** (`tools/llm/continuation.py`), which ran M3c's and M4a's
  delegations, is over 10,000 changed lines on `llm-continuation-2`, so it goes up after M4a as
  several PRs of its own.
- **Sizes:** M3 went past double PLAN.md's estimate: M3a came to about 10,400 changed lines,
  M3b to about 5,970 and M3c to about 7,650. M4a came to 5,901 changed lines of code and
  tests, besides 755 of docs and its report, past the ~3,000 lines at which a PR is split
  (CLAUDE.md §7a), so it goes up as two PRs of under 3,000 each.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ merged (#3) | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ merged (#4) | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ merged (#5) | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ merged (#6–#14) | [M2b](reports/M2b.md) |
| M3 | YR Allied + Soviet | ✅ merged: M3a (#15–#18), M3b (#20, #21), M3c (#22–#24) | [M3a](reports/M3a.md), [M3b](reports/M3b.md), [M3c](reports/M3c.md) |
| M4 | Yuri faction | 🟡 M4a PRs open (#25, #26) | [M4a](reports/M4a.md) |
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

## Current milestone tasks (M4a)

- [x] Design note `design/mind-control.md`: capacity, the overload, the tower, buildings,
      immunity, the dominator, each edge case with its test-map case but the submarine's,
      which waits for water (below)
- [x] Importer: the controllers, the overload, immunity, buildings open to control, and the
      dominator's power
- [x] Upstream's mind control: a controller that changes hands frees its units (D-058), a
      controller needn't count by a condition (D-060), pips for a limitless controller (D-062),
      a unit's coming owner (D-063)
- [x] The dominator's power and effect; the lints `CheckMindControl`, `CheckFallbackOwners` and
      `CheckVoxelNormals`
- [x] Rules: the Mastermind, the tower, Yuri, Yuri Prime and the dominator
- [x] Test maps `mind-control` and `psychic-dominator`, and a break of every check but two,
      which the design note names
- [x] Screenshots; five reviews and their fixes; report; PRs

What M4a built is in its report. M3c's report outlines M4b to M4g, and M4a's report plans M4b
in detail.

## Left for later

- **The dominator and a submarine under water** (open question 8 of the design note): no map
  that carries the power has water yet; M5's skirmish maps will.
- **Voxels whose normals mix both kinds** (D-061): one palette lights all of an actor's voxels,
  so part of such an image is lit wrong until the voxels' normals are converted to one kind as
  they load.
- **Mind control's sounds**, the dominator's warnings and EVA notifications: M5, with the
  faithfulness pass.
- **Building the Mastermind, the tower and the dominator**, and the survivors of a destroyed
  dominator: M4c, with the Yuri side's buildings and infantry.
- **Units that upstream leaves without `MindControllable`**: M5's faithfulness pass compares
  every unit's immunity with the original's rules for it.
- **The design note's open questions**, eight on how the original game behaves at mind
  control's edges: M5's faithfulness pass checks each against the game.

## Blockers / waiting on Wenbo

- **M4a's two PRs** (#25, #26) merge in order, part 1 first. GitHub retargets part 2 to
  `main` only once part 1's branch is deleted, so that branch goes once part 1 has merged.
- **M1's screenshots in the history:** `57fc309` took the three game screenshots out of
  `m1-stock-ra2`, but the merges of #4 and #5 brought that branch's earlier commits, and the
  screenshots with them, into `main`'s history. Taking them out of it needs a rewrite of
  `main`, which only you can decide on.
- While the Mac's screen is locked, the game can't show a window, and with VSync on OpenGL
  stops at the first frame: SDL's Cocoa swap waits for a display-link tick that never
  comes. With `Graphics.VSync=False` it runs. Metal's pacing doesn't block there, as the
  hidden-window pacing tests show (`5f37791`).
- `screencapture` has no Screen Recording permission. Screenshots go through the dev app
  (`platform/macos/dev-app.sh`) and computer use instead; nothing needed unless you want
  full-screen captures.
- **Power cuts:** the Mac mini and LM Studio come back without their models, and Wenbo
  reloads them. Suggested, not done: the Mac mini's "Start up automatically after a power
  failure", LM Studio's server auto-start, and a UPS.

## Toolchain

Checked 2026-12-11 on the MacBook Pro (Apple M5 Max, 64 GB).

| Tool | Version | Notes |
|------|---------|-------|
| macOS | 27.2.1 (26B8132), arm64 | |
| Xcode | 27.2 (27B52) | installed; `xcode-select` points at the CLT. Switching needs sudo, not needed before M12 |
| Swift | 6.4.2 (Xcode 27.2's toolchain, through `DEVELOPER_DIR`; the CLT's is 6.3.1) | `platform/apple/metal` needs Swift 6.4 for `@c @implementation` (D-028); checked 2026-12-12 |
| Metal Shading Language | 3.2, compiled at run time (D-020) | the offline Metal Toolchain isn't installed |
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
| Other delegation machines | MacBook Pro (2) at `MacBook-Pro-2.local:12345` (Qwen 35B, 8K, 4 slots); Mac mini at `wenbo-mac-mini-2024.local:1234` (Gemma 26B, 8K, 4 slots) | all three LM Studios are linked, so any server reaches any loaded model; see `docs/LOCAL_LLM.md`; checked 2026-12-12 with `lms ps` |
