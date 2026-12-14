# M3a — Yuri's Revenge Allied and Soviet additions, part a (rules): report

**Branch:** `m3-yr-allied-soviet` (stacked on `m2b-metal-renderer`), opened as four stacked PRs ·
**Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-13

## Summary

M3a is the first of M3's three parts (`docs/design/m3-yr-allied-soviet.md`). It brings in
every Allied and Soviet addition that the engine's and upstream ra2's traits can carry with
rules alone. Each one has a self-checking test map, and each test map was shown to fail
when a feature it checks is broken:

- **Units and buildings:**
  - each side's own dog and engineer;
  - the Guardian GI;
  - the industrial plant;
  - the robot tank and its control center;
  - the battle bunker;
  - the battle fortress;
  - the siege chopper;
  - the spy plane.
- **Support powers:** the battle labs' force shield, the design's item 9, came along because
  its one trait was small. Five test maps also check the powers upstream already had:
  - the nuke;
  - the iron curtain;
  - the lightning storm;
  - the chronosphere;
  - the three paratrooper drops.
- **The importers** bring in the following from Wenbo's files:
  - names and build limits;
  - support powers' charge times and the plant's discount;
  - the new buildings' sizes from the art rules, and the offsets that place their images;
  - soldiers' and new buildings' animations, and a building's own frames and shadows;
  - who may garrison, seats, omni-crush resistance and bursts;
  - how far from its owner's buildings a building may stand.
- **Engine patches**, all small and upstream-able:
  - 0004 lands a paused aircraft straight below itself (D-036);
  - 0005 lets an actor have two attack traits that follow their target (D-037);
  - 0006 keeps cancelled orders from stranding a deployed siege chopper on the ground or
    in the air (D-039);
  - 0007 lets a script's hunt use an actor with two attack traits (D-040);
  - 0008 fixes a crash in upstream's code: any psychic who took a voxel vehicle crashed
    the game, through the mind-control overlay (D-042). The robot tank's test found it.

  The siege chopper needs the first four (D-035).
- **Script calls of ours** let a test do what a player's orders do:
  - use a support power through its charge (`OrderSupportPower`, `IsSupportPowerReady`);
  - board a transport or a garrison, with the cargo and alliance checks the engine's own
    call skips (`OrderEnterTransport`, D-033);
  - deploy a unit (`OrderDeploy`).
- **The skirmish AI** builds the new units and buildings it can use. A test map plays four
  AIs against each other for 20 minutes and records how many they field of the six new
  types that bring mechanics of their own; the Allied dog, also on their lists, is
  upstream's dog with its own art, voices and name. What an AI builds is partly random, so
  the runs differ. The two at the end of M3a fielded all six between them: the first all
  of them; the second, after the
  second review's fixes, the Guardian GI, the robot control center and its robot tanks
  and the battle fortress, but no industrial plant or siege chopper. An earlier run
  fielded only the Guardian GI in its 20 minutes. M5's AI work makes these choices
  deliberate.

**Size.** M3a is about 10,400 changed lines, nearly three fifths of them tests and test
maps. The design note had planned it as one PR well under CLAUDE.md's ~3,000 lines, so it
goes up as four stacked PRs ("Pull requests"). M3 as a whole was already about twice
PLAN.md's estimate. M3a alone coming out at three times its own share suggests M3 will end
up past double: see "Next".

## Acceptance

PLAN.md checks M3's acceptance at the end of M3c. M3a's share of it:

