# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M0 — Bootstrap: done, PR open for review
- **Branch:** `m0-bootstrap`
- **Next action:** after Wenbo merges M0, start **M1 — Stock RA2 mod on the Mac**
  (Opus 5.5, `/effort high`). The plan is in `docs/reports/M0.md`.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ PR open | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ⬜ next | |
| M2 | Engine, yr skeleton, importers | ⬜ | |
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

## Current milestone tasks (M0)

- [x] Merge `kit.gitignore` into `.gitignore`; data paths and extensions ignored
- [x] Pre-commit hook `tools/git/pre-commit` + `make hooks` + exact-path allowlist
- [x] Toolchain checked and recorded (below)
- [x] Build dependencies: .NET 6 SDK per user (D-009); engine and mod build, arm64
- [x] Delegation round trip (CLI and MCP server) and one full review loop (task 0001)
- [x] `docs/CREDITS.md`
- [x] Dev tooling installed; ruff, mypy, pytest, shellcheck clean locally
- [x] Independent review pass
- [x] M0 report and PR

## Blockers / waiting on Wenbo

- **Merge the M0 PR** (after CI is green).
- **Optional:** add `~/.dotnet` to your shell PATH (snippet in
  `docs/GETTING_STARTED.md` §2) to run `make` in your own terminal.
- **Heads-up for M1:** screenshots use `screencapture`, which needs Screen Recording
  permission for the app running Claude Code. macOS will ask you once.

## Toolchain

Checked 2026-12-11 on the MacBook Pro (Apple M5 Max, 64 GB).

| Tool | Version | Notes |
|------|---------|-------|
| macOS | 27.2.1 (26B8132), arm64 | |
| Xcode | 27.2 (27B52) | installed; `xcode-select` points at the CLT. Switching needs sudo, not needed before M12 |
| Xcode CLT | xcode-select 2418, Apple clang 21.0.0 | |
| .NET SDK | 6.0.428 (runtime 6.0.36), osx-arm64, in `~/.dotnet` | matches the pinned engine; no workloads installed (iOS workload comes in M12) |
| OpenRA engine | `release-20231010` (targets .NET 6) | native libs SDL2, FreeType, OpenAL Soft, Lua 5.1 are arm64 |
| Python | 3.12.16 venv for tooling (`.venv`); Homebrew default 3.15.3; system 3.9.6 | D-008 |
| Python tooling | ruff 0.17.7, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, mcp 2.3.0 | |
| Homebrew | 7.0.21 | |
| git / gh | 2.50.1 (Apple) / 2.107.0 | `gh` signed in |
| ShellCheck / Luacheck / Lua | 0.12.0 / 1.2.0 / 5.5.1 (`luac -p` for `make check-scripts`) | |
| LM Studio / `lms` | 0.4.30+2, server on `localhost:1234` | |
| Model | `qwen4-35b-a3b-uncensored`, loaded with 128k context, 1 slot (D-010) | reasoning model; ~37 GiB resident |
