# M4d — the Yuri side, part d (its infantry): report

**Branch:** `m4d-yuri-infantry`, on `main`, one PR · **Claude Code setting:** Opus 5.5, max ·
**Date:** 2026-12-19, after a pause from 16 to 18 December

## Summary

M4d is the fourth of M4's seven parts, as M3c's report planned them: the Yuri side's infantry
and power, designed in `docs/design/yuri-infantry.md`. A Yuri player now builds past the yard on
its own power, since the bio reactor (`yapowr`) is the side's power plant and takes soldiers
aboard for more of it; trains a basic soldier of its own, the initiate (`init`); copies what
its barracks trains in the cloning vats (`naclon`); and, once it has taken a Soviet or an Allied
barracks, trains that side's dog at any barracks of its own. Every Yuri building but the naval
yard and the wall now gives up soldiers when it is sold, and every one but those two and the
psychic tower when it is destroyed, the psychic dominator among them, which M4a left. M4d adds:

- **the bio reactor** (`yapowr`), the Soviet power plant's kind (D-083): a `Cargo` that takes
  both of the soldiers' cargo types and one power trait for each of its places, switched on by
  the number aboard (D-084); the deploy order or a sale puts the occupants out alive, a death
  kills them with it, and whoever takes it takes them and their power (D-085);
- **the initiate** (`init`), the conscript's kind: its psychic weapon in the open and through a
  battle fortress's ports, and its garrison weapon from inside a building; it joins the side's
  starting units where the Soviet side starts with conscripts, in the same number, and the AI
  trains it as often as conscripts;
- **the two dogs**, `ydog` the Soviet dog's kind and `yadog` the Allied dog's, each trained once
  the Yuri player holds a barracks of that side;
- **the cloning vats** (`naclon`) become a Yuri building, upstream's actor and trait as they are;
- **the crews** (D-086): a `SpawnActorsOnSell` block for the Yuri country in `^Building`, the
  two yards' Yuri blocks adding a Yuri engineer, and a survivor list on every Yuri building that
  leaves any, by the role of its Soviet counterpart;
- **two changes to the importer:** a row, `[[occupant_power]]`, which reads a carrier's room and
  the power each soldier adds from his files and writes one power trait per place into the
  imported rules; and a footprint step that gives each building whose images the sequence import
  draws from its art the size of the same foundation (D-088), which M4c's Yuri buildings needed
  as well, keeping a building's own footprint where its size already fits and its size where a
  new one would cover one of its exits;
- **`^CargoPips`**, the carriers' passenger pips written once, for the battle fortress, the
  battle bunker and the reactor; and descriptions of their own for the initiate and the reactor.

The results:

- Three new self-checking maps play 28 cases: `yuri-reactor` 11, for the power each soldier
  aboard adds, its room, how its occupants leave it and what an outage, damage or a change of
  owner does to them; `yuri-vats` 7, for what the vats copy and when they don't; and
  `yuri-infantry` 10, for the three ways the initiate fires at each of its two ranks, both dogs
  and the crews of every Yuri building. Each map sets the numbers its cases count on itself, so
  no case depends on a number from the import. `yuri-reactor` does need the import itself, which
  writes the conditions of the reactor's second and third place.
- All 46 breaks of the rules were caught, 10 for `yuri-reactor`, 5 for `yuri-vats` and 31 for
  `yuri-infantry`, each by the case meant to catch it.
- Each of the 44 commits before this report was built and checked by itself. All pass but for two
  faults that the reviews found and later commits fix: CI's `make test` at 21 of them and
  `mypy --strict` at five, all pushed before they were found ("Independent review").
- Every self-checking test map of every milestone passes on the final code and its import:
  38 maps and 352 cases.
