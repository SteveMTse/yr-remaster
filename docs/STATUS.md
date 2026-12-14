# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M2b done; nine stacked PRs open, the first with base `m2-yr-skeleton`
  ([report](reports/M2b.md)). Waiting for Wenbo to merge M0, M1, M2 and the nine M2b parts
  in order. Per his standing instruction, M3 starts stacked on M2b's last part.
- **Branch:** `m2b-metal-renderer` (part 9), stacked on parts 1 to 8, on `m2-yr-skeleton`
  (PR #5), on `m1-stock-ra2` (PR #4), on M0 (PR #3)
- **Next action:** M3 (YR Allied and Soviet additions), branch `m3-yr-allied-soviet`,
  stacked on `m2b-metal-renderer`, in three parts, M3a to M3c (see the M2b report's M3
  plan).

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ PR open | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ PR #4 open | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ PR open | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ nine PRs open | [M2b](reports/M2b.md) |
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

## Current milestone tasks (M2b)

- [x] Design note `docs/design/metal-renderer.md` (D-019 to D-021, D-028, D-029)
- [x] Engine patch 0001: the SDL2 window shared with other graphics APIs (D-019)
- [x] Swift package `libyrmetal`: upload ring, piece map, renaming textures, vertex and
      index buffers, the context, the C API (`@c @implementation`, D-028)
- [x] The engine's shaders in MSL, compiled when the game starts (D-020)
- [x] `OpenRA.Platforms.Metal`: P/Invoke held to the header, uniform packing, the platform
- [x] Pixel parity: reproducible replays (patch 0002, D-022, D-023), `CaptureFrames`, the
      parity map (D-024), `render_parity.py` for replays and the editor (patch 0003, D-026)
- [x] Metal by default in the dev app, OpenGL as the fallback (D-025)
- [x] `render_gpu` and the frame waits; `renderer_bench.py`, `bench_summary --ticks`, the
      perf-skirmish map (D-027); `metal_validation.py`
- [x] Review pass 1's findings fixed; an autorelease pool in every C API call (D-030)
- [x] Review pass 2's findings fixed; the C API's behavioural tests
- [x] Each pass binds its state once, and the tests run under Metal's validation (D-031)
- [x] Review pass 3's findings fixed: frames shown in the window counted and required by
      the validation tool, window-pass tests, thread and disposed-context checks
- [x] Benchmarks and parity on a build of `9a8fb22` with uncommitted work in it; M1's
      unplayable replay replaced by the four-AI replay's first three minutes (D-032)
- [x] Review pass 4's findings fixed: a vertex buffer of no vertices, tests of the paths no
      test reached, nine in ten frames shown for a validation run, the benchmark's renderer
      names and memory slopes; the validation replay of the final code with its window
      showing; M1's screenshots out of the trees (`57fc309` on `m1-stock-ra2`)
- [x] Review pass 5's findings fixed: M1's screenshots out of M2's tree (`54a8bf0`) and,
      by a rebase onto it, out of every M2b commit; the delegation table's missing rows; a
      test of the clear quad's refusal; every part's checks and the final logs rerun
- [x] Report, final review, nine stacked PRs

## Blockers / waiting on Wenbo

- **Merge the M0 PR, then M1 (PR #4), M2 (PR #5) and M2b's nine parts**, in that order.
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
