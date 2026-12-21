# M4a — the Yuri side, part a (mind control): report

**Branches:** `m4a-1-importer-and-traits` (part 1, on `main`) and `m4a-mind-control` (part 2,
on part 1), two stacked PRs · **Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-14

## Summary

M4a is the first of M4's seven parts, as M3c's report planned them: the mind-control group,
designed in `docs/design/mind-control.md`. It brings in what takes units from their owner:

- **the Mastermind**, a vehicle whose control costs it health, by an amount its rules tie to
  how many units it holds;
- **the psychic tower**, a defence whose control weapon picks its own targets, and which
  fires only while it has power;
- **the psychic dominator** and its power, which blasts a cell and then gives the enemy units
  left around it to the power's owner for good;
- **Yuri Prime's control of buildings**: his weapon takes the buildings that Wenbo's rules
  leave open to control, as well as units. Yuri keeps upstream's control.

The control itself is upstream's (`MindController`, `MindControllable`), and the importer
writes what makes each controller the original's: how many units it holds, whether it lets
one go to take another, the condition its armament waits on while it is full, and the
Mastermind's overload. The C# of ours:

- upstream's controller now frees its units when it changes hands, as one riding a
  transport that another side takes does, and frees only the units whose master it still
  is (D-058); its controlling condition is optional, as its code already allowed (D-060);
- the dominator's power is ours: a support power whose effect plays the original's two
  animations, detonates the blast at the point of the first that the rules give, and takes
  the units on the next tick (D-059);
- a lint, `CheckMindControl`, fails `make test` for rules that would let a control weapon
  aim at a unit that can't be controlled, a controller that names an armament it lacks, or
  a full controller that keeps firing; `CheckFrozenActors` now makes a chrono beam's hold
  pause control too;
- two more lints: `CheckFallbackOwners` fails `make test` for a map without the player that
  its freed units fall back to, which upstream turns into an exception mid-game, and
  `CheckVoxelNormals` for an actor whose voxels are lit with the wrong normals palette. The
  second found six: five of upstream's, which our rules mend, and our Mastermind, which drew
  black in the first screenshots (D-061);
- upstream's pips over a controller now count the units that one without a limit holds,
  where they showed none (D-062);
- upstream's controllable unit now records the player that a change of control under way gives
  it to, which the dominator, a controller's check for allies and the record of a freed unit's
  creator read; and a count of the changes under way replaces upstream's flag, which let the
  second of two changes in a tick end the unit's link (D-063).

The Mastermind's overload needs no trait: the importer writes one of the engine's
`ChangesHealth` per level of the original's overload, each waiting on how many units the
Mastermind holds (D-057).

Two new self-checking maps play 39 cases: `mind-control` the controllers' 30, and
`psychic-dominator` the dominator's 9. Each case was shown to fail when what it checks is
broken: 52 breaks, every one caught ("Verification"). All 27 self-checking test maps pass on
the final code, 221 cases in all, the 20-minute AI skirmish among them.

**Size.** M4a changed 5,901 lines of code and tests against `main`, and 755 of docs besides
this report, where M3c's plan gave each part of M4 about 3,000 lines of code or fewer: nearly
twice that, though not past double. It goes up as two stacked PRs, each under the cap: part 1,
the design, the importer's rows, the C# and the actors' rules, 2,992 lines of code (and 474 of
docs); part 2, the two test maps, two more lints and the fixes of the reviews, 2,997 (and 465
besides this report). The parts add up to more than the whole, since part 2 changes again some
lines that part 1 added. By kind: Lua 1,572, Python 867 and its tests 903, C# 781 and its tests
825, YAML and strings 806, TOML 138, and the luacheck settings 9.

## Acceptance

PLAN.md checks M4's acceptance at the end of M4g, and M3c's report gives each part its rows of
FEATURES.md, six for M4a. Each criterion stands like this:

| Criterion | M4a |
|-----------|-----|
| Every Yuri row of FEATURES.md ✅ with a test map | partial, as planned: `MIND`, `YAPSYT`, `YAPPET`, `PsychicDominatorSpecial`, `YURI` and `YURIPR` work and each names its test map; M4c makes the units and buildings buildable and puts them on the Yuri side, and M5 gives the power its warnings and sounds |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Checks") |
| A skirmish of Yuri against Allied and against Soviet, AIs on all sides, runs thirty minutes without exceptions | at M4g: the Yuri side has no country, buildings or AI until M4c |
| Screenshots of each superweapon and of mind control at work | ✅ for mind control and the psychic dominator ("Screenshots"); the genetic mutator's come with its part |

## What was built

**How many a controller holds (D-056).** A controller holds as many units as its control
weapon's damage, which the importer reads from Wenbo's rules and writes as the controller's
capacity. ModEnc's pages disagree on what a full controller does with a new target, and the mod
follows both, each for one kind of controller: a controller that can hold one unit lets it go
to take another, as upstream's Yuri does, and one that can hold more takes no other until one
of its own is gone. Such a controller stops firing while it is full: its armament waits until
its controlling condition, which counts the units it holds, is below its capacity. The importer
writes the gate and names the condition when a controller's rules don't, since only a condition
it writes is sure to count them (D-060).