| Criterion | M3a |
|-----------|-----|
| Every M3 row in FEATURES.md ✅ with a test map | ✅ for M3a's 20 rows: `ADOG`, `SENGINEER`, `GGI`, `NAINDP`, `ROBO`, `GAROBO`, `NABNKR`, `BFRT`, `SCHP`, `SCHD`, `SPYP`, and nine support powers, the spy plane's, the force shield's and seven of upstream's. The nine country rows are upstream's own. Left for M3b: `V3`, `V3ROCKET`, `DRED`, `DMISL`, `BORIS`, `BPLN`; for M3c: `DRON` and `CLEG`, both partial. `NATBNK` moved to M4, as the design note decided |
| `make check` and `make test` pass | ✅ (with the real import and with CI's placeholder import) |
| A full skirmish, AIs on both sides, runs 20 minutes without exceptions | ✅ four AIs, two Allied and two Soviet, each against the other three, played 20 minutes with no exception in each of the two runs at the end of M3a, the second after the second review's fixes. Between them they fielded all six of the new types the test watches (see "Summary"). Their logs and replays stay local. The third review's fixes changed only comments, tests and where the new buildings' images are drawn, which the simulation doesn't read, so it wasn't run a third time |

## What was built

| Item | What it is | Where |
|------|------------|-------|
| Dogs and engineers | Each side builds its own: the Allied dog and the Soviet engineer are actors of their own with their own art, voices and names, inheriting upstream's | `mods/yr/rules/allied-infantry.yaml`, `soviet-infantry.yaml` |
| Guardian GI | Deploys to switch from its rifle to its missiles and stand still; deployed, tanks can't crush it | `allied-infantry.yaml` |
| Industrial plant | While it stands and has power, the vehicles its bonus covers cost less and so build faster | `soviet-structures.yaml`, the importer's discount |
| Robot tank and control center | The tank moves and fires only while its owner has a powered control center. It can't be mind-controlled and never gains rank. The industrial plant discounts it, as it does every vehicle and aircraft the original's plant discounts; the importer reports any it can't | `allied-vehicles.yaml`, `allied-structures.yaml` |
| Battle bunker | A buildable garrison: soldiers who may occupy buildings board it and fire out with their garrison weapons. Dogs can't enter | `soviet-structures.yaml` |
| Battle fortress | An open-topped transport whose passengers fire out while it moves; it fires only their weapons (D-034). It crushes vehicles, but not those the original makes resistant | `allied-vehicles.yaml`, `open-topped.yaml` |
| Siege chopper | One actor: it fights from the air, and deployed it lands and shells the ground through a turret (D-035). Deployed, it refuses the orders that would move it. It needs engine patches 0004 to 0007 (D-036, D-037, D-039, D-040). A script call of ours, `OrderDeploy`, deploys it in tests | `aircraft.yaml`, `OpenRA.Mods.YR/Scripting/DeployProperties.cs` |
| Spy plane | The Soviet radar's power flies a plane over the target and leaves a camera there; the plane itself sees nothing on its way. A narrow facing arc lets the plane pass its target, which is when the camera goes up | `aircraft.yaml`, `soviet-structures.yaml` |
| Force shield | Both battle labs' power shields the buildings in a square around its target and blacks out its owner's power. The blackout is `PowerOutageOnSupportPower`, a trait of ours (D-038) | `defaults.yaml`, `OpenRA.Mods.YR/Traits/PowerOutageOnSupportPower.cs` |
| Test maps' script calls | `OrderSupportPower` and `IsSupportPowerReady` use a power through its charge, as a player's order does, though without the checks a click makes on the target; `TestMap.WhenPowerReady` waits for a charge. `OrderEnterTransport` boards a soldier as a player's order does: the engine's `EnterTransport` skips the cargo and alliance checks (D-033). A failed case ends a map's run at once | `OpenRA.Mods.YR/Scripting/`, `mods/yr/scripts/test-map.lua` |
| The AI | Its build lists name the new units and buildings, its air squads take the siege chopper, and its defense squads guard the new buildings | `mods/yr/rules/ai.yaml` |
| Importers | Names and build limits; support powers' charge times; the plant's discount; building sizes, the offsets that place their images and placement distance, from the art rules; soldiers' and buildings' animations; garrison rules, seats, omni-crush resistance and bursts; a building's own frames and shadows | `tools/import/`, `tests/tools/` |
| Build | `make` now fails when the solution doesn't build | `Makefile` |

## Verification

**Test maps.** Each map plays itself and prints a verdict per case
(`tools/testmaps/run_test_map.py <map>`). The last column lists breaks made to the rules, to
our C# or to an engine patch, for one run each. Every one failed the case that should catch
it, and each was undone afterwards. At the last commit, after the history was restructured,
every map but the skirmish was played once more, and every one passed; one of those runs
hit the driver crash below first, and passed when run again.

| Map | Cases | Breaks that fail it |
|-----|-------|---------------------|
| `sides` | allied-dog, allied-engineer, soviet-dog, soviet-engineer, captured-barracks | the Soviet dog open to both sides (allied-dog) |
| `guardian` | rifle, rifle-no-air, missile-tank, missile-air, deployed-not-crushed, undeployed-crushed | a deployed Guardian GI that tanks can crush (deployed-not-crushed) |
| `plant` | full-price, discount, low-power | a plant that gives no discount (discount); a discount kept in low power (low-power) |
| `robot` | moves, stops-without-power, moves-with-power, stops-without-center, holds-fire, fires-with-center, resists-control | a control center that works in low power (stops-without-power); holds-fire without the pauses on the tank's turret, gun and attack; without patch 0008, Yuri's taking the medium tank crashed the game |
| `bunker` | enemy-refused, garrison, dog-refused, guardian-refused, fires, unload | the script call's alliance check removed (enemy-refused); a bunker that takes any soldier (dog-refused); a Guardian GI that may occupy buildings (guardian-refused) |
| `fortress` | board, full, fires-moving, crushes-vehicle, resists-crushing, unload, psi-holds-fire | a fortress that crushes no vehicle (crushes-vehicle); psi-holds-fire with the psi commando's transport gun put back |
| `chopper` | built, fires-flying, lands, shells, holds-ground, lifts-again, changes-mind, hunts, blocked | the landing's pause removed; the landed attack removed; the landed muzzle at the body; patch 0006's change to the flight undone (lifts-again) and its change to the landing undone (changes-mind); without patch 0007, hunts threw |
| `spyplane` | hidden, charges, flies, reveals, camera-goes | a plane that sees |
| `forceshield` | charges, blacks-out, shields, units-exposed, wears-off, power-returns, captured | the shield's damage cut removed; the blackout removed; the blackout trait's owner change removed (captured) |
| `nuke` | charges, launches, strikes | the power removed; a two-minute missile flight |
| `ironcurtain` | charges, protects, wears-off | the curtain's damage cut removed; a 100-second curtain |
| `lightningstorm` | charges, strikes, ends | a 40-second storm |
| `chronosphere` | charges, shifts, kills, stays | a tank that returns; infantry that moves instead of dying |
| `paradrop` | charges, american-drops, allied-drops, soviet-drops | the air force command dropping conscripts; the tech airport giving a Soviet owner no power |
| `skirmish` | plays | (its one case is the runner's own check for a crash or an exception) |

**Checks**, all at the last commit:

- `make` and `make check`: zero warnings.
- `make test`, with the real import and with the placeholder import that CI uses: the
  mod's 38 NUnit tests, the Metal renderer's 125 and its 223 Swift tests pass in both.
- `./utility.sh --check-yaml`: no warnings.
- luacheck: every test map, no warnings.
- ruff, ruff format and mypy `--strict` on `tools/`.
- pytest: 1,303 passed, 1 skipped.
- Line coverage: `tools/` 99.6%, `tools/import/` 99.7%. C# coverage isn't measured, as in
  M2b: the SDK has no collector.

**Two failures outside the mod**, both noted for M5:

- **Apple's OpenGL driver crashed three times** in the 156 test-map runs of M3a, each time
  with a segmentation fault inside the driver: once in `glClear` on the render thread
  (`forceshield`, crash report `dotnet-2026-12-13-042307.ips`), and twice looking up a
  texture as the mod finished loading, before any case ran (`survivors`,
  `dotnet-2026-12-13-085133.ips`, in `glDrawElements`; `ironcurtain`, which left no crash
  report, after the same warning from the driver about a texture it couldn't load). Every
  rerun passed. Test maps run on
  `launch-game.sh`'s default renderer, OpenGL, because only the dev app defaults to Metal
  (D-025).
- **One `make test` died with a bus error** while compiling the engine. The same build passed
  on the next run.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/` and are never committed:
  - `m3a/forceshield/tick-400.png`: the shielded barracks, tinted, beside the exposed one, both
    under two tanks' fire;
  - `m3a/lightningstorm/tick-340.png`: the storm's clouds over the enemy plant, a bolt striking
    beside it, and the darkened sky;
  - `m3a/chronosphere/tick-330.png`: the tank alone at its destination; the GI beside it died
    in the shift;
  - `m3a/nuke/tick-515.png`: the warhead's blast and its radiation where the target plant stood;
  - `m3a-offsets/robot-in-view/tick-150.png`, `plant-in-view/tick-700.png` and
    `bunker/tick-150.png`: the robot control center, the industrial plant and the battle
    bunker, each standing whole on its cells with the offset the import computed from its
    foundation (D-041). `bunker-no-offset/tick-150.png` plays the same replay without the
    bunker's offset: only its roof shows above the ground.

## Independent review

The `code-reviewer` subagent reviewed the full branch diff against §7a with fresh context,
four times.

**Pass 1: changes required.** One blocking finding and thirteen others. Every one is fixed
or answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | A deployed siege chopper could lock up for good: a flight queued while it stood landed and paused never ended once cancelled, so the undeploy queued behind it never ran, and a stop or a second deploy during its descent left it hanging in the air | Engine patch 0006 ends a cancelled flight of a landed, paused aircraft and always finishes a forced landing, and a deployed chopper refuses the orders that would move it (`a573cab`, D-039). The chopper's map reproduces each path (lifts-again, changes-mind, holds-ground); undoing either half of the patch fails its case again |
| N1 | The Guardian GI might inherit the GI's imported right to garrison | It has its own imported value. The bunker's map turns a Guardian GI away (guardian-refused, `8da398a`), and the importer note says how an actor that inherits another takes its parent's imported values (`f4577e5`) |
| N2 | A script's `Hunt()` throws for the siege chopper, which has two attack traits | Engine patch 0007 hunts with every enabled attack trait (`a573cab`, D-040; the chopper's hunts case) |
| N3 | The robot tank's map passed with the weapon's pause removed | Three cases check the weapon's pause and the immunity to mind control (`39e048f`). The last found a crash in upstream's mind-control overlay on any voxel vehicle, which engine patch 0008 fixes (D-042) |
| N4 | The force shield's map said units aren't shielded without checking it, and no case captured a lab | The units-exposed and captured cases (`e2abd13`) |
| N5 | The industrial plant couldn't be captured, with no reason given | It says why, and drops the capture notice too (`e2abd13`) |
| N6 | The import skipped, without a word, an actor the original's plant discounts whose rules lack the discount | The import names each such actor, and those it named now inherit the discount (`cdce7c9`) |
| N7 | `SupportPowerProperties` didn't declare the trait it needs | It requires the support power manager (`8da398a`) |
| N8 | `OrderEnterTransport` skipped the alliance check a player's order makes | It drops an order into a transport that isn't allied (enemy-refused, `8da398a`) |
| N9 | The new buildings' sequence offsets were chosen by the size of their art | The sequence import computes each offset from the building's foundation (`b9835b7`, D-041) |
| N10 | The fortress's map depended on an imported number of seats | The map fixes the fortress's seats and its soldiers' shares of them (`e2abd13`, `528c22c`) |
| N11 | `TestMap.Train`'s timeout could fail a case still running past it; the outage trait's description said "this actor's support power" where any of its powers triggers it | The timeout fails only a case whose unit never came; the description says any power (`8da398a`) |
| N12 | The AI wouldn't defend the new buildings | Its protection list includes them (`9d81fe0`) |
| N13 | No case for a bunker's occupants dying with it; no NUnit tests for the new C# | The first is M5's, by design. The new C# is three scripting classes and one trait that call into the engine, and the test maps run them in the game |

**Pass 2: changes required.** One blocking finding and twelve others. Every one is fixed or
answered:

| # | Finding | Fix |
|---|---------|-----|
| B1 | The new name row wrote a Fluent key the string table has no message for, which the engine shows as the bare key, and `make test` warned about it | The rules import reads the string table and keeps the hand-written name of such an actor, reporting it; tested (`f4577e5`) |
| N1 | The placeholder `make test` never ran on placeholders, since the placeholder import keeps existing outputs | The checks move the imported files aside first, so the lint reads the placeholders; both runs pass ("Checks") |
| N2 | The psi commando fired the SEAL's gun out of the battle fortress | Like the other mind controllers it has no weapon to fire out of a transport (`db3e525`; psi-holds-fire) |
| N3 | The robot map's holds-fire case passed for another reason than its comment gives | The tank is stopped before the attack order, so the order runs; without the pauses the case fails (`5f6e6f0`) |
| N4 | D-039 understated what patch 0006 changes, and the patch released a forced landing by the current activity alone | D-039 says what changes and what the upstream pull request must mention; the aircraft keeps the landing it queued and is released once that landing has run or left the queue (`8e1ff0d`) |
| N5 | Patch 0007 allocated a closure per actor in `Hunt` | A plain loop over the attack traits (`8e1ff0d`) |
| N6 | That an actor takes its parent's imported value for a key its own section leaves out was undocumented | The importer note says so (`f4577e5`); the third pass checked every parent and child among the imported types |
| N7 | The skirmish claim wasn't backed by a run yet | The final runs field the new types ("Acceptance") |
| N8 | `DeployProperties`' description didn't say the deploy is queued | It does (`62b353d`) |
| N9 | A comment read as if a spy's infiltration blacks out the new owner | Reworded (`62b353d`) |
| N10 | A civilian building's garrison can't fire | Recorded in FEATURES.md as M5's (`375cec7`) |
| N11 | The two design notes disagreed on where the fortress's passenger weapons come from | Both say they are hand-written, with imported values (`375cec7`) |
| N12 | STATUS.md was stale | Updated with these PRs |
| N13 | A design note gave two of the original's art values | Removed, from the history too (pass 3, B1) |

**Pass 3: changes required.** One blocking finding and nine others on the branch, plus one
before it:

| # | Finding | Fix |
|---|---------|-----|
| B1 | Values from the player's files were still written in four design notes and an importer comment | Reworded without them, and removed from the unpushed history; `git log -S` and a `git grep` of every commit's tree find none |
| N1 | The rewrite's backup ref still reached the old commits | Deleted |
| N2 | The offsets typed for the new buildings, each copied from an upstream building of the same size, still told their sizes | The sequence import computes them from the foundation (`b9835b7`, D-041). The history was restructured so that this change comes in where the offsets first did: no commit has them, and every later commit's tree changed with it, so each part was built and tested again at its new last commit ("Pull requests"). The screenshots in "Verification" show the buildings standing on their cells |
| N3 | The test of an unreadable string table couldn't fail | It gives the import a valid index and checks the table's own error (`4f632be`) |
| N4 | A design note named the wrong Fluent file | Fixed (`4f632be`) |
| N5 | This report's draft: a stale count of delegated lines, a claim that every map was checked against a break of what it tests, and a claim no case checks | Updated; "Verification" names the break each map was checked against |
| N6 | STATUS.md was stale | Updated with these PRs |
| N7 | The design note's line count was stale | Updated with this report |
| N8 | The art sequence table credited its frame times to upstream's "templates" | It names upstream's infantry sequences (`4f632be`) |
| N9 | The robot map stated the range of Yuri's weapon | It no longer does (`4f632be`) |
| N10 | Six headings in FEATURES.md, written by M2's inventory tool, carry counts from the player's files | Outside this branch: the fix belongs in the tool that writes them, a follow-up |

**Pass 4: approved.** No blocking finding and six others, each fixed or answered:

| # | Finding | Fix |
|---|---------|-----|
| N1 | The mapping's garrison comment gave a seat size, which could read as the original's for the soldiers who garrison | It says how a garrison counts without one, and the import reports any occupier that weighs more than one soldier, since a garrison would hold fewer of it (`112e5c5`) |
| N2 | This report put the bunker's guardian-refused case down to a break that failed dog-refused first, so guardian-refused never ran | One run, with the Guardian GI turned into an occupier, fails guardian-refused alone ("Verification") |
| N3 | The delegation counts stopped at task 0390, before the proofreading of this report | Counted again through the last task ("Delegation") |
| N4 | The report said the offset fix was added on top, but the history was restructured, and parts 2 and 3 weren't rebuilt at their new last commits | Pass 3's rows say so, and each part was built and tested again at its own last commit ("Pull requests") |
| N5 | The importer note's paragraph on inherited imported values named only actors, though ten new weapons inherit too | It covers weapons (`55a090d`) |
| N6 | The power call's description likened it to a player's click, which also checks the target; the skirmish's comment left out the Allied dog; the design note's line count was stale; the commits from before the restructure are still reachable through local reflogs | The two comments say what they leave out (`174197e`, `e56a8f2`), and the line count matches this report's. The old commits were never pushed, and no branch or remote reaches them |

## Delegation

139 tasks went to the three Macs' local models: Qwen4 35B-A3B with a 131K context on this
MacBook Pro, Qwen4 35B-A3B with 8K on the second MacBook Pro, and Gemma 4 26B with 8K on the
Mac mini. All ran at high reasoning effort.

- **In commits: 92 tasks**, named by 93 `Delegated-To` trailers: 18 accepted as drafted, 55
  edited, 1 rewritten and 19 rejected. 90 took one round, 3 took two. By machine: the 131K
  slot's 29 were all edited; the second MacBook Pro's 28 had 7 accepted, 15 edited, 1
  rewritten and 5 rejected; the Mac mini's 36 had 11 accepted, 11 edited and 14 rejected,
  most of them proofreading this report, which found two slips and otherwise nothing. Every
  accepted line was reviewed, built and tested first, and the test maps' new cases were
  checked against breaks of what they test ("Verification").
- **In no commit: 47 tasks.** 23 were reviews and checks: 21 ran out of tokens before a
  verdict, one (0352) reasoned through 17,679 tokens and answered nothing, and one (0362)
  found no defect in patch 0008. Of 24 drafts, 21 ran out of tokens and one was left unused.
  Two were used without a trailer, so the share below doesn't count their lines: 0247's
  tests went into `650abd2` and 0280's into `64be564`.

**Share.** `tools/llm/delegation_share.py m2b-metal-renderer` measures it from `git blame`
and the saved drafts: **45%** of the counted code lines (2,406 of 5,288) and **41%** of the
test lines (678 of 1,641) started as a local-model draft. That is short of CLAUDE.md's 70%:

- two of the three Macs run 8K contexts, and at high reasoning effort 64 of their 107 runs
  ran out of tokens, against 1 of 33 on the 131K slot. I wrote or finished those;
- the five engine patches are mine, as CLAUDE.md assigns them, and so are most of the
  review round's fixes, which were small edits across many files.

**Failure patterns**, most frequent first:

1. **Out of tokens on 8K.** An 8K slot finishes only a short answer with little to work
   out. Reviews suffered most: 28 of the 46 reviews and checks ran out before a verdict, so
   I reviewed every change myself and gave the independent reviewer the whole branch. Five
   of the sixteen passages of this report sent for proofreading ran out too, and a short
   passage was no safer than a long one: one of three lines ran out where one of five rows
   finished.
2. **Comments that state the wrong reason**, such as a delay put down to a building's
   build-up, or a header saying units take the force shield's condition, the opposite of
   the rules. Each was rewritten in review to state the real reason.
3. **The engine's timing in test maps:** a unit a script creates joins the world at the
   end of the tick; a captured unit's stance resets under its new owner, so it fires on its
   old side; Lua 5.1 has no integer division; `CanTarget` checks no weapon. The cases were
   rebuilt around each.
4. **Logic slips caught in review:** a set shared across the importer's power rows skipped
   every second row's types; a helper called unqualified sized only one-cell buildings; test
   functions at module level took a stray `self`.
5. **Reviews that were wrong:** of the few that finished or left usable reasoning, three named
   a defect that wasn't one. The 131K slot's review of patch 0006 (0361b) found three: one was
   real, and the independent reviewer had found it too; the fixes it proposed for the other
   two would have dropped a queued deploy or brought back the take-off loop the patch ends.

## Known gaps

- **Bunker and fortress:** their ports are upstream's, not the original's, until M5 reads
  their firing positions.
- **Garrison occupants:** they die with their building, as upstream's do.
- **Civilian garrisons:** they can't yet be entered.
- **Battle fortress:** the original's primary weapon is left out (D-034). An empty fortress
  only crushes.
- **Siege chopper:**
  - Its landed attack voice is left out: the engine answers with the first attack trait's
    voice (D-035).
  - One blocked from landing holds its place in the air until it is undeployed.
  - Its speed is the Night Hawk's until M5 calibrates the jumpjet speed.
  - Its deploy animation isn't played.
  - Its landed muzzle offset is a placeholder.
  - Patch 0006 has three changes, and a test map checks two of them. The third, which
    clears a forced landing that a second deploy cancelled before the descent began,
    can't be reached from a script: Lua runs after the activities and before the aircraft's
    own tick, so a script's order never falls in that gap. D-039 argues it from the code.
- **Force shield:**
  - Its duration, area and blackout are upstream placeholders until the import reads the
    original's.
  - Its area is a square.
  - Its animation and sounds wait for M5.
- **An upstream bug, `Hovers`:** a disabled `Hovers` lowers its offset one step too far, to
  below the ground. A landed hoverer's muzzle then starts its shells in the ground, where they
  burst at once. The siege chopper works around it with a raised muzzle. The fix is one
  comparison in `Hovers`, a candidate upstream PR (not posted).
- **The AI:**
  - It fires only the powers upstream's AI decides on, the nuke and the American
    paratroopers: not the force shield, the chronosphere, the lightning storm, the iron
    curtain, the spy plane or the tech airport's drops. Deciding on them is M5's.
  - It doesn't deploy the siege chopper.
  - It builds no engineers or battle bunkers: upstream's AI neither captures nor garrisons.
- **Test maps run on OpenGL**, the fallback, not on Metal ("Verification").

## Pull requests

M3a is about 10,400 changed lines, so it goes up as four stacked PRs of about 3,000 lines
or fewer, each targeting the one before it; part 1 targets `m2b-metal-renderer` (PR #14).

The history was restructured twice before any of it was pushed: the third review's offset
fix went in where the offsets first came in, and the placeholder string table's keys moved
to the end of part 3, so that CI passes on part 3 by itself. After that, each part was
built and tested again at its own last commit, in a scratch copy whose engine has that
part's patches and no others, with CI's placeholder import and CI's checks: `make` and
`make check`, the packaging and Lua script checks, luacheck, `make test` with warnings as
errors, ruff, mypy, pytest and shellcheck. All of them pass at every part.

| Part | Branch | Commits | Lines | What it adds |
|------|--------|--------:|------:|--------------|
| 1 | `m3a-1-importers` | 6 | 3,023 | M3's plan and M3a's design; the shared MiniYaml writer and INI reader; names, build limits, charge times and the plant's discount; building sizes and soldiers' animations from the art rules |
| 2 | `m3a-2-first-types` | 7 | 2,849 | Buildings' animations, own frames and the offsets that place their images; garrisons, seats, crush resistance, bursts and placement distance; each side's dogs and engineers, the industrial plant, the robot tank, the Guardian GI and the battle bunker, with their test maps |
| 3 | `m3a-3-fortress-chopper` | 11 | 1,829 | The Guardian GI's test map; a failed case ends a run; the battle fortress; the siege chopper with engine patches 0004 and 0005; the spy plane; `make` failing on a broken build; the placeholder string table's keys |
| 4 | `m3-yr-allied-soviet` | 24 | 3,128 | The force shield; test maps for upstream's support powers; the 20-minute AI skirmish; the reviews' fixes, with engine patches 0006 to 0008; and this report |

Merge them in order, after M2b. As with M2b, delete each part's branch once it has merged,
so GitHub retargets the next part.

## Next: M3b plan

M3b is items 10 and 11 of the design note, the spawned actors. It is under way on the branch
`m3b-spawned-actors`, stacked on this one, and its design note,
`docs/design/m3b-spawned-actors.md`, is written:

- **The V3 and the dreadnought,** whose missiles are actors that fly their own arc and can
  be shot down. The launchers build on upstream ra2's `BaseSpawnerParent`, which M4's
  Boomer reuses:
  - a missile has a small positioning trait of its own rather than the engine's `Aircraft`,
    which brings landing, idling and repulsion it must not have. It enters the world's maps
    so that warheads and anti-air units find it;
  - its flight follows the engine's integer arc, `WPos.LerpQuadratic`, with its pitch
    taken from the arc's slope, so the simulation stays deterministic;
  - the launcher's weapon pauses while no missile is aboard rather than turning off: a
    paused weapon keeps a player's attack order going, and a disabled one ends it.
- **Boris,** whose designator calls in a team of strike planes. The planes attack until
  their ammunition runs out and then leave the map. The engine ends such an attack only
  for a plane that can rearm, so each plane may rearm at no building.

Written so far, each with its unit tests: the arc, the missile's positioning and flight,
the launcher, the air strike and the placement of its team, and the importer's new
conversions and its rows for the missiles, the launchers and Boris. The units' rules, the
AI's build lists and the test maps of the V3 and Boris are drafted. Next: the
dreadnought's test map, on water that a small tool of ours floods into upstream's blank
map; a missile shot down in flight; the rest of the design note's edge cases; and the
skirmish. M3c's items get a design note of their own in the same way: the interfaces as
compiling stubs, the core tests first, the implementation delegated in tasks of one to
three files.

Each M3 part runs the 20-minute skirmish, so a regression shows up in the part that caused
it.

**M3's size.** The design note put M3 at about twice PLAN.md's estimate, because six
mechanics need C#. M3a alone came to three times its planned share, mostly in tests and test
maps, so M3 will most likely end past double. CLAUDE.md asks me to say so: the plan stays as
it is, and M3b and M3c each go up as stacked PRs of about 3,000 lines or fewer.
