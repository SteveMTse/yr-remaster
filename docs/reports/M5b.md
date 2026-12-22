# M5b — the combat checks: report

**Branch:** `m5b-combat-checks` on `m6a-3-batch-memory` · **Claude Code setting:** Opus 5.5, high; the
reviews' fixes, max · **Date:** 2026-12-16 and 2026-12-19

## Summary

M5b is the second of M5's six parts ([part plan](../design/m5-skirmish.md)): the combat checks of the
faithfulness harness. M5a's rules diff shows that our rules say what the game's say. M5b shows that a
fight then takes as long as the game's own numbers make it.

A test map plays 54 duels, a unit or a defence against a unit or a building, all in one game. The tool
`tools/fidelity/fidelity.py combat` reads the game's log, works out from Wenbo's own files how many shots
each duel takes and how long they last, and judges each duel within 10 %. **All 54 duels pass, and at
least 40 of them take at least one reload**, which is what PLAN.md asks for.

Both the case table and the [report](fidelity-combat.md) are in git, and neither holds a number of the
game's (D-130, D-132): a duel's times, measured and expected, are in a private listing on this Mac.

A check that can't fail is worth nothing, so `combat_breaks.py` breaks one rule at a time, the damage, the
reload or the armour of one type, and plays the map again. Each of the three is caught, by the duels it
touches and by no other.

## Acceptance

PLAN.md's M5 acceptance, as far as M5b reaches:

| Criterion | State |
| --- | --- |
| The rules diff has no unexplained mismatches; explained ones are documented | Met in M5a for what it compares ([report](M5a.md)); M5c widens it |
| At least 40 combat checks pass within ±10 % | Met. 54 of 54 duels pass on the branch's final build, and at least 40 of them time a reload, so they measure more than one burst |
| `docs/reports/fidelity.md` is generated | Met in M5a. The duels have a report of their own beside it, `fidelity-combat.md`, since the two tools run apart |
| A 4-player FFA with mixed sides runs to completion | M5f |
| Wenbo plays two skirmishes | M5f |

## What was built

| Item | What it is | Where |
|------|------------|-------|
| The combat map | 54 arenas out of each other's range. The script takes the pairs from a table, orders each attack, and logs the hits, the first hit and the death. Every unit holds its fire, so nothing but the duel happens | `mods/yr/maps/test/combat/` |
| The expectation | The shots that kill, from the game's strength, armour, damage and versus, and the ticks from the first to the last, with the pauses that the engine makes: the gaps within a burst, the reload after it, and a gap so long that it loads the burst again | `tools/fidelity/combat.py` |
| The judgement | Passes a duel within 10 % of its time, or says what is wrong with it: the number of hits, the time, or no end. Fails if fewer than 40 passing duels take a reload. Refuses another map's log, one that was cut short or was played before one of its files changed, and an attacker that fires another weapon than the game gives it | `tools/fidelity/combat.py`, `fidelity.py` |
| The breaks | Copies the map with one rule broken, plays it, and asks that the duels it touches fail in the way such a fault makes them, and that no other does. It first asks for a game of the map itself in which every duel passed | `tools/fidelity/combat_breaks.py` |
| The reports | A public one with the outcomes over all duels, and a private one with each duel's numbers | `tools/fidelity/report.py` |
| The printed rules | `--effective-rules-json` also says which traits are on when an actor is made, and names the actor or weapon in an error, which M5a's review had asked for. It asks each trait's own condition: the engine's answer stays "off" in a trait that hides the engine's check of the rules, as our grinder did until now | `OpenRA.Mods.YR/UtilityCommands/`, `Grinder.cs` |

When the engine's utility crashes, the tools now show its exception instead of the last line of its stack
trace (`tools/import/extract_game_files.py`). M6a needed the same; the merge keeps one version of it.

## Verification

- **The map on the final build.** The merge with the stack up to M6a was built, the game's values were
  imported anew, the YAML checks ran, the map was played, and its log was judged: 54 of 54 pass.
- **The breaks** were played on that same build. Each is caught, as such a change must be: the damage by
  the number of hits, the armour by that or by a target that outlives its duel, the reload by the time.
  Every duel that a break doesn't touch passed.
- **Python:** 3,828 tests pass, and one is skipped; the ten of the development app's launcher, most of which
  need a built engine, were run by themselves and pass. They cover 99 % of the lines of `tools/`. `ruff check`,
  `ruff format --check` and `mypy --strict` are clean.
- **C#:** 780 tests of the mod and 125 of the renderer pass. The build and `make check` have no
  warnings.
- **CI's own targets** pass at the last commit of code: `make check`, the packaging and script checks, and
  `make test` with its YAML lint and the Swift tests.
- **Deliberate faults:** of the fourth review's 53 the tests now catch 49. The other four can't matter in
  practice, or show when the breaks are played.

## Known gaps

- **A duel is coarse.** It counts whole shots and passes within a tenth, so a small error of damage can
  stay unseen. Exact values are the rules diff's job.
- **The gaps within a burst** aren't in the game's rules. The expectation takes ours, so nothing checks them.
- **Whether the original counts its reload** from a burst's last shot, as the engine does, isn't checked.
- **Both sides share the importer's conversions** of armour, versus and frames. An error in one of those
  would be in the rules and in the expectation, and no duel would show it. The importer's own tests cover
  them.