**The Mastermind's overload (D-057).** Holding units harms the Mastermind: the original's
overload lists give levels, each with a damage and an interval, and the number of units it
holds picks the level. The importer writes one of the engine's `ChangesHealth` per level that
does harm, each active while the controlling condition counts more units than the level before
it and no more than its own count; the last level has no upper bound, and a Mastermind holding
no unit is in no level. The importer stops with an error for lists that differ in length,
counts that don't rise, or a damage or interval that would heal the Mastermind or hit it every
tick. Its overload can kill it like any other damage, which frees what it held, and a chrono
beam's hold, which leaves a unit unharmed, stops the overload.

**The psychic tower.** The tower is a defence whose control weapon picks its own targets among
the enemies in its range. It fires only while it has power and can take another unit, keeps
what it holds without power, and gives up what it holds when it is killed or sold.

**Yuri Prime and buildings.** The original makes a building immune to control unless its rules
say otherwise. A building the importer finds open inherits our template
`^MindControllableBuilding`: upstream's control, its arc, and a target type of its own that the
building has only while no one holds it. Yuri Prime's weapon targets such buildings as well as
units, and Yuri's targets only units. A taken building changes hands as a captured one does,
with its production and power, and both go back with it when it is freed.

**Immunity.** The importer takes control, its target type and its overlay off every unit the
original marks immune to psionics, so that no controller and no dominator takes it. It leaves
the arc, which a controller draws its own arcs with.

**A held unit.** A unit a controller holds is no controller's target, as upstream has it, so
it goes free only when its controller lets it go: when the controller dies, is sold or erased,
takes another in its place, or changes hands, or when the dominator takes the unit. The
controller's change of hands is new (D-058): upstream's controller
had no handler for its own change of owner, so one aboard a transport that another side took
kept units that belonged to its old side. Its release now also passes over a unit that left
it earlier in the same tick, which it would otherwise have sent from its new owner back to
its creator. Both changes are to upstream's `MindController`, and candidates for upstream.

**The psychic dominator (D-059).** Its power is aimed at a cell. Our `PsychicDominatorPower`
starts an effect there that plays the first of the original's two animations; once the share of
it that the rules give has played, it detonates the blast, and on the next tick, when the units
the blast killed are gone, gives the units left within its reach to the power's owner for good,
and plays the second. It takes no building, no unit in the air, no unit immune to control or
held by a chrono beam, and no ally's. Of its owner's own units it takes only those that its
owner's controllers hold, which would otherwise go back to their creators when those
controllers die. Taking a unit is a plain change of owner, with no master left to send it back;
a controller that takes it later records the owner it has then, so freeing it returns it to the
power's owner. Each unit taken bears a condition for the original's mark over a unit held for
good, once however often it is taken. ModEnc doesn't say whether the blast comes before the
take, or whether allies' units are taken; the design note records both choices as open
questions for M5's faithfulness pass. Both animations are drawn in front of the terrain, which
at first hid their lower halves: the first stands nearer the viewer than its lowest pixel
reaches, and the second lies flat, just above the ground and under the units on it.

**A unit's coming owner (D-063).** A take or a release changes a unit's master at once but its
owner only at the frame's end, as the engine queues every change of owner. Judged by that owner
later in the tick, the dominator took or let go the wrong units, a controller allied with the
side a unit went back to could take it, and a unit freed and taken by another side on one tick
went back, when freed again, to the side that freed it. Upstream's `MindControllable` now
records the player that a change under way gives the unit to, and all three read it. The case
of a unit freed and taken on one tick also found a slip of upstream's: the flag that keeps a
unit's link to its controller through the change of owner that control itself makes was cleared
by the first of two changes in a tick, so the second ended the link. A count of the changes
under way replaces it. Both changes are candidates for upstream.

**Chrono beams and control.** A unit a beam holds can't be taken, and a controller a beam
holds keeps its units and takes none: `CheckFrozenActors`, M3c's lint, now makes a unit's
rules pause control as well as its attack while it is held, and `^MindControllable`'s target
type waits on the hold's condition too.

**The lint.** `CheckMindControl` fails `make test` for three rules mistakes: an actor that a
control weapon could aim at, by any of its `Targetable` traits, without the trait that lets
it be controlled, which upstream turns into an exception mid-game; a controller that names an
armament its actor lacks; and a controller that refuses when full but whose armament doesn't
wait on its controlling condition.

**The importer.** Its new rows write each controller's capacity, whether it lets a unit go to
take another, its armament's gate and, where its rules name none, its controlling condition;
the Mastermind's overload levels; the removals that make a unit immune; the template for each
building left open; and the dominator's blast, reach and firing point. What each row reads
from the rules is a pure function in `tools/import/mind_control.py`. A control weapon's damage
is its capacity, not harm, so the import writes no damage warhead for it, and the dominator's
power takes its name from Wenbo's string table.

