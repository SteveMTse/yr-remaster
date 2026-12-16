# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M4 (the Yuri faction) is under way. M4a, mind control, is merged into `main`
  (#25, #26). Its second part, M4b, the economy (the grinder, and the slave miner with its
  slaves and its deployed form), is done and up as four stacked PRs on `main`, #33 to #36
  ([report](reports/M4b.md)). M0 to M3 are merged into `main` (PRs #3 to #24).
- **Branch:** `m4b-economy` (M4b's part 4), on `m4b-3-slave-miner-maps` (part 3), on
  `m4b-2-slave-miner` (part 2), on `m4b-1-grinder` (part 1), on `main`.
- **Next action:** M4c, the Yuri side itself (its country, buildings, infantry and vehicles,
  and the sidebar), once M4b is merged ([plan](reports/M4b.md#next-m4c-plan)).
- **The local-model runner** (`tools/llm/continuation.py`) is merged into `main` as six PRs
  (#27 to #32), and ran M4b's delegations.
- **Sizes:** M3 went past double PLAN.md's estimate: M3a came to about 10,400 changed lines,
  M3b to about 5,970 and M3c to about 7,650. M4a came to 5,901 changed lines of code and
  tests, and M4b to 8,411, past the ~3,000 lines at which a PR is split (CLAUDE.md §7a), so
  M4a went up as two PRs and M4b as four, the largest of them 2,757.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ merged (#3) | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ merged (#4) | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ merged (#5) | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ merged (#6–#14) | [M2b](reports/M2b.md) |
| M3 | YR Allied + Soviet | ✅ merged: M3a (#15–#18), M3b (#20, #21), M3c (#22–#24) | [M3a](reports/M3a.md), [M3b](reports/M3b.md), [M3c](reports/M3c.md) |
| M4 | Yuri faction | 🟡 M4a merged (#25, #26); M4b PRs open (#33–#36) | [M4a](reports/M4a.md), [M4b](reports/M4b.md) |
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

## Current milestone tasks (M4b)

- [x] Design notes `design/grinder.md` and `design/slave-miner.md`, each edge case with its
      test-map case or the reason it has none
- [x] Importer: the grinder's share and each unit's value; the slave miner's slaves, delays
      and seeking keys; a harvester's load; the slave's animations
- [x] The grinder: `Grindable`, `Grinder`, the `Grind` activity, `GrinderPayment` and the
      overlay (D-065 to D-069)
- [x] The slave miner: its slaves, dock, let-out, hand-over, seeking and deploy site, the
      riding miner's claim, and engine patches 0014 to 0016 (D-070 to D-079)
- [x] Test maps `grinder`, `grinder-orders`, `slave-miner`, `slave-miner-hands` and
      `slave-miner-seek`, 63 cases, each but one checked against a break
- [x] Screenshots; the independent reviews and their fixes; report; PRs

What M4b built is in its report, which also plans M4c.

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
- **Building the grinder, the slave miner and its deployed form**: M4c, with the Yuri side's
  buildings and the sidebar; the AI's count of slave miners, freeing's sound and a slave's
  voice: M5 (D-072).
- **Which transports take the slave miner** (D-077), whether the AI grinds, and M4b's
  choices that ModEnc doesn't settle: M5's faithfulness pass.

## Blockers / waiting on Wenbo

- **M4b's four PRs** (#33 to #36) merge in order, part 1 first, each once its CI is green and
  retargeted to `main`.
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