- **Not in the duels yet:** weapons whose damage spreads, bounces, charges up or depends on the path (the
  prism's chain, the Tesla coil, artillery, missiles with a blast, aircraft), and veterans. The formula
  doesn't model them. Nor does every type whose weapon it does model have a duel; the note says which still
  lack one.
- **The checks need Wenbo's files**, so CI can't play them. It runs their tests.

## Delegation

| Task | What | Model | Rounds | Outcome |
| --- | --- | --- | --- | --- |
| 5013 | the combat map | qwen 35B | 2 | edited: arenas for an isometric grid, prone damage, fire held by a sweep |
| 5014 | `combat.py` | Gemma 4 26B | 1 | edited: burst timing, errors that name section and key, the first weapon only |
| 5015 | its tests | qwen 35B | 2 | edited: made-up names, bursts cut short, bad armour |
| 5016 | the reports | Gemma 4 26B | 1 | edited: the public one cut to tallies |
| 5017 | the subcommand | qwen 35B | 1 | edited: ported onto the current tool, log order |
| s02022 | `combat.py`: the check of the weapon | Qwen3.5 122B on the cluster | 1 | edited: the check written tighter |
| s02023 | the subcommand: logs that are too old | Qwen3.5 122B | 1 | edited: the list of what the game reads completed |
| s02024 | tests of both | Qwen3.5 122B | 1 | edited: repeated set-up folded into a helper |
| s02025 | tests of the subcommand | Qwen3.5 122B | 1 | rewritten: one stand-in came too early to be reached, one test left out its own case |

**Share of lines.** By `tools/llm/delegation_share.py`, 242 of the 838 lines of code that it counts started
as a draft (29 %), and 163 of the 899 lines of tests (18 %), far below the 70 % target. Most of what the
later reviews asked for is mine: the breaks, the checks of the log, and the walk over the shots.

The local models also wrote 24 drafts for M5 on their own during the pause of 16 to 18 December. The second
review read them all and kept none. Three are to be written anew: the bots' rules for M5e, a bot module that
grinds for M5f, and this report. The rest didn't compile, lost or repeated what existed, typed in numbers
from memory, or reported runs that nobody had made.

**What went wrong most often:** burst timing written from the weapon's name rather than the engine's
code; a public report that gave numbers; square grids on an isometric map.

## Independent review

The branch was reviewed four times, each time by a `code-reviewer` agent that read it against the engine's
source, and each time with changes asked for:

1. **On 16 December**, on the first version. Its findings were fixed the same day.
2. **On 18 December**, with the review of the whole milestone. A log from before a change of the rules still
   passed; an attacker that fired another weapon was judged by one it doesn't have; nothing recorded that
   the breaks were caught; and no test noticed a duel that ended far too soon. All fixed, and eight more
   duels came with the fixes.
3. **On 19 December.** A break counted as caught when it did nothing; an elite's weapon stood in for the
   ordinary one; a gap as long as the reload loads the burst again, which the formula didn't know; and the
   public report gave a count that follows from the game's numbers. All fixed, each with a test that fails
   without its fix.
4. **On the merge and those fixes.** The reviewer planted 53 faults, of which the tests caught 48, and
   compared the formula with a simulation of the engine's armament in 28,392 made-up duels: they agree in
   all of them. Nine findings, all fixed: among others, the sample duels got numbers of their own,
   the command fails when too few duels take a reload, and another map's log is refused. With them went the
   last two that earlier rounds had left: the grinder's answer above, and what the extraction's description
   says of its folder.
5. **A last look at the final commits, on 19 December:** approved, with corrections to this report and one to
   the printed rules, whose answer had been put right for the grinder alone. All made. The reviewer judged the
   game and its three breaks again from their logs, with the same result; both were played once more after the
   last correction.
6. **The pull request's own review, on 19 December,** with those of the whole stack, asked for changes. The
   branch was pushed by then, so its answers go up in pull requests on top of the stack:
   - the check expected of a parasite as many bites as its damage takes. ModEnc has every such weapon kill a
     soldier at once, as our terror drone's bite did already: every one of ours does now, and the formula
     expects it;
   - some kinds of weapon had no duel, and the note didn't say so. The initiate, the brute, the tesla trooper,
     the desolator, the virus sniper and the biting animals have one now, in place of as many that tested
     nothing new, and the note names those that are still without;
   - the note promised that a duel could be explained away, which the command has no place for: corrected;
   - this report said how many of the first duels took a reload, which follows from the game's numbers
     (D-130): reworded.

## Pull request

One PR: 2,420 changed lines of code and tests (Python tests 1,150, Python 829, Lua 205, C# tests 124, YAML
64, C# 48) and 132 of documents, with this report and the combat checks' beside them. It stands on M6a's
last part, so it merges after it. It needs no `make import`, and it changes nothing that a player sees.

## What comes next

M5c, in two PRs (`m5c-values`, `m5c-countries-tech`), as the [part plan](../design/m5-skirmish.md) says, and in
this order:

1. civilian garrisons first, because M7's missions need them: no order lets a soldier into a neutral
   building yet;
2. what each type is and can do, and the numbers that no row of the mapping reads yet, compared type by
   type and imported;
3. every country's units and powers, the prerequisites, and the tech buildings.

M7 goes on beside it.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