**Rules and art.** The Mastermind is a template, `^Mastermind`, and the actor `mind`; the
importer writes its numbers to `mind` alone, so that the test maps build controllers of their
own on the template. The tower and the dominator use the original's art under neutral
sequence names. Their names, costs and health are upstream's placeholders until the importer
replaces them, as for M3's units, and their descriptions are our own words.

## Verification

**Test maps.** Each map plays itself and prints a verdict per case
(`tools/testmaps/run_test_map.py <map>`), one case after another, each in a lane or around a
cell of its own. The last column of the table below lists 52 breaks, each made for one run of
the cases that should catch it and undone afterwards: 36 in C#, whether ours, upstream's or the
engine's, patched into the source and built for its run; 14 in the rules or a map's weapons;
and 2 in a case's own script, each ordering the case's tower five ticks late, to show that the
two cases needing a shot on the tick a unit is freed fail without one. On the final code, every
case failed on every break it was run against.

| Map | Cases | Breaks that fail it |
|-----|-------|---------------------|
| `mind-control` | one-switches, full-holds-fire, full-takes-again, overload-none, overload-damages, overload-stops, overload-dies-frees, overload-held, controller-frozen, controller-killed, controller-erased, tower-sold, tower-unpowered, controller-carried-off, held-erased, held-frozen-freed, held-not-retaken, immune-untouched, prime-takes-building, building-freed, mcv-deploys, transport-passengers, transport-unloaded, freed-aboard, drone-host-taken, drone-host-third-side, held-given-away, freed-retaken, freed-spared-by-ally, creator-lost | a controller of one unit that keeps the first when it takes a second (one-switches); the full controller's gate taken off its armament, and a controlling condition that is never granted (full-holds-fire); a unit that stays its controller's when it dies (full-takes-again, held-erased); an overload level that starts at no units (overload-none); the controlling condition granted once rather than once a unit (overload-damages); a unit that leaves its controller without revoking it (overload-stops); a controller that keeps its units when it dies (overload-dies-frees, controller-killed, controller-erased, building-freed); a held Mastermind without the frozen damage modifier (overload-held); a held controller whose control is disabled rather than paused, so that it lets its units go (overload-held, controller-frozen); a held controller whose attack, control and movement don't pause (controller-frozen); a controller that keeps its units when it leaves the world without dying (tower-sold); a tower whose attack doesn't pause without power, and one whose control is disabled without power, so that it lets its unit go (tower-unpowered); a controller that keeps its units when it changes hands (controller-carried-off); the engine's passengers that don't change hands with their transport (transport-passengers, transport-unloaded, controller-carried-off); a chrono beam's hold that goes on when the unit it holds changes hands (held-frozen-freed); a held unit that controllers may aim at (held-not-retaken); upstream's Tanya made controllable (immune-untouched); Yuri Prime's weapon without buildings, and Yuri's with them (prime-takes-building); an MCV that can't deploy while held (mcv-deploys); a controller's death that passes over its units aboard a transport (freed-aboard); a drone that stays in a vehicle its own side took (drone-host-taken); a drone that leaves any vehicle a controller holds (drone-host-third-side); a change of control that never ends, so that no later change of owner ends the link (held-given-away); a freed unit that keeps no record of the side it goes back to, one taken on the tick it is freed that records its last holder's side as its own, and the end of one change of control ending every other under way, as upstream's flag did (freed-retaken); a controller that judges a unit freed on the tick by its last holder (freed-spared-by-ally); the case's own tower ordered five ticks late (freed-retaken, freed-spared-by-ally); a freed unit that goes back to its side after that side has lost (creator-lost) |
| `psychic-dominator` | dominator-takes, dominator-skips-frozen, dominator-takes-held, dominator-then-freed, dominator-takes-pair, dominator-takes-own-held, dominator-takes-newly-held, dominator-takes-transport, dominator-takes-newly-freed | a take before the blast; a take of buildings, of units in the air, of upstream's Tanya made controllable, of allies' units and of the owner's free units, and at twice the take's reach; and a take that grants no mark (dominator-takes, dominator-takes-transport); a held tank whose control doesn't pause, and a take that passes over paused control (dominator-skips-frozen); a taken unit that stays its controller's (dominator-takes-held, dominator-takes-pair); a freed unit that goes back to the side it first belonged to rather than to the side it had when taken (dominator-then-freed); a controller's release that sends back units already gone from it (dominator-takes-pair); a take that leaves the units its owner's controllers hold (dominator-takes-own-held); a take that judges a unit by its owner, which a controller's take or release changes only at the frame's end, a take that records no coming owner, and one that leaves a unit the owner's though a change of control under way gives it away (dominator-takes-newly-held, dominator-takes-newly-freed); a freed unit that keeps no record of the side it goes back to (dominator-takes-newly-freed); passengers that don't change hands with their transport, the engine's `Cargo` (dominator-takes-transport) |

**Four breaks were caught only at the second try.** For each, either the case or the break was
wrong:

- **full-holds-fire.** The Mastermind's and the tower's weapons carry a one-point warhead of
  the maps' own, so that a case can see a shot. The engine's `TargetDamage` with no spread
  harms only an actor that a shot was aimed at, and the control weapons' projectile hits a
  place, so the nick never landed: the unbroken map failed the case as the break of the full
  controller's gate did, with "the shot that took the first GI left no mark". The nick now
  reaches a quarter of a cell from where it hits, which touches only the target.
