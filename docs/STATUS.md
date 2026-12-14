# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M3 (YR Allied and Soviet additions). M3a (rules) is done: four stacked
  PRs, #15 to #18 ([report](reports/M3a.md)). M3b (the V3, the dreadnought and Boris, with
  their missiles and planes) is done: two stacked PRs on M3a's last part
  ([report](reports/M3b.md)). M3c (the terror drone and the chrono legionnaire) is next,
  stacked on M3b's last part, per Wenbo's standing instruction. M2b's nine PRs (#6 to #14)
  wait for him too.
- **Branch:** `m3b-spawned-actors` (M3b's part 2), on `m3b-1-missiles` (part 1), on
  `m3-yr-allied-soviet` (PR #18), on `m3a-3-fortress-chopper` (#17), `m3a-2-first-types`
  (#16) and `m3a-1-importers` (#15), on `m2b-metal-renderer` (PR #14), on M2b's parts 1 to 8
  (#6 to #13), on `m2-yr-skeleton` (PR #5), on `m1-stock-ra2` (PR #4), on M0 (PR #3).
- **Next action:** M3c, on `m3c-units-on-units`: its design note, drafted and critiqued,
  goes on the branch first; then the interfaces as compiling stubs, the core tests and the
  delegated implementation ([plan](reports/M3b.md#next-m3c-plan)).
- **M3's size:** past double PLAN.md's estimate: M3a came to about 10,400 changed lines and
  M3b to about 5,650, with M3c still to come.
- **CI:** from M2b's part 6 (PR #11) on, every PR failed CI's shellcheck on one line of
  `fetch-engine.sh` (SC2236, which the local shellcheck doesn't report). The fix is on
  part 6's branch, merged into each branch above it.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ PR open | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ PR #4 open | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ PR open | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ PRs #6–#14 open | [M2b](reports/M2b.md) |
| M3 | YR Allied + Soviet | 🔄 M3a ✅ PRs #15–#18 open; M3b ✅ PRs open; M3c next | [M3a](reports/M3a.md), [M3b](reports/M3b.md) |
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

## Current milestone tasks (M3c)

- [ ] Design note `design/m3c-units-on-units.md`: the drone's infestation and the
      legionnaire's erasure, each edge case with its test-map case; port Romanov's
      Vengeance's temporal traits or write the draft's
- [ ] Interfaces as compiling stubs; core tests
- [ ] Importer: the drone's and the legionnaire's weapons and the rules' flags
- [ ] DRON: `InfestOnAttack`, `Infestable`, rules and AI lists; test map `drone`
- [ ] CLEG: the erasure traits, the frozen condition, rules and AI lists; test map `chrono`
- [ ] Breaks of every case; the 20-minute AI skirmish; M3's acceptance; review; report; PRs

What M3a and M3b built is in their reports.

## Blockers / waiting on Wenbo

- **Merge the M0 PR, then M1 (PR #4), M2 (PR #5), M2b's nine parts (#6 to #14), M3a's four
  (#15 to #18) and M3b's two**, in that order.
  Each is stacked on the one before. The repository doesn't delete a merged PR's branch,
  and GitHub retargets the next PR only when that branch is deleted, so delete each one
  once it has merged.
- **M1's screenshots in the history:** `57fc309` took the three game screenshots out of
  `m1-stock-ra2`, and merging that into `m2-yr-skeleton` (`54a8bf0`) took them out of M2's
  tree; M2b was rebased onto it before it was pushed, so no M2b commit has them. They stay
  in the published history of `m1-stock-ra2` and `m2-yr-skeleton` (`5ec32e4`). Keeping
  them out of `main`'s history needs squash merges of M1, M2 and M2b's parts, or a rewrite
  of published branches, which only you can decide on.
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