- The independent review's first round found one blocking bug, the initiate firing the
  conscript's carbine from a battle fortress, and eight smaller findings; each is fixed or
  recorded with its reason. The second found one more, `mypy --strict` failing on the
  importer's tests, and seven smaller findings; the third and the fourth approved the branch
  with nothing blocking, and their six and three smaller findings are fixed too ("Independent
  review").
- Delegation: 44 tasks went to the local models. About 22% of the changed lines of code and
  tests survive from their drafts, short of the 70% target, since the rules, which follow
  private checks against Wenbo's files, and most of both reviews' fixes were mine
  ("Delegation").
- Python line coverage is 99% on `tools/` and on `tools/import/`, where `rules_from_ini.py`, the
  one script M4d changes, misses only its `__main__` line. C# coverage is unmeasured, as in M4a
  to M4c, and M4d adds no C#.
- Pull request: one, 2,950 changed lines of code, tests, test maps and rules, into `main`.

## Acceptance

PLAN.md checks M4's acceptance at the end of M4g, and M3c's report gives each part its rows of
FEATURES.md, five for M4d. Each criterion stands like this:

| Criterion | M4d |
|-----------|-----|
| Every Yuri row of FEATURES.md ✅ with a test map | M4d's five rows have their test maps: the initiate, the vats and the reactor are done, and both dogs partial, their own voice and sounds waiting for M5. The side's other rows come with M4e to M4g |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Verification") |
| A skirmish of Yuri against Allied and against Soviet, AIs on all sides, runs thirty minutes without exceptions | at M4g: the side has no radar until M4e, and joins Random only once it can play a whole game (D-081) |
| Screenshots of each superweapon and of mind control at work | M4d adds neither; its own frames are in "Screenshots" |

## What was built

### The initiate

The initiate (`init`) is the side's basic soldier. It trains at the Yuri barracks, fires its
psychic weapon in the open and from a battle fortress, and fires a garrison weapon from inside a
building it occupies (D-083).

It inherits the conscript, `e2`, in `mods/yr/rules/yuri-infantry.yaml`, and keeps its two
garrison armaments, which name the initiate's own weapons as its main armament does. It
inherits the conscript's open-topped armaments too, which a battle fortress fires through its
ports, and `mods/yr/rules/open-topped.yaml` now names the initiate's psychic weapon in them, as
it names every other soldier's primary. Its four weapons, the psychic weapon and the garrison
weapon each with an elite form, live in `weapons/psychic.yaml`: each
inherits upstream's machine gun with a burning death and leaves the fire its art names on what
it hits; their numbers come from the importer's weapon rows, as the initiate's own do. Its body
comes from the art rules through a new infantry row, the image of its fire is in
`sequences/misc.yaml`, and its description is its own rather than the conscript's.

The side now starts with initiates where the Soviet side starts with conscripts, in the same
number, so M4c's lint of the starting units still finds every class a group for. The AI trains
them as often as conscripts. `yuri-infantry` checks the three ways it fires:
`initiate-fires-in-open`, an initiate in the open shooting a conscript that holds its fire;
`initiate-fires-from-garrison`, one aboard a bunker shooting a conscript beside it; and
`initiate-fires-from-fortress`, one aboard a battle fortress that keeps its place, since a
fortress that drove onto the conscript could crush it. The map's own weapons make the
conscript's carbine harmless, and give the initiate's weapons a reach of their own and a harm of
their own against an armor that the map's conscripts wear, so a conscript loses health only to
a weapon of the initiate's. The reactor map trains initiates for `occupants-hold-fire`, and the
vats map copies them.

### The dogs

The two dogs are the side's prize infantry: a Yuri player trains one once it holds a barracks of
that side, at any barracks of its own, since one queue serves them all. Until then neither
shows.

`ydog` inherits `dog`, the Soviet dog, and `yadog` inherits `adog`, the Allied dog; each takes a
`Buildable` for the Yuri player, with prerequisites written by hand, as D-080 has every Yuri
type's. They bite as their kinds do, and their numbers come from the importer. The AI may train
them as it does the other dogs. Their voice and sounds are their parents' until M5 maps the
original's.

`yuri-infantry` checks both in `dogs-from-captured-barracks`: each dog is refused until Tester
takes a barracks, and then only the dog of the side whose barracks Tester took is trained.

### The bio reactor

The bio reactor (`yapowr`) is the side's power plant. Soldiers board it as they board a
transport, and each soldier aboard adds its own power to the player's.

It inherits `napowr` in `mods/yr/rules/yuri-structures.yaml` (D-083) and adds a `Cargo` that
takes both of the soldiers' cargo types, `Infantry` and `Occupier`, with `LoadedCondition:
reactor-occupants`. It carries no `MaxWeight` of ours, so without the import no one boards it.
The importer gives it one `Power@occupantK` for each of its places, K from one to its capacity,
each enabled while at least K soldiers are aboard and the plant's own power is on (D-084). A
spy's sabotage stops theirs with the plant's, and `ScalePowerWithHealth`, which the reactor
inherits, lowers theirs as damage lowers the plant's.

The owner's deploy order puts the occupants out through `Cargo`'s unload order; a sale puts them
out alive; a death kills them with the reactor, by its killer; and a new owner gets them with
the reactor and their power (D-085). An ally's soldier boards like any other, stays the ally's
aboard and powers the reactor's owner. An engineer boards only by a script's order, since every
click of its owner's engineer on a building of its side is a repair order. A held occupant whose
controller dies goes back to its creator inside the reactor, as M4a's rule for transports has
it, and its power stays the reactor owner's meanwhile. The reactor has no `InitialUnits` and
never transforms, so the one token that the engine grants for passengers aboard at creation
can't arise. It has no `AttackGarrisoned`, so its occupants hold their fire.

Its body, build-up and three animations come from the art rules
(`tools/import/art_sequences.toml`) in place of the plant's lights, through new building rows,
and the importer sizes it from the foundation its images are placed over (D-088). A temporal
beam's hold disables its `Cargo` by a row in `mods/yr/rules/frozen.yaml`, as the freeze lint
asks (D-052); pips show its occupants; and its description speaks of the soldiers it takes in.

`yuri-reactor` checks it in eleven cases: `power-follows-occupants`, three engineers boarding one
at a time, each adding its power; `full-refuses-one-more`; `unload-order`; `sale-ejects-alive`;
`death-kills-occupants`; `capture-moves-occupants`; `ally-soldier-enters`;
`outage-stops-occupants`; `damage-scales-occupants`; `occupants-hold-fire`, which first checks
that the reactor has no attack through which its occupants could fire; and
`held-occupant-freed`. The map's reactor has its own power, health and three places, and the
passengers their own weights, so each case checks exact sums of power whatever the import gives;
the map offers the sale every second until one goes through, since a sale offered during the
build-up, whose length the import gives, does nothing.

### The cloning vats

The cloning vats (`naclon`) copy what a barracks trains: when a producer of the vats' owner that
isn't a vats makes a soldier, every vats of that owner makes one more at a free exit.

Upstream's actor and trait stay as they are. The vats become a Yuri building, with their
prerequisites written after D-080's pattern, and leave initiates when destroyed.
Upstream's vats also take a soldier that walks into them for cash, which ours keep until M5
compares the vats with his rules. Their size and images stay upstream's. What a player of
another side may build from them once it captures them is M5's, with the side's stolen
technology.

`yuri-vats` checks them in seven cases: `barracks-soldier-copied`; `two-vats-two-copies`, two
copies and none of a copy; `vehicle-not-copied`; `low-power-still-copies`, since the trait has no
condition; `other-owner-barracks`; `captured-vats-copies-for-captor`; and
`blocked-exits-copy-nothing`, vats walled in on every side copying nothing, then or once the
walls are gone, and copying the next initiate. Each case clears the units it trained before
passing, so no count includes a unit already destroyed. The map gives the vats a size of its own,
which the walls of the last case are laid around.

### The crews

Every Yuri building but the naval yard and the wall now gives up soldiers when it is sold, and
the ones that leave survivors do when they are destroyed (D-086).

`^Building` gets a third `SpawnActorsOnSell` block, `@yuri`, for the Yuri country, whose
soldiers are the initiate and which budgets as the other two do; the two yards' Yuri blocks add
a Yuri engineer to their lists, as M3's Soviet blocks add a Soviet one. The naval yards give
none, as upstream's don't, and the wall's kind, upstream's `^Wall`, has no sale block. Each Yuri
building that leaves survivors leaves as many initiates as the Soviet building of its role: the
yard, barracks, factory, tech centre, reactor and vats their counterparts' numbers, the yard's
engineer a Yuri engineer; the slave miner's deployed form the refinery's, the grinder the
service depot's and the dominator the two superweapons'. The naval yard, the psychic tower and
the wall leave none. A list a building inherits keeps its counterpart's kinds of damage, and a
new one names the same kinds, since one that names none spawns on any death.

The block that serves is fixed when the building is made, by its owner then, so a building a
Yuri player captures gives its builder's crew. `yuri-infantry` checks the crews in three cases,
each counting every soldier type a crew could hold, so a crew of the wrong side's soldiers fails
as surely as a missing one: `crew-on-sale` sells a Yuri barracks, which leaves an initiate, the
Yuri, Allied and Soviet yards made for the Yuri player, each of which leaves its Yuri engineer
alone, and the three sides' naval yards and a Yuri wall, which leave no one; `crew-on-death`
destroys every Yuri building in turn, each leaving exactly the survivors our rules list, and the
naval yard, the psychic tower and the wall none; and `captured-building-crew` sells a Soviet
barracks taken from Enemy, which leaves a conscript. A sale spends a share of the building's
cost on soldiers of its list, picked at random among those it can still pay for, so the map
gives the costs values of its own, each share paying for one soldier of the kind its case
expects and no other; the naval yards' and the wall's would each pay for an initiate, so that
only their rules keep their sales empty. The buildings the cases sell are the map's own, since a
building a script creates can't be sold during its build-up.

### The importer

The `[[occupant_power]]` rows in `tools/import/ini_mapping.toml`, read by
`tools/import/rules_from_ini.py`, give a carrier its power for each soldier aboard (D-084). For
each section of the row's lists whose amount key is positive, and whose actor's resolved rules
have a `Cargo` with a `LoadedCondition` and a `Power` of its own, the row sets `Cargo.MaxWeight`
from the count key and writes `Power@occupant1` to `Power@occupantN`, N the count, each with the
amount as its `Amount` and, as its `RequiresCondition`, the actor's power condition if it has
one, together with the loaded condition at K or more. A section without both keys gets nothing,
quietly; a key that isn't a whole number, or is below one, is reported once and leaves both,
since room without power would be half a reactor. The row's trait must name an instance,
`Trait@name`, as the overload row's must: the import numbers its copies, and a bare trait name
numbered is no trait the engine knows. The command line reports how many carriers it powered,
after the other counts. Its tests are in `tests/tools/test_rules_from_ini_occupant_power.py`.
The reactor map keeps the importer's conditions on its places and gives them amounts of its own,
so its cases check the conditions that the row writes.

The footprint step sized a building from its art's foundation only when its rules left it one
cell. The sequence import places a listed building's images over its art's foundation (D-041),
so a Yuri building, which inherits a Soviet building's size, was drawn over one foundation and
stood on another, though D-083 and the buildings' comments said the importer gave it its own.
The step now reads the art list and gives each listed building the size of the art section the
list names, whatever size its rules give it (D-088); a listed name that no building matches, and
a listed actor that is no building, are reported. Eleven new tests cover it, and three mutants
of the step, one that ignores the list, one that reads the building's own image section and one
that skips a one-cell art, each fail some of them.

### The carriers' pips

`^CargoPips` holds upstream's block that shows a carrier's passengers as pips, once. The battle
fortress and the battle bunker each repeated it, and the bio reactor would have been a third;
both inherit the template now and look as before (commit `68cc6fb`). No map case checks it.

## Verification

**The maps.** Each case checks one row's behaviour or one edge case of the design note:

- `yuri-reactor` (11 cases): three engineers boarding one at a time, each adding its power; a
  fourth refused by the full reactor; the owner's order putting the occupants out and the power
  falling back to the plant's; a sale putting them out alive; a death killing them with
  it; a capture moving them and their power to the captor; an ally's soldier
  boarding, staying the ally's and powering the reactor's owner; a spy's outage stopping their
  power with the plant's; damage lowering it; two initiates aboard holding their fire on an
  enemy beside it; and a held occupant going back to its creator inside once its controller
  dies, its power staying;
- `yuri-vats` (7): a barracks' initiate copied; two vats making two copies and none of a copy;
  a tank not copied; low power not stopping the copies; another player's barracks not copied;
  captured vats copying for the captor; and vats walled in on every side copying nothing, then
  or once the walls are gone, and copying the next initiate;
- `yuri-infantry` (10): the initiate firing in the open, from a bunker and from a battle
  fortress, at each of its two ranks, each case's target hurt only by the one weapon it checks;
  both dogs refused until Tester takes a barracks, and then only that side's dog trained; a sold
  Yuri barracks leaving an initiate, each sold yard, Yuri, Allied or Soviet, its Yuri engineer
  alone, and each sold naval yard, of any side, and a sold Yuri wall no one; every Yuri
  building, destroyed, leaving exactly its crew, and the naval yard, the psychic tower and the
  wall none; and a captured Soviet barracks, sold, leaving a conscript.

**Breaks.** Each break appends rules to a copy of a map for one run, and the case it names must
fail with a reason of its own, not as a case that never ran. All 46 were caught, on the final
code and the import made with it: 10 for `yuri-reactor`, 5 for `yuri-vats` and 31 for
`yuri-infantry`. Among them are a full reactor that takes a fourth soldier, one whose sale
takes its occupants with it or whose death puts them out, an outage that leaves their power on,
occupants that fire from inside, a tank that the vats copy, vats that low power stops or that
have an exit beyond any wall, each of the initiate's weapons given to another place or rank,
each dog trained without its side's barracks, and a crew given to, or taken from, each Yuri
building whose rules the cases check. Three cases have no break, since only the engine's code
decides them ("Known gaps").

**Checks.** At `e82329e`, the last commit before this report:

- `make check` (StyleCop and the analyzers, warnings as errors): no warnings;
- `make test` with the real import, and with the placeholder import that CI uses: both pass;
- the C# unit tests: the mod's 408 NUnit tests and the Metal renderer's 125, and its 223 Swift
  tests, all passing;
- `pytest`: 2,314 passed and 1 skipped in a checkout cleaned of every ignored file, as CI has it;
  2,324 and 1 with the real import. Line coverage is 99% on `tools/` (6,927 statements, 23
  missed) and on `tools/import/` (3,550, 8 missed); `rules_from_ini.py` misses one of its 1,074
  statements;
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warnings in 47 files;
- no shell script changed, so `shellcheck` had nothing new to read.

**Every commit.** Each of the 44 commits before this report was checked out in a scratch copy
with CI's placeholder import, built with warnings as errors, and passed the YAML checks of both
mods, the interface checks and the check for game data, `luacheck` where its Lua changed, and
`ruff` and `pytest` where its Python changed; the branch changes no C#. `mypy` fails at five, from
`c777e3d` to `42a02d6`. `pytest` passes at every commit in a checkout cleaned of every ignored
file, as CI's Python job runs it. CI's own `make test`, which lints the rules without the
import, fails at the 21 commits from `1adc5ae` to `a10f0c6`. Both faults are fixed on the branch
("Independent review"); the commits were pushed by then, and rewriting published history is ruled
out, so the merge brings them to `main` with their fixes.

**CI.** The steps of CI's mod job passed here first, on the placeholder import, in a checkout of
`e82329e`: the code style, the packaging and script checks and `make test`. CI itself runs on the
pull request, which merges only once it is green.

**Every map.** On the final code and the import made with it, every self-checking test map of
every milestone was played: 38 maps and 352 cases, every one passing, the skirmish's bots among
them, which played twenty minutes without an exception. The runner refused `countries` once,
since the game before it was still closing, and it passed when played again.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal, on the final code and the import made with it. They hold the original
game's art, so they stay in `build/screens/m4d/` and are never committed. Each capture looks where
its map looks:

- `m4d/reactor/tick-100.png`: three engineers walking to the bio reactor, which they board one
  at a time (`power-follows-occupants`); `tick-850.png`: the reactor in Enemy's red, taken with
  its two occupants by Enemy's engineer (`capture-moves-occupants`);
- `m4d/vats/tick-100.png`: an initiate that the barracks has trained and its copy beside the
  cloning vats (`barracks-soldier-copied`); `tick-500.png`: one initiate trained with two vats
  standing, and a copy beside each (`two-vats-two-copies`); `tick-1400.png`: the second vats in
  Enemy's red, taken by Enemy's engineer, with its copy of Enemy's conscript beside it
  (`captured-vats-copies-for-captor`);
- `m4d/infantry/tick-200.png`: a bunker in Tester's colour, an initiate aboard, with an Enemy
  conscript beside it (`initiate-fires-from-garrison`), and `tick-300.png`: a bunker's conscript
  in flames from an initiate's blast; `tick-700.png`: the Allied barracks in Tester's colour
  once Tester has taken it (`dogs-from-captured-barracks`).

## Independent review

The `code-reviewer` subagent read the branch's diff against `main` with fresh context, as
CLAUDE.md asks, at `52528fb`. Its first round made nine findings, one of them blocking. I
checked each against the code and the engine before fixing it, and each held:

1. **Blocking: the initiate fired the conscript's carbine from a battle fortress.** The fortress
   fires its passengers' open-topped armaments, and the initiate inherited the conscript's,
   which name the carbine: from inside, an initiate fired the carbine's numbers, sounds and
   kind of death, and set nothing alight. `open-topped.yaml` now names the initiate's psychic
   weapon in them, and `initiate-fires-from-fortress` checks it (`5bac0f5`).
2. **The initiate's cases couldn't tell its weapons from the conscript's:** each passed once the
   conscript lost any health, so an initiate firing the carbine would have passed both. The
   infantry map now makes the carbine harmless and pins each of the initiate's four weapons by
   its own name, since the import writes every weapon's values and a pin on a parent doesn't
   reach its children (`5bac0f5`). Breaks that give the initiate the carbine in the open and in a
   garrison show both cases catching it.
3. **The Yuri buildings' sizes weren't the import's,** though D-083 and their comments said so:
   the importer sized only the buildings that their rules left one cell, while a Yuri building
   that inherits a Soviet building's size has its images placed over its own art's foundation.
   D-088 sizes each building drawn from its art from that foundation (`c777e3d`). The vats keep
   upstream's size and images, as their comments now say, and the vats map's pin of their size
   gives the reason that holds: the walls of its last case are laid around it.
4. **No case checked the Yuri yard's engineer:** a sale picks its soldiers at random among those
   it can still pay for, so `crew-on-sale` could ask only for an engineer or an initiate, and no
   case destroyed a yard. The map's costs now let the yard's share pay for its engineer and for
   no initiate, and `yard-crew-on-death`, which the second round's fixes folded into
   `crew-on-death`, destroys a yard and counts its engineer and initiates (`87587ce`); two breaks
   that leave the engineer out show each case catching it.
5. **`sale-ejects-alive` waited a fixed three seconds** for the reactor's build-up, whose length
   the import gives; it now offers the sale every second until it takes (`4893524`).
6. **The initiate showed the conscript's description, and the reactor the Tesla reactor's,**
   which says nothing of the soldiers it takes in; each now has its own (`b58bab4`).
7. **Two of upstream's behaviours went unrecorded:** the vats turn a soldier who walks into them
   into cash, and an initiate aboard an IFV leaves the IFV its own weapon. Both are in the note
   and in "Known gaps" now, for M5 (`a10f0c6`).
8. **The note and a map said what wasn't so:** the import's report of heavy soldiers names only
   those that occupy buildings; the dogs' prerequisites are written by hand rather than after
   D-080's pattern for side-only infantry; and the infantry map gave the initiate a passenger
   override that a script's boarding ignores, which is gone (`5bac0f5`, `a10f0c6`). STATUS.md was
   stale; this report's commit brings it up to date.
9. **Nits:** `held-occupant-freed` read the reactor's first passenger without checking that
   there was one (`986acf3`); a numbered trait named without `@` would have written traits the
   engine doesn't know, and both rows that number one now refuse it (`5e4554d`); and the occupant
   tests' file takes the importer's topic name (`03853e8`).

Its second round, at `a10f0c6`, made one blocking finding and seven others, and each held; item 7
groups the last two, on the docs and on small points:

1. **Blocking: `mypy --strict` failed** on the importer's tests, which named `SequenceImportError`
   through `rules_from_ini`, a module that imports it without exporting it. It failed at five
   commits, `c777e3d` to `42a02d6`, since the checks run before each commit ran no Python then.
   Both now name it through `sequences_from_art` (`08bc239`), and the shared commit script now
   runs ruff and mypy whenever Python is staged, and refuses a commit that fails them.
2. **The command line's `--art-list` was untested:** a `main` that dropped the list passed every
   test. Each test that runs `main` now gives it an art list of its own, rather than the
   committed one that milestones edit, and four tests show that `main` sizes a listed building
   from the section the list names and refuses a list it can't read or find; a `main` that drops
   the list fails three of them (`f3863fd`).
3. **The initiate's elite armaments were untested,** and an armament that named another of its
   own four weapons would have passed: each firing case now runs at both ranks, and each target
   wears an armor of the test's own that only the weapon its case checks harms (`ab267bb`).
4. **The importer note's "Building sizes" said what D-088 replaced;** it now gives both paths and
   the two rules below (`161632f`).
5. **D-088 closed a factory's door:** it wrote a solid footprint even over a building whose rules
   gave it its art's size already, passable cells and all. Such a building now keeps its rules'
   footprint, and any building keeps its size, and the import says so, where a new one would
   cover one of its exits (`161632f`).
6. **Three survivor lists had a case, and the Allied and Soviet yards' Yuri blocks none:**
   `crew-on-death` now destroys every Yuri building in turn and counts every soldier type a crew
   could hold, and `crew-on-sale` sells an Allied and a Soviet yard made for the Yuri player as
   well (`ada2963`).
7. **Docs and nits:** FEATURES.md's initiate row said done where its voice and its blast's sound
   wait for M5 (`a79d8bc`); a comment said "below" for "beside" (`ab267bb`); `drawn_from_art`
   shadowed its own result (`08bc239`); and STATUS.md lacked D-087, D-088 and the deferrals to
   M5, which the commit of this report adds.

CI's own `make test`, which lints the rules without the import, had failed from the reactor's
commit, `1adc5ae`, to `a10f0c6`: the reactor's cargo grants `reactor-occupants`, which only the
imported power traits read. Every check run with the import passed, and the reviewer runs
neither; a run of CI's own targets at the tip found it. `42a02d6` gives the power trait of the
reactor's first place its condition in our rules, without an amount, and CI's targets now pass
without the import.

Its third round, at `a79d8bc`, approved the branch with nothing blocking. It found six small
gaps and made two notes, and each gap held:

1. **The naval yards' sale had no case.** Our Allied and Soviet naval yards drop the Yuri side's
   sale block, as upstream's drop every side's, and the Yuri one inherits the Soviet one's, but
   deleting either removal passed every case. `crew-on-sale` now also sells the three naval
   yards made for the Yuri player, each at a test cost whose share would pay for an initiate, so
   only their rules keep those sales empty; the note and D-086 say so (`556ee99`).
2. **importers.md still said a building that gives its own size keeps it,** which D-088 leaves
   true only of unlisted buildings and of listed ones whose rules give the art's size already
   (`5e85358`).
3. **No test held the import to a place our rules name.** Since `42a02d6` our rules give the
   reactor's first place its condition and no amount, and an importer that skipped the places
   our rules name would have left the first occupant worth nothing and passed every test. A case
   now gives its carrier that place, and a mutant importer that skips it fails that case alone
   (`ee78b13`).
4. **Two docstrings gave a wrong reason** for leaving an exit without a cell out of the guard:
   such an exit has the footprint's top-left cell, which every size covers, and serves aircraft,
   for which production checks no exit's cell. One sentence didn't parse (`f657e8e`).
5. **`crew-on-death` left out the Yuri wall,** whose kind leaves no survivors; it now destroys
   the wall too (`556ee99`).
6. **The note's interfaces left out the reactor's hand-written first place** (`5e85358`).

Its two notes: the commits from `c777e3d` to `42a02d6` fail `mypy --strict`, and those from
`1adc5ae` to `a10f0c6` fail CI's `make test`, as above; fixing forward keeps published history,
and the merge commit brings them to `main` with their fixes ("Pull requests"). And the break
runner's copy of the map it breaks lay untracked in the worktree while the runner ran; no commit
holds it. Four new breaks, I27 to I30, show `crew-on-sale` catching a crew from each naval yard
and `crew-on-death` one from the wall.

Its fourth round, at `556ee99`, approved again with nothing blocking. It made three smaller
findings and a note, and each finding held:

1. **The note said a sold wall leaves no crew, and no case checked it.** `crew-on-sale` now also
   sells a Yuri wall at a test cost whose share would pay for an initiate, so only its kind,
   upstream's `^Wall`, which has no sale block, keeps the sale empty; the note's edge table and
   D-086 name it with the naval yards (`2146d92`), and break I31 shows the case catching a crew
   from it.
2. **The note promised a yard's sale its engineer.** A sale draws each soldier at random from the
   entries the rest of its share can still pay for, and a yard's list holds its engineer once
   among initiates, so a sale whose share pays for more than one soldier may leave none. The
   note now says any engineer a yard leaves is a Yuri one, which is what `crew-on-sale` checks:
   at the test's costs the engineer is the one soldier a yard's share can pay for (`35a9701`).
3. **A docstring said production checks an exit's cell only for units on the ground;** it checks
   every unit with `Mobile`, ships among them. The reason for leaving an exit without a cell
   out of the guard still holds, since such exits serve aircraft (`4587333`).

Its note: `556ee99`'s message says D-086 names the wall with the naval yards, which it did only
from `2146d92`.

The fourth round's summary:

> Every round-3 fix is right and complete. The naval-yard and wall cases can fail; I checked the
> pricing, the absence of `CustomSellValue`, the health and build-up, and the inheritance. The new
> importer test fails under its mutant and passes otherwise, and every Python and Lua check is
> clean. Nothing blocks the PR. The biggest remaining risk is in the docs: the note claims a wall
> sells with no crew but has no case for it, and its edge rows promise a Yuri engineer from a yard
> sale that the engine only sometimes gives. Both are cheap to fix before the report: one more map
> actor and sale entry, and two reworded rows.

Both are fixed, as above. The three commits that fix its findings were checked as every commit
was, and the new sale by its own break, rather than by a fifth round.

### The pull request's review

On 18 and 19 December 2026 every pull request of the stack was read once more, each by a fresh
reviewer, all at the same time. This one's asked for changes. The branch was pushed by then, and
pushed commits are never rewritten, so the answers to all of those reviews go up as pull requests
of their own, on top of the stack.

| # | Finding | Answer |
|---|---------|--------|
| 1 | The initiate's blast kills a soldier by fire, and the dogs had no animation for that death: a dog just vanished | A dog that burns dies by its first death animation, as upstream's other animals do. A new lint, `CheckDeathReactions`, refuses a soldier that shows nothing for the damage types that some weapon of the mod kills with. It found one more: whoever a lightning storm killed just vanished, and dies of electricity now |
| 2 | A building that an initiate burns down frees no crew, since upstream's buildings free one only after an explosion or a bullet | Left to M5c, which settles for every weapon at once which deaths free a crew ([m5-skirmish.md](../design/m5-skirmish.md)) |
| 3 | `yuri-only` claims to check all that the side builds and left five types out, and `yuri-base`'s head said that each building is built | The list is whole; the head names what the map builds |
| 4 | This report and the note said that no case depends on the import, and that a case shows who killed the reactor's occupants | Corrected: `yuri-reactor` needs two conditions that the import writes, and its case shows only that the occupants die |
| 5 | The note on mind control still had the dominator's survivors to do | Corrected |

## Delegation

Forty-four tasks went to the local models for M4d, 1070, 1071, 1079 to 1082 and 1084 to 1121,
on the runner at the highest effort each model offers:

- Qwen4 35B-A3B with a 131K context on the first MacBook Pro, this one: 12;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 21;
- Gemma 4 26B with 8K on the Mac mini: 11.

Six of them, five studies (1070, 1071, 1079 to 1081) and a first draft of the note's account of
upstream (1082), ran during M4c's last checks, as M4c's report says.

What they did:

- **Studies of the engine, 4.** The reactor from `Cargo` and `Power` (1070): its approach was
  right, a power trait for each step of occupants switched on by their number, but it took
  `Cargo`'s types for a map and keyed the passengers' conditions by the wrong name; its points
  that a death kills the occupants by default and that a new owner takes them and their power
  held. The vats (1071): shallow, and wrong about two vats, which each copy. How passengers leave
  a building (1084) and who may board one (1085): both held against the engine's code, and the
  note's edge cases rest on them.
- **Test design, 5.** The reactor's cases (1079): a usable skeleton of twelve, which I fixed
  before use. The vats' (1081): ten cases, none of whose ten breaks held, since four changed the
  engine's code rather than rules and three broke the first case before their own; I have
  specified since that a break is a change of rules alone. Crews from the importer (1080):
  two of its points held, and its row waits for M5's rules diff (D-086). The vats map's cases and
  breaks (1087): rejected, and I designed them myself. The reactor map's (1088): mostly rejected,
  since three breaks failed earlier cases, one case put a building under mind control and one
  relied on which order a click gives.
- **Writing, 18.** The note's account of upstream (1082), faithful to its facts and edited for
  form; the note's first draft (1086), which I rewrote around its outline and case names; its
  proofread (1089), six of whose eight points I used; a proofread of its two halves after the
  first review (1101, 1102), none of whose four points held, though two sentences read more
  plainly for them; and this report's first draft (1098), used with nine fixes, among them a
  wrong claim that no case checks the importer row, the engine-only cases miscounted, a
  prerequisite relation stated, a gap that belongs to M4c and M4e's scope. After the second
  review, six proofreads of this report's parts (1106 to 1110, 1115), twelve of whose
  thirty-nine points I used; the others found no error. After the third, a proofread of its
  part of this report (1116), two of whose eight points I used, and one of the docs the third
  and fourth reviews changed: the Mac mini (1117) and then the second MacBook Pro (1118) each
  reasoned until the runner made it answer, and then had no room left in its 8K window for the
  answer, so it went to this one (1119), where it waited behind two other sessions' long
  tasks until I stopped it and split it in halves small enough for the 8K models (1120,
  1121). Of their nine points one held, a "their" in importers.md that could be read the
  wrong way (`46d709c`); the others took a term of the docs or a list that leaves out its
  repeated verb for an error.
- **Drafts, 12.** The importer row (1090), which I restructured around a helper that reads the
  keys; the reactor map's script (1091), edited in many places; the vats' and the infantry map's,
  first on the second MacBook Pro and the Mac mini (1092, 1093), both rejected for calls the
  scripting API lacks and cases that ended before their checks, then on this one with a list of
  those pitfalls (1094, 1095), both edited; and, after the independent review, the infantry map's
  new cases (1103), two comments reworded, and D-088's tests (1104), six of whose eleven I
  corrected. After the second review: tests of the importer's `--art-list` (1111), rewritten for
  tabs, a setup repeated in each test and a check of error text the error never holds, its four
  cases kept; the firing cases at both ranks (1112), two comments and the rank's name edited;
  and the crew tables (1114), edited for its failure text, two stale comments, a repeated lint
  line, a sold building's type read after the sale and a cleanup that missed two soldier types.
  1114 was a copy of 1113, which I stopped after the second MacBook Pro's memory guard had
  refused its prompt for twenty minutes.
- **Checks, 5.** A bug hunt in the three maps' scripts (1096): of its seven findings three were
  real, a case with no positive control, a stale comment and an attack ordered before its target
  was in the world, and four were not. A review of the branch (1097): of its twelve findings one
  held, that a test should check the exact list of what the import keeps, which a mutant then
  showed the test catching; the other eleven misread the code. And the parallel sessions' rules
  (1099, 1100), eight of whose twenty-five points I used. And a check of this report's facts
  against the branch (1105): of its points two held, both contradictions between parts of the
  report, and both are fixed.

**In commits: 13 tasks**, each named by a `Delegated-To` trailer: 8 edited, 3 rewritten (the
note's first draft, whose outline and case names I kept, D-088's tests, whose eleven cases I
kept, and the `--art-list` tests, whose four I kept) and 2 rejected (the vats' and the infantry
map's first scripts, whose second rounds, 1094 and 1095, are the ones edited). By machine: the
first MacBook Pro's 6, all edited but the note; the second MacBook Pro's 4, the rejected vats
script, the infantry map's new cases, D-088's tests and the firing cases at both ranks; the Mac
mini's 3, the rejected infantry script, the `--art-list` tests and the crew tables. The
studies, test designs, checks and proofreads went into the note, the maps' cases and this report
rather than into code, so no trailer names them.

**Share of lines.** About 655 of the 2,950 changed lines of code and tests (22%) started as
local-model drafts and survive in the files, counting each line a file adds that matches its
draft's lines in order, blank and closing lines left out. The three maps' scripts keep a large
part of what their drafts gave (253 of the reactor's 561 added lines, 160 of the vats' 357 and
185 of the infantry map's 455, whose crew cases the second review's fixes rebuilt around a new
draft); `rules_from_ini.py` 26 of its 252, the occupant power row's core, the rest being D-088
and the reviews' fixes, which I wrote; and `test_rules_from_ini.py` 31 of its 303, since I
rewrote each delegated test while keeping its case. That is far short of the 70% target. The
YAML, 691 lines, and the TOML, 63, I wrote myself: the rules' prerequisites and weapons follow
private checks against Wenbo's rules, and each value a test map pins follows a private check that it
isn't his, and neither check can go to a local model with his files kept out of its context.
And both reviews' fixes came at the end of the part, where I wrote the importer's and the rules'
changes as I verified each finding, and delegated the new cases.

**Failure patterns**, most frequent first:

1. **Breaks that can't single out their case:** a break that fails an earlier case first, or
   that changes the engine's code rather than rules (1081, 1087, 1088); M4c's lesson, which the
   specs had stated, held only for the Qwen models once each spec said why.
2. **The scripting API misread:** calls it lacks, fields set on players, `LoadPassenger` called
   the wrong way round, an actor created out of the world and then added (1092, 1093), and an
   attack ordered before its target was in the world (1095), and a sold building's type read
   after its sale (1114).
3. **Checks that can't fail, or can't pass:** waits on a condition already true, cases that
   report before their checks run (1091 to 1093), tests whose fixtures could not show what they
   asserted (1104), and a check of error text the error never holds (1111).
4. **Points that take a fact outside the context for a wrong one:** eleven of the review's
   twelve findings (1097), all four of the note's proofread points (1101, 1102) and most of
   those of the rules check (1099, 1100).
5. **Lines past the width asked:** the note's drafts at 110 and 120 columns against the 92 asked
   (1082, 1086).
6. **Windows too small for the task:** a proofread of five excerpts that both 8K models
   reasoned over until no room was left for their answers (1117, 1118).

## Known gaps

- **The dogs' voice and sounds** are their parents', the Soviet and Allied dogs', until M5 maps
  the original's, so both dog rows stand partial in FEATURES.md.
- **What happens to the reactor's occupants on its death** is upstream's default: they die with
  it, by its killer. The wiki says nothing of the original's (open question 1), and M5's
  faithfulness pass compares the reactor with the original's and changes `EjectOnDeath` if the
  original saves them (D-085).
- **Whether the original's occupant power falls as the reactor is damaged** is open (question
  2); ours does, with the plant's own.
- **Who may board:** ours takes an ally's soldier, and an engineer only by script; whether the
  original allows either is open question 3.
- **Whether the vats copy every soldier,** its heroes among them, is open question 4; ours
  copies every soldier.
- **The crews' numbers and who gets them** are upstream's, for all three sides (D-086). An
  importer row that counts each building's crews from his files is the faithful end state, but
  it would change every Allied and Soviet building too, which belongs with M5's rules diff.
- **Two of upstream's behaviours stay until M5 compares them with his rules:** the vats take a
  soldier that walks into them for cash, and an initiate aboard an IFV leaves the IFV its own
  weapon, as does every soldier whom the IFV's passenger conditions don't name.
- **Four of the reactor's edges have no map case,** besides the two above. A vehicle ordered
  into the reactor stays outside, but only a player's order checks a passenger's cargo type; a
  script gives no orders, so its boarding checks room alone, and the case that tried it was
  dropped after its first run. An engineer clicked onto the reactor repairs it or shows a
  blocked cursor and never boards, for the same reason. A temporal beam's hold on the reactor is
  left to the freeze lint (D-052). And a reactor created with occupants can't arise, since it
  has no `InitialUnits` and never transforms.
- **Three cases are decided by the engine's code alone,** so no change to the rules can make
  them fail: the vats' `two-vats-two-copies` and `other-owner-barracks`, and the reactor's
  `ally-soldier-enters`.
- **Fields sized for a parent:** D-088 gives the buildings drawn from their art their art's
  size, but what else a Yuri building inherits for its parent's size, such as the Yuri
  barracks' exits, stays the parent's until M5 compares them (D-083).
- **`yuri-base` waits a fixed three seconds** before it packs the Yuri yard up, for the yard's
  build-up, whose length the import gives: the dependence that `sale-ejects-alive` had until the
  review. It passes with today's import; M4d leaves M4c's map as it is.
- **Stolen technology** is still M5's: what a player of another side may build from captured
  Yuri buildings, and `yuri.tech.infiltrated`, which M4c granted with no type asking for it.

## What waits on you

Nothing for M4d. M6 stops for you to pick an upscaler before its batch, as PLAN.md asks.

## Pull requests

M4d goes up as one PR, within the 3,000 lines at which CLAUDE.md splits one. The counts are
changed lines, added plus removed, from `git diff --numstat`; the test maps' generated `map.bin`
files are left out.

| Branch → base | Commits | Code, tests, test maps and rules | Docs |
|---------------|---------|----------------------------------|------|
| `m4d-yuri-infantry` → `main` | 45, `212b1b6` to this report's | 2,950: Lua 1,373, YAML 691, Python tests 533, Python 278, TOML 63, Fluent 12 | 462, and this report |

It merges with a merge commit, so the commits whose faults the reviews found reach `main` with
their fixes ("Every commit"). M5a's PR, #39, is stacked on this branch and follows it. `make
import` must run after the merge, since the importer's rows and the buildings' sizes changed.

## Next: M4e to M6 (D-087)

M4c stacked each part of M4 on the one before, and CLAUDE.md builds one milestone at a time in
PLAN.md's order. D-087 changes both for what is left: M4e, M4f, M4g, M5 and M6 are built at the
same time, so that the local models never stand idle.

Each of the five runs in a Claude Code session of its own, on a branch from M4d's tip with
D-087, in a worktree under the main checkout's git-ignored `build/worktrees/`, while M4d
finishes in the session that started them. One Mac plays every game and runs every build, so
one lock lets a single game or .NET build run at a time across the sessions. Each branch takes
blocks of numbers: decisions M4d up to D-089, M4e D-090–D-099, M4f D-100–D-119, M4g D-120–D-129,
M5 D-130–D-159 and M6 D-160–D-189; engine patches M4d 0017–0019, M4e 0020–0029, M4f 0030–0039,
M4g 0040–0049, M5 0050–0059 and M6 0060–0069; delegation tasks M4e 2000–2999 through to M6
6000–6999. A block's unused numbers stay gaps.

Since the pause of 16 to 18 December one session finishes them all, in the same worktrees and
with a reviewer of its own for each.

M4d merges first. After it, each branch merges `main` into itself rather than rebasing, passes
its checks and CI against that `main`, and merges. A branch may meet conflicts in the files
every part touches — STATUS, FEATURES, DECISIONS, the importer's mapping and art rows and the
AI's lists — and the branch that merges later resolves them in its merge of `main`.

What each takes: M4e genetic mutation, the brute's melee and the psychic reveal, with the side's
radar; M4f the Gattling's spin-up on the tank and the defence, the tractor beam, the tank bunker
and the submarine with its missile, and ships' repair at the Yuri naval yard; M4g berserk gas,
the virus cloud and the disc's drain, after which the country joins `Random` once the side can
play a whole game (D-081). M5 completes the skirmish and builds the faithfulness harness that
compares our rules with his files, among them the Yuri side's prerequisites, crews, sounds and
the reactor's occupants; its work for the Yuri side, its AI and the four-player game with every
side waits for M4's parts. M6 builds the HD art pipeline and stops for you to pick an upscaler
before its batch.

M4's acceptance is checked once its last part is on `main`.