- **dominator-takes, the Nighthawk.** The first break made the Nighthawk land on its idle
  behaviour, so that the dominator would take it from the ground, and the break survived: an
  aircraft created in the air with no order never becomes idle, so it never lands, whatever
  its idle behaviour. The break is now in the C#: the dominator's skip of units in the air,
  taken out. The map's own idle behaviour for the Nighthawk, which did nothing, went, and the
  Nighthawk now hovers well inside the take's reach rather than near its edge.
- **immune-untouched.** The first break gave Tanya upstream's whole controllable template,
  whose overlay needs a sequence her image lacks, and the game stopped with an exception
  rather than the case failing. The break now gives her only the control trait and its
  target type.
- **held-frozen-freed.** With the hold's release on a change of hands taken out, the case
  still passed: it noticed the GI's change of hands up to a second late, by which time the
  beam's window of two reloads had often run out anyway. It now watches the GI every tick, so
  that the GI is ordered away as soon as it is Enemy's, and first checks that the beam holds
  it, so that it can't pass if the beam never fired.

**Checks.** At the last commit:

- `make check` (StyleCop and the analyzers, warnings as errors): passes, with no warnings from
  the mod's projects;
- `make test` with the real import, and with the placeholder import that CI uses: passes both
  ways, and the lints report nothing;
- the C# unit tests: the mod's 305 NUnit tests, the Metal renderer's 125 and its 223 Swift
  tests pass;
- `pytest`: 1,535 passed and 1 skipped. Line coverage is 99% on `tools/` (4,524 statements, 18
  missed) and on `tools/import/` (2,960, 7 missed), and 100% on `tools/import/mind_control.py`;
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warnings in 34 files;
- no shell script changed.

