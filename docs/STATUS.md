# Status

_Claude Code updates this file at the end of every session and every milestone._

## Current

- **Milestone:** M4 (the Yuri faction) is under way. M4a, mind control, is merged into
  `main` (#25, #26), and so are M4b, the economy (the grinder, and the slave miner with its
  slaves and its deployed form), as four PRs (#33 to #36, [report](reports/M4b.md)), and
  M4c, the Yuri side itself, as two (#37, #38, [report](reports/M4c.md)). M4d, the side's
  infantry and its power, is finished and up for merge ([report](reports/M4d.md)). M0 to M3
  are merged into `main` (PRs #3 to #24).
- **Branch:** `m4d-yuri-infantry`, on `main`.
- **In parallel (D-087):** M4e, M4f, M4g, M5 and M6 are under way, each on a branch of its
  own from M4d's, in worktrees under the main checkout's git-ignored `build/worktrees/`. They
  merge in the order M4d, M5's first part (#39), M4e, M4f, M4g, then the rest of M5; M6's
  batch waits for Wenbo's pick of upscaler.
- **The pause of 16 to 18 December:** Wenbo paused all work to save the plan's allowance, and
  started it again on the evening of 18 December. In between, the local models worked through
  a queue of their own, on drafts for M4e to M11 and reviews of committed code. None of it
  is in the tree, and none goes in before Claude has reviewed, built and tested it. The
  direction for whoever continues is in the main checkout's git-ignored `build/HANDOFF.md`.
- **The local-model runner** (`tools/llm/continuation.py`) is merged into `main` as six PRs
  (#27 to #32), and runs the delegations.
- **Sizes:** M3 went past double PLAN.md's estimate: M3a came to about 10,400 changed lines,
  M3b to about 5,970 and M3c to about 7,650. M4a came to 5,901 changed lines of code and
  tests, M4b to 8,411 and M4c to 5,107, past the ~3,000 lines at which a PR is split
  (CLAUDE.md §7a), so M4a went up as two PRs, M4b as four and M4c as two. M4d came to
  2,950 changed lines of code and tests, one PR.

## Milestones

| # | Milestone | Status | Report |
|---|-----------|--------|--------|
| M0 | Bootstrap | ✅ merged (#3) | [M0](reports/M0.md) |
| M1 | Stock RA2 on Mac | ✅ merged (#4) | [M1](reports/M1.md) |
| M2 | Engine, yr skeleton, importers | ✅ merged (#5) | [M2](reports/M2.md) |
| M2b | Metal renderer in Swift (D-013, D-014) | ✅ merged (#6–#14) | [M2b](reports/M2b.md) |
| M3 | YR Allied + Soviet | ✅ merged: M3a (#15–#18), M3b (#20, #21), M3c (#22–#24) | [M3a](reports/M3a.md), [M3b](reports/M3b.md), [M3c](reports/M3c.md) |
| M4 | Yuri faction | 🟡 M4a (#25, #26), M4b (#33–#36) and M4c (#37, #38) merged; M4d up for merge; M4e to M4g in progress, in parallel (D-087) | [M4a](reports/M4a.md), [M4b](reports/M4b.md), [M4c](reports/M4c.md), [M4d](reports/M4d.md) |
| M5 | Skirmish complete + fidelity | 🟡 in progress, beside M4 (D-087) | |
| M6 | HD art | 🟡 in progress, beside M4 (D-087); waits for your pick of upscaler | |
| M7 | Campaign framework + YR Allied | ⬜ | |
| M8 | YR Soviet campaign | ⬜ | |
| M9 | RA2 Allied campaign | ⬜ | |
| M10 | RA2 Soviet campaign | ⬜ | |
| M11 | macOS .app — Mac version complete | ⬜ | |
| M12 | iOS feasibility spike | ⬜ | |
| M13 | iOS full port | ⬜ | |
| M14 | Cutscenes (stretch) | ⬜ | |

## Current milestone tasks (M4d)

- [x] Design note `design/yuri-infantry.md`, each edge case with its test-map case;
      D-084 to D-086, and D-088 after the review; D-087 builds M4e to M6 beside it
- [x] Importer: the bio reactor's power for each occupant, and a building drawn from its
      art sized from the same foundation (D-088)
- [x] The bio reactor, the cloning vats on the Yuri side, the initiate and the two dogs;
      the crews and the dominator's survivors
- [x] Test maps for the reactor, the vats and the infantry, 28 cases, each but the three
      that only the engine's code decides shown to fail when what it checks is broken
- [x] Every commit built and tested on its own, `pytest` in a clean tree as CI runs it;
      every test map on the last commit
- [x] Screenshots; the independent reviews and their fixes; report; PR

M3c's report outlines M4e to M4g, which D-087 builds beside M5 and M6.

## M5 tasks

M5, skirmish complete and the faithfulness harness, runs beside M4e to M4g (D-087) on
`m5-skirmish-fidelity` in `build/worktrees/m5`, in six parts
([plan](design/m5-skirmish.md)): M5a the rules diff, M5b the combat checks, M5c the
countries and tech buildings, M5d the superweapons' warnings and sounds, M5e the Allied
and Soviet bots, M5f the Yuri bot, the four-player game and Wenbo's play-test.

- [x] Part plan and design notes `design/m5-skirmish.md`, `design/fidelity-harness.md`;
      D-130 to D-133
- [x] M5a: `--effective-rules-json`, `tools/fidelity/` (normalize, findings,
      explanations, report, effective, rules_diff, the CLI), their tests
- [x] M5a: the first run; fixes and explanations until nothing is unexplained;
      `docs/reports/fidelity.md`. The importer's rows for aircraft turn rate (D-134),
      carriers' aircraft and a disguise's own name; the harness's own fixes; key families
      committed, per-type reasons private (D-130). The four test maps with aircraft pass
      with the new turn rates
- [x] M5a: three review rounds (the last approves), M4d merged in, every commit checked,
      `docs/reports/M5a.md`; PR open against `m4d-yuri-infantry`
- [x] M5a: a fourth and a fifth review asked for changes: the diff accounts for every key of the
      sections it answers for, by the importer's own record, and for the keys they leave out
      (D-135), in the rules as they load; each committed reason says what it doesn't compare.
      The sixth approves the three parts, and its smaller findings are fixed
- [ ] M5a: three stacked PRs, to be merged together and in order once M4d is on `main`: #39, then
      the later reviews' fixes on `m5a-2-every-key` and `m5a-3-fifth-review`
- [ ] M5b, on `m5b-combat-checks` (it stacks on #39): the combat map (`cases.lua`, `combat.lua`),
      `tools/fidelity/combat.py`, the report's renderers and the `combat` subcommand. All 54 duels
      pass; its second review's fixes to commit, then part 3 of M5a to merge in, its report, its PR
- [ ] M5c to M5f

## M4e tasks

M4e, mutation, brute and reveal, runs beside M4d on `m4e-mutation-reveal` (D-087).

 - [x] Design notes: `docs/design/genetic-mutation.md`, `brute.md`, `psychic-reveal.md`;
       D-090 to D-097
 - [x] Interfaces as compiling stubs, then core tests: `DetonateWeaponPower`,
       `MutatesOnDeath` and its effect, `RevealsAttackOrders`, the dashed line, the
       scripting properties
 - [x] Implementations delegated to the local models and reviewed
 - [x] Importer rows (NotHuman, Crushable, the mutator's weapon, the sensor's two
       ranges, the reveal's radius, the powers) with their tests; art rows
 - [x] Rules: `brute`, `yagntc`, `napsis` on the Yuri side, `camera.psychicreveal`,
       weapons, sequences; the AI's lists
 - [x] Test maps `genetic-mutation` (15 cases), `brute` (6) and `psychic-reveal` (8),
       each case shown to fail under a break, or named in the report where only the
       engine's code decides it
 - [ ] Every commit checked; every test map on the last commit
 - [ ] Screenshots; the independent reviews and their fixes; report; PR

## M4f tasks

M4f, the Yuri side's vehicles and ships, runs beside M4d on `m4f-vehicles-ships` (D-087):
the gattlings, the tractor beam, the tank bunker, the submarine and its missile, and ships'
repair at a naval yard. It goes up as parts if it passes ~3,000 changed lines.

- [x] Gattlings (`YTNK`, `YAGGUN`): design note `design/gattling.md`, D-100 and D-101; the
      trait and its rate, their tests; the importer's `[[gattling]]` row; the rules, art and
      the AI's lists; test map `gattling`, each case shown to fail when what it checks is
      broken
- [x] The submarine and its missile (`BSUB`, `CMISL`), test map `boomer`; ships' repair beside
      a naval yard (D-102), test map `ship-repair`
- [ ] The tank bunker (`NATBNK`): design note `design/tank-bunker.md`, D-104 and D-105; the
      bunker's and the vehicle's traits, the move wrapper and the click properties for test
      maps; the importer's bonus and removal rows; test map `tank-bunker` and its breaks
- [ ] The tractor beam (`TELE`): design note `design/tractor-beam.md`, D-106 to D-109; the
      lift's trait and motion, the beam's warhead, the lint and their tests; the importer's
      `[[unit_weapon]]` rows, the jumpjet rows and their three conversions; test map
      `tractor-beam` and its breaks
- [ ] Every commit built and tested on its own, `pytest` in a clean tree as CI runs it;
      every test map on the last commit
- [ ] Screenshots; the independent reviews and their fixes; report; PRs, as four stacked
      parts of under 3,000 lines each: the gattling's code and ships' repair, the gattlings'
      and the Boomer's rules and maps, the bunker, the tractor beam

**Paused on 16 December** with the other tracks, to save the plan's allowance:
`build/HANDOFF.md` in the main checkout gives the order of work, and
`build/handoff/m4f/HANDOFF.md` this track's state. All of M4f's code, rules and test maps are
committed, through `38e619b`. The bunker's and the beam's maps passed every case in their last
full runs, and every break run so far was caught; the rest of the breaks, the per-commit
checks after part 1's, the screenshots, the third review, the report (a draft in the worktree)
and the four PRs are left.

## M4g tasks

Branch `m4g-effects`, built in parallel with M4d's last steps (D-087).

- [x] Design notes `design/berserk-gas.md`, `design/virus-cloud.md` and
      `design/disc-drain.md`, each edge case with its test-map case; D-120 to D-127
- [ ] Interfaces as compiling stubs; the core tests
- [ ] The berserk gas: its warhead, the berserk unit, the area fire, the lint; the
      chaos drone
- [ ] The poison cloud: the gas, its warheads; the virus
- [ ] The drain: its warhead, the drainable buildings; the floating disc
- [ ] Importer rows: the gas's time, the poison cloud, the drainable buildings, the
      effect images
- [ ] Test maps `berserk-gas`, `virus-cloud` and `disc-drain`, each case shown to fail
      when what it checks is broken
- [ ] Every commit built and tested on its own; every test map on the last commit
- [ ] Screenshots; the independent reviews and their fixes; report; PR

## Left for later

- **The dominator and a submarine under water** (open question 8 of the design note): no map
  that carries the power has water yet; M5's skirmish maps will.
- **Voxels whose normals mix both kinds** (D-061): one palette lights all of an actor's
  voxels, so part of such an image is lit wrong until the voxels' normals are converted to
  one kind as they load.
- **Mind control's sounds**, the dominator's warnings and EVA notifications: M5, with the
  faithfulness pass.
- **Units that upstream leaves without `MindControllable`**: M5's faithfulness pass compares
  every unit's immunity with the original's rules for it.
- **The design note's open questions**, eight on how the original game behaves at mind
  control's edges: M5's faithfulness pass checks each against the game.
- **The AI's count of slave miners**, the sound of a slave freed and a slave's voice: M5
  (D-072); the dominator, which the bot neither builds nor fires yet, and the Yuri side's
  stolen technology, which no type asks for yet: M5, which tunes the bot and compares every
  side's prerequisites.
- **What a Yuri type takes from its counterpart** (D-083): a key its section leaves out
  keeps the counterpart's imported value, and a removal row's removal reaches it whatever
  its section says: M5's rules diff, which compares every type's effective values with the
  original's.
- **Which transports take the slave miner** (D-077), whether the AI grinds, and M4b's
  choices that ModEnc doesn't settle: M5's faithfulness pass.
- **Ships' repair at a naval yard:** no ship reaches a naval yard's dock, of any side,
  upstream's included, so none is repaired there; the Yuri yard takes the orders. M4f, with
  the ships, weighing the engine's `RepairableNear`, which repairs a ship within reach of
  the yard as the RA mod's ships are.
- **The M4d note's open questions** (the reactor's occupants on its death and under damage,
  who may board it, whether the vats copy every soldier), the vats' cash for a soldier who
  walks in, an initiate aboard an IFV, every side's crews (D-085, D-086), and the initiate's
  voice and its blast's sound and the dogs' own voices: M5's faithfulness pass.
- **Test maps play on the OpenGL fallback**, whose Apple layer sometimes kills a game
  before its script starts (exit 139: 18 of the 2,120 runs whose logs remain, from 12 to
  16 December, ten of them on the 16th, when six sessions and the local models shared the
  Mac's memory); the parallel tracks play such a game again (`build/parallel/README.md`).
- **`yuri-base` waits a fixed three seconds** before it packs the Yuri yard up, for the
  yard's build-up, whose length the import gives; offering the pack-up until it takes, as
  `sale-ejects-alive` now offers its sale, would end that dependence.
- **CI's Python tools aren't pinned** (M4c's report): `requirements-dev.txt` gives only the
  lowest versions, so a new release of `ruff` or `mypy` can fail a PR on code it didn't
  change; pinning them, and raising them on purpose, is a change of its own.

## Blockers / waiting on Wenbo

- **M6's upscaler and style:** its batch waits for your pick, as PLAN.md asks. The comparison
  sheet of 16 December placed some images wrongly, so pick from the new one that M6 sends.
- **`make import` after pulling `main`:** since M4c, `make` requires the lobby's flags
  image, which the import writes from your files.
- **The Yuri flag's layout (D-082),** a visual choice: the original's icon keeps its emblem
  on the left, so in the lobby's list it reads the other way round from upstream's nine
  flags; taking every country's flag from your files instead would make them agree.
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
| Python tooling | ruff 0.17.7, mypy 2.4.1, pytest 9.2.0, pytest-cov 7.1.0, mcp 2.3.0 | CI installs the newest that `requirements-dev.txt` allows: mypy 2.5.0 on 16 December |
| Homebrew | 7.0.21 | |
| git / gh | 2.50.1 (Apple) / 2.107.0 | `gh` signed in |
| ShellCheck / Luacheck / Lua | 0.12.0 / 1.2.0 / 5.5.1 (`luac -p` for `make check-scripts`) | |
| LM Studio / `lms` | 0.4.30+2, server on `localhost:1234` | |
| Model | `qwen4-35b-a3b-uncensored`, loaded with 128k context, 1 slot (D-010) | reasoning model; ~37 GiB resident |
| Other delegation machines | MacBook Pro (2) at `MacBook-Pro-2.local:12345` (Qwen 35B, 8K, 4 slots); Mac mini at `wenbo-mac-mini-2024.local:1234` (Gemma 26B, 8K, 4 slots) | all three LM Studios are linked, so any server reaches any loaded model; see `docs/LOCAL_LLM.md`; checked 2026-12-12 with `lms ps` |