**Every map.** All 27 self-checking test maps, every milestone's so far, were played in full
one after another: 221 of 221 cases passed, among them the 20-minute skirmish of AIs, which ran
without an exception. The three commits after that run change only the two maps' scripts, a
comment in a map's rules and the docs. Both maps were played in full again on the last commit,
all 39 cases passing, and the twelve breaks of the cases whose failure texts changed were run
again: each case failed on each of its breaks, in its new words.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/m4a/` and `build/screens/m4a-fixed/` and are never committed:

  - `m4a-fixed/mastermind/tick-100.png`: `mind.overloaded`, a Mastermind of the mind-control
    map's own rules, lit in its own colours, holding nothing and showing no pip, beside the
    three GIs it goes on to take; `tick-250.png`: the same holding the three GIs, with a full
    pip beside it for each (D-062). The first captures drew it black, which led to the normals
    lint (D-061);
  - `m4a/control/tick-1400.png`: the power plant that Yuri Prime took, in Tester's colour,
    beside Yuri, who couldn't take it, and Yuri Prime;
  - `m4a-fixed/dominator/tick-280.png`: the dominator's first effect at its cell, drawn whole
    before the blast, where the first captures had lost its lower half to the terrain;
  - `m4a-fixed/dominator/tick-310.png`: after the take, the tank and the GI left in range in
    Tester's colour, while Tanya, the power plant, the Nighthawk above it and the GI out of
    range keep Enemy's;
  - `m4a-fixed/dominator/tick-340.png`: the GI taken, with the mark at its feet;
  - `m4a-fixed/pair/tick-300.png`: the controller and the GI it held, both in Tester's colour
    just after the take; in `tick-310.png` the case has destroyed the controller, and the GI
    is still Tester's.

## Independent review

The `code-reviewer` subagent read the whole branch with fresh context, built it, ran
`make check`, `make test`, `luacheck` and `pytest`, checked that the import reproduces its
output, and searched the committed text for the game's own. It approved, with eleven findings
that block nothing. Each was fixed in part 2 or answered:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Two test maps where a side can lose had no `Creeps` player, so freeing a held unit whose creator had lost would throw; the design note said they had one | A map lint, `CheckFallbackOwners`, fails `make test` for a map without the player a unit falls back to; the 27 test maps that lacked `Creeps` have it, and the note is corrected (`e7addfe`) |
| 2 | A controller without a limit drew no pips, whatever it held | Upstream's decoration draws a pip for each unit such a controller holds (D-062, `bd39a39`) |
| 3 | The dominator passed over units that its owner's own controllers held, which went back to their creators when those controllers died | It takes them for good (D-059, `00b0e89`); a new case, `dominator-takes-own-held`, checks it |
| 4 | The rules repeated upstream's choice of Yuri Prime's weapon | The override is gone (`286d6b2`); the message of part 1's `cf49854`, which says he fired Yuri's weapon before, is wrong |
| 5 | `dominator-takes-pair` checks D-058's guard only because of where its units stand | The case's comment says why it does (`02f3d84`) |
| 6 | The blast fired a tick after its share of the effect, and how long an effect plays was untested | The effect counts ticks from one, and the play time and the power's load checks have unit tests (`b85cee0`, `7c975cb`) |
| 7 | The overload's `StartIfBelow: 101` spared a controller at full health whose full health is under 100 | It is 200, the least that harms at full health (`a11195f`) |
| 8 | The import skipped a controller whose weapon is missing without a word | It reports it (`59e409a`) |
| 9 | The design note cited lines of `MindController.cs` that our changes moved | It names the methods (`1e0772b`) |
| 10 | The import never makes controllable a unit that upstream leaves without the trait | Left to M5's faithfulness pass, in the note's "Left for later" |
| 11 | STATUS.md and this report were unfinished | Done |

A second review read the branch again after those fixes, built and checked it the same way, and
confirmed each answer. It found one bug that blocked, which the fix of finding 3 had opened,
and three smaller gaps:

| # | Finding | Answer |
|---|---------|--------|
| 12 | Blocking: a unit of the dominator's owner that an enemy controller took on the tick of the take, just before it, became the enemy's for good with the owner's mark, since a controller's take changes a unit's owner only at the frame's end | The take judges a held unit by its controller's side (D-059, `a0c483e`). The case `dominator-takes-newly-held` failed before the fix and passes with it |
| 13 | The dominator's take of a loaded transport, whose passengers go with it, and of a submarine under water were neither recorded nor checked | Both are in the design note and its open question 8, and a case checks the transport (`aa934eb`); the submarine's case waits for a map with water |
| 14 | One branch of the import of `[General]`, for a listed actor without the row's trait, never ran in a test | A test runs it (`1d4d5e4`) |
| 15 | D-061's follow-up, converting one kind of normals to the other as the voxels load, was tracked nowhere | STATUS.md lists it under "Left for later" |

A third review read the branch again after those fixes, built and checked it the same way, and
confirmed the answers to findings 12 to 15. It found the reverse of finding 12, which blocked,
and two smaller gaps:

| # | Finding | Answer |
|---|---------|--------|
| 16 | Blocking: a controller's release, like its take, changes a unit's owner only at the frame's end, so the dominator judged a unit freed on the tick of the take, just before it, by the side that freed it: an enemy's unit that one of the owner's controllers freed escaped, and an ally's unit that an enemy controller freed was taken for good | A unit records the player its change of control gives it to, and the take judges it by that (D-063, `719dac2`); the case `dominator-takes-newly-freed` failed before the fix and passes with it. The fix also gives a unit freed and taken by another side's controller on one tick its own side as its creator, which the case `freed-retaken` checks. That case found a slip of upstream's too: the flag that keeps a unit's link to its controller through the change of owner that control itself makes was cleared too early when control changed twice in a tick. A count of the changes under way replaces it, and `held-given-away` checks that a change of owner by other means still frees a held unit |
| 17 | The import's row for units immune to control takes off the dominator's mark too, but its docs and test didn't say so | They do (`51191ad`) |
| 18 | STATUS.md didn't yet list what is left for later, as the answers to findings 13 and 15 say it does | It lists both |

A fourth review read the branch again after that fix, built and checked it the same way, and
traced the new count and coming owner through every order of events it could find in the
engine: both reset by each tick's end, and the count departs from upstream's flag only where
the flag's slip ended a link. It approved with no blocking finding, and four smaller ones:

| # | Finding | Answer |
|---|---------|--------|
| 19 | STATUS.md's draft claimed a break of every case, where two checks have none; three reviews; a decision number that the runner's branch shares with another; a split of M4 that PLAN.md doesn't hold; and a size against a plan rather than against the split | Each line now says what holds |
| 20 | D-063 counted itself one change to upstream's mind control, though it makes two | It counts the coming owner and the count as the fifth and sixth (`28f2736`) |
| 21 | A controller's check for allies still read a unit's owner, not the side that a change of control under way gives it, so on the tick a unit was freed, a controller allied with the side it went back to could take it | The check reads that side (`28f2736`); a new case, `freed-spared-by-ally`, fails when it reads the owner again or when the shot comes a tick late |
| 22 | `LinkMaster` kept an unused local of upstream's in the block that D-063 changes | It's gone (`31e31b4`) |

A local model's check of `freed-retaken` found that a take made a tick late would pass the
case, whatever the creator; the case now watches the GI every tick and fails then (`ee06228`).
A second check, of `freed-spared-by-ally`, found that its failure said the ally's tower took
the GI when the GI might have died; that case and two of the dominator's that said the same now
say what didn't happen (`50ff91c`).

A fifth review read the fixes made since, built and checked the branch the same way, and traced
the check for allies and the new case through the engine: the case can neither pass with the
fix broken nor fail with it intact. It approved with no blocking finding, and six smaller ones:

| # | Finding | Answer |
|---|---------|--------|
| 23 | The engine's own choice of targets still judges a unit by its owner until the frame's end, so a tower can pick a unit freed earlier in the tick and keep it as its target, though it can take nothing; D-063 didn't say so | Its consequences say so (`551470d`) |
| 24 | A comment on the mind-control map's towers spoke of the map's one power plant, where each side with towers has its own | Corrected (`9b8dfa9`) |
| 25 | The design note's account of the coming owner tied a consequence to both of its readers, where it follows from the check for allies alone, and left out the converse | It follows D-063's context (`551470d`) |
| 26 | `freed-spared-by-ally`'s failure for a late shot didn't say when the shot landed | It names both ticks, or says the tower hadn't fired (`9b8dfa9`) |
| 27 | The power plants of `freed-retaken` and `freed-spared-by-ally` called their idle triggers every tick for the rest of the run | Each clears its trigger once it has run (`9b8dfa9`) |
| 28 | A commit that touches only `OpenRA.Mods.RA2` named its area `yr:` | Its subject names `OpenRA.Mods.RA2` (`31e31b4`) |

Its summary:

> The controller's ally check now judges a unit by the side its change of control gives it.
> Traced through the engine, the new `freed-spared-by-ally` case can neither pass with the fix
> broken nor fail with it intact, and `freed-retaken` now catches a late take. All checks pass,
> and what is left is small doc fixes plus one sentence in D-063 noting that the engine's own
> targeting still goes by the owner until the frame's end.

The fixes made since were checked as the earlier ones were: each new commit built and tested on
its own, the two maps played in full on the last commit, and the breaks of the cases whose
failures they reword run again, every one caught.

## Delegation

89 runs went to the three Macs' local models for M4a, from reading upstream's mind control for
the design to proofreading this report:

- Qwen4 35B-A3B with a 131K context on this MacBook Pro: 12;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 41;
- Gemma 4 26B with 8K on the Mac mini: 36.

All ran on the new runner (`tools/llm/continuation.py`, in a PR of its own), at the highest
effort each model offers. The longest, a case check on Gemma's 8K window (0823), reasoned for
17 minutes through eight compactions and seven continuations, and its point led to a commit.
Four more, run during M4a, read the engine for later parts of M4: how a weapon could spin up,
upstream's spawner parent, a harvester's docking and a unit's delivery of cash (0723, 0724,
0738, 0739).

What they did:

- **Research, 3.** How upstream's controller and controllable react to the game's events (0720,
  0721), and how a support power picks the actors in its area (0740).
- **The design, 22.** A revision of the design note's draft (0722), little of whose text the
  note keeps; checks of the note's citations of upstream's code (0731 to 0735) and of its table
  of edge cases against the code (0761, and 0816 for the dominator's rows); two lists of edge
  cases the table missed (0746, 0747); two bug hunts in the mind-control traits and their rules
  (0741, 0742); eight proofreads and consistency checks of the note and the decision records
  (0743 to 0745, 0754 to 0756, 0758, and 0805 for the records that the review's fixes changed);
  and two proofreads of what the later fixes changed in the note and the records (0817, 0820).
- **Drafts, 35.** The C# behind the stubs (the dominator's effect, the fire tick, the lint),
  their unit tests, the importer's pure functions and rows with their tests, the actors' rules
  and art, and the test maps' cases, eleven tasks of two or three cases each; and, for the
  review's fixes, the bodies of two new lints (0799, 0800), the tests of a lint, of the
  effect's play time and of the power's load checks (0801, 0802, 0804), and two of the
  dominator map's cases (0803, 0807).
- **Checks, 29.** Two proofreads of the maps' headers and comments (0790, 0791); thirteen
  checks of each case against its description (0792 to 0798, 0810, 0812, and 0822 to 0824 and
  0829 for the later cases); seven bug hunts, in the review's fixes and the voxel lint (0806,
  0809, 0814), which found none, and in the coming owner, the count and the check for allies
  (0818, 0819, 0821, 0825), which found nothing that held; and seven proofreads: four of this
  report (0808, 0811, 0815, 0826), two of the status page (0813, 0827), and one of the text of
  the last fixes (0828).

**In commits: 52 tasks**, named by `Delegated-To` trailers, the report's own commit naming its
six proofreads. Their outcomes: 46 edited, 3 accepted, 1 rewritten and 2 rejected; the
rewritten one took two rounds, the rest one. By machine:

- the 131K slot's 9: all edited;
- the second MacBook Pro's 28: 25 edited, 1 accepted, 1 rewritten and 1 rejected;
- the Mac mini's 15: 12 edited, 2 accepted and 1 rejected.

The design note's commit names only the last proofreads and the table's check; the first three
proofreads (0743 to 0745) fed it too, 13 of their 24 fixes. Every line kept from a draft was
reviewed, built and tested first.

**Share.** 41% of M4a's counted code lines (1,303 of 3,169) and 19% of its test lines (208 of
1,092) started as a local model's draft, as measured by `tools/llm/delegation_share.py`. Both
are below the 70% target, and the code's share fell from 52% before the reviews, for these
reasons:

- **The maps' own rules, weapons and `map.yaml` files**, 280 lines, are mine at 0%: each number
  in them fixes what a case checks, and they were written with the cases.
- **The core tests are mine**, as CLAUDE.md asks: the importer's tests of the controllers' and
  the immunity's rows, at 8% and 7%, and the voxel lint's tests. The two 8K drafts of more
  importer tests were rejected (0770, 0771).
- **The dominator's power**, at 21%: most of the class is its interface, a stub of mine as
  CLAUDE.md asks, around the fire tick that Gemma drafted (0764).
- **What the breaks and the reviews led to** is mostly mine: the changes to upstream's
  controller (D-058, D-060), `rules/frozen.yaml`'s new pauses, the cases the breaks made
  stricter, and what changed after the reviews, 428 more counted lines: the `Creeps` player in
  27 maps (108 lines), the normals palettes (17), the two new lints, whose drafts would not
  compile or lost a report and were largely rewritten in review (7% and 12%), and the fix of
  the dominator's race with its two cases. The later reviews' fixes, the coming owner and the
  count of D-063 with four more cases, added 208 counted lines of mine: each case turns on what
  happens within one tick, and I wrote them with the fixes.

Where the drafts held, the share was high: the actors' rules and art 74% to 91%,
`mind_control.py` 80%, `PsychicDominatorEffect` 60%, the mind-control map's script 58% and the
importer's rows 57%.

**Failure patterns**, most frequent first:

1. **Wrong points in proofreads, checks and hunts**, in nineteen of their tasks, each weighed
   before anything changed: fixes that changed what a sentence means or repeated it (MBP2:
   0755, 0758, 0790, 0805, 0815, 0826); right text taken for errors, such as a possessive, a
   doc comment's noun phrase, and OpenRA's conditions taken for something drawn (MBP2: 0791,
   0811, 0813, 0815, 0817, 0820, 0827, 0828); the coming owner's intent and upstream's own
   order taken for bugs, and the count misread (MBP2: 0821, 0825); the dominator taken for a
   master (Gemma, 0761); an intended error taken for a bug (Gemma, 0806); a helper's check of a
   case's tank missed (Gemma, 0810); and right verdicts given for wrong reasons (Gemma, 0816).
   One hunt missed what I found next: Gemma's, in the dominator's take, passed over a unit
   freed earlier in the same tick (0818), which D-063 mends.
2. **Logic errors in code drafts**, each caught in review before it built: the dominator's take
   inverted, so that it took only the owner's allies, with an unlink and trait checks that
   named members that don't exist (Gemma, 0774); the dominator's firing point read as a share
   of the target's health (131K, 0775); the overload's traits keyed by the controller's trait
   rather than the row's (131K, 0772); a controller of one unit gated though it lets its unit
   go, and a lone overload level bounded above (MBP2, 0768); an armament lookup that saw only
   the first armament of a name (131K, 0767); and a lint that reported each voxel rather than
   each actor (MBP2, 0799).
3. **Test-map cases that would not have tested what they said.** Gemma created a case's GIs out
   of the world, where no controller could take them (0781), and waited ten ticks where ten
   seconds were meant (0784); the 131K slot had a case wait for a take it expected never to
   come (0780); MBP2 gave a case's GIs to the controller's own side where the spec asked for a
   third side's (0788), and its carried-off case could not tell a release to the controller's
   new side from one to the old (0785). The breaks found what review missed: the strengthened
   held-frozen-freed in "Verification".
4. **Drafts that would not build or load.** A format string handed to an `Action<string>`
   (MBP2, 0799); a stray brace that closed the test class, and a list compared with strings
   (Gemma, 0801); trait infos without their required fields, which could not load, and an empty
   tuple, which did not compile (Gemma, 0804); usings out of StyleCop's order and no license
   header (Gemma, 0802).
5. **Test drafts that misread the code under test.** MBP2's lint tests set armaments the actor
   lacked, contradicted one another and named a field that `WeaponInfo` doesn't have; after a
   second round the tests were rewritten on its structure (0763). Both 8K drafts of importer
   tests were rejected: their rules listed no actors or put a flag in the wrong section, and
   their indexes couldn't be built (0770, 0771).
6. **Runs that ended without an answer.** One run was exhausted: Gemma declared the cases as
   local functions, which the runner's form check rejects, though its last answer was usable
   and kept (0782). One hung: an expect-regex with a repeated group whose inner quantifier was
   unbounded backtracked without end (0762); the runner's PR is to run the check with a time
   limit, and the specs since use bounded forms. The second MacBook Pro's memory guard refused
   two tasks while another model, not ours, was loaded beside its own (0773, whose task Gemma
   ran as 0774, and 0776, which ran on the 131K slot instead), and held the two map proofreads
   (0790, 0791) for about 25 minutes before it ran them, and a hunt (0825) for five minutes.
   One more was exhausted: Gemma's first hunt in the count of changes (0819) outgrew its 8K
   window after four compactions, and the runner stopped it with a diagnostic rather than an
   empty answer; the second MacBook Pro ran it again (0821).

## Known gaps

- **Buildable in M4c.** The Mastermind, the tower and the dominator exist only on test maps
  until M4c gives the Yuri side its country, its buildings and the sidebar; their cameos, the
  AI's build lists and their place in a skirmish come with it.
- **Sounds and warnings in M5.** The overload's death sound, the controllers' voices, the
  sounds of a take and a release, and the dominator's warnings and EVA lines come with M5's
  faithfulness pass; their keys are named in the design note.
- **Choices ModEnc doesn't settle.** Eight are recorded as open questions in the design note
  and the decision records: a full controller of more than one unit refuses a new one rather
  than letting its oldest go; a count of held units equal to an overload level's count is in
  that level; no controller takes a held unit; a controller that changes hands frees its units;
  the dominator blasts before it takes, takes no ally's units, and keeps for good the units
  that its owner's controllers hold; a freed transport carries back to its creator what its
  controller's side loaded into it; a tower without power keeps what it holds; and the
  dominator takes a transport's passengers with it, even those immune to control, and a
  submarine under water. M5 compares each with the original.
- **A submarine under water** has no case: the dominator takes one, as it takes every unit in
  reach at the ground's or the water's level, but no test map that carries the power has water.
  The case waits for one, in M5.
- **The dominator's mark.** A case checks that a unit taken has the condition that draws the
  mark, but only the screenshots show the mark drawn.
- **Voxel images that mix both kinds of normals** light wrong in part, since one palette
  lights a whole image; in our build the Rhino tank's barrel draws black. Converting one
  kind's normals to the other's as the voxels load would mend them, a follow-up (D-061).
  Mended since, in the answers to the reviews (D-137).
- **Units that upstream leaves without `MindControllable`** stay so: the importer takes the
  trait off a unit its rules make immune, but never adds it. M5's faithfulness pass compares
  every unit's immunity with its rules.
- **C# coverage is unmeasured.** Measuring it needs a coverage collector, which is a download
  that Wenbo hasn't approved; the C# that M4a adds is covered by its unit tests and the two
  maps' cases instead.
- **Two checks have no break.** A yard that a taken MCV deploys, and a GI that a held transport
  unloads, stay with the controller's side because nothing links either to the controller, so
  no break of a line or two could send them back. The rest of each case has its break.
- **Survivors of a destroyed dominator** wait for the Yuri side's infantry (M4c).

## Pull requests

M4a goes up as two stacked PRs, since its code came to nearly twice CLAUDE.md's 3,000 lines.
The counts are changed lines, added plus removed, from `git diff --numstat`; the test maps'
generated `map.bin` files are left out.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|------|
| Part 1 | `m4a-1-importer-and-traits` → `main` | 19, `c45e1f1` to `db472f4` | 2,992: Python tests 872, Python 843, C# 508, YAML and strings 330, C# tests 301, TOML 138 | 474 |
| Part 2 | `m4a-mind-control` → `m4a-1-importer-and-traits` | 33, `8ea8c03` to this report's | 2,997: Lua 1,572, C# tests 536, YAML and strings 494, C# 305, Python tests 47, Python 34, `.luacheckrc` 9 | 465, and this report |

Part 1 holds the design note, the importer's rows with their tests, the C# with its unit tests
(upstream's controller freeing its units when it changes hands, its optional condition, the
dominator's power and effect, `CheckMindControl` and the chrono beam's pause of control), and
the actors' rules and art; no test map uses them yet. Part 2 adds the two test maps and what
they, the breaks and the reviews led to: the lints `CheckFallbackOwners` and
`CheckVoxelNormals`, with the `Creeps` player the maps lacked and the normals palettes the
second found; the pips of a controller without a limit; the dominator's effects drawn whole,
its race with a controller's take and the units it keeps; the coming owner and the count of
changes (D-063); and the docs. Part 2's fixes change part 1's traits and rules, so the two
parts are meant to be merged together, in order.

## Next: M4b plan

M4b is the economy, as M3c's report planned: the slave miner, its slaves and its deployed form
(`SMIN`, `SLAV`, `YAREFN`), and the grinder (`YAGRND`), four rows in two groups.

- **The slave miner.** A harvester that gathers nothing itself: it carries slaves, which go out
  to the ore near it, gather and bring their loads back to it, and it makes new ones when they
  die. It deploys into a refinery that keeps its slaves, and undeploys to move on. When it dies
  its slaves go free, to their own side or to none, which the design note settles from ModEnc.
  Upstream's `BaseSpawnerParent` and `BaseSpawnerChild`, with which upstream's aircraft carrier
  launches its aircraft, already make, track and respawn children and free them when the parent
  dies; the design note reads them first and says what a harvester needs beyond them: a slave's
  gathering, its delivery to the miner rather than to a refinery, and a deploy that keeps the
  slaves. The engine's `Transforms` carries the deploy, as it does the MCV's.
- **The grinder.** A building that units enter to be turned into credits. Whether the engine's
  delivery traits serve, or a small trait of ours, the design note decides; the importer reads
  what share of a unit's cost the grinder pays.

Each mechanic gets a test map with a case per edge case: a slave's master killed while the
slave carries ore, the miner deployed and undeployed with slaves out, the miner taken by a
controller or a chrono beam's hold, and a unit that enters the grinder while held or while it
changes hands. Every case is checked against a break of what it tests, as M4a's were. M4a's
mind control adds two edge cases: a slave and a miner that a controller holds.

M4b keeps `/effort max` on Opus 5.5, PLAN.md's setting for M4.
