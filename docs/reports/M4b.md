# M4b — the Yuri side, part b (the economy): report

**Branches:** `m4b-1-grinder` (part 1, on `main`), `m4b-2-slave-miner` (part 2, on part 1),
`m4b-3-slave-miner-maps` (part 3, on part 2) and `m4b-economy` (part 4, on part 3), four
stacked PRs · **Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-15

## Summary

M4b is the second of M4's seven parts, as M3c's report planned them: the economy, designed in
`docs/design/grinder.md` and `docs/design/slave-miner.md`. It brings in the Yuri side's two
ways of making money:

- **the grinder** (`YAGRND`), a building that its owner's infantry and ground vehicles can be
  ordered into, each one removed and turned into money: a unit's own grinding value when its
  rules give one, and otherwise its cost under the multipliers in force, of which a human
  player gets the share that the rules set and a computer player the whole;
- **the slave miner** (`SMIN`), a vehicle that gathers nothing itself. Its slaves (`SLAV`),
  which it makes, replaces and carries, go out to the ore near it, gather it and bring it
  back. It deploys into a refinery that keeps them (`YAREFN`), undeploys to move on and seeks
  ore by itself; its slaves go free when it dies or is sold, and change hands with it.

The code of ours:

- the grinder: `Grindable` on the units that can go in, `Grinder` on the building, the `Grind`
  activity, the money in `GrinderPayment`, and `WithAcceptDeliveredCashOverlay`, which plays
  the grinding over the building and hides its active animation meanwhile (D-065 to D-069);
- the slave miner: `SlaveMinerParent` and `SlaveChild` on upstream's spawner classes, the dock
  `SlaveDock`, the activities `SlaveHarvest` and `ReturnToSlaveMiner`, the seeking rules
  `SlaveMinerSeeking` and `SlaveMinerStockTaking`, the search `SlaveMinerOre`,
  `SlaveMinerDeploySite`, which judges where the deployed form would stay or its slaves would
  gather, and the slave's body `WithSlaveBody`, which shovels and carries (D-070 to D-074);
- engine patch 0014, which lets the engine's `Refinery` stand on an actor without a sprite
  body, so that both forms of the miner take the ore with it (D-070), and engine patch 0015,
  which makes a harvester's claim on the cell it goes to harvest hold again, as it hasn't
  upstream since July 2024 (D-075);
- five Lua properties, through which the maps order a unit into a grinder, read the order that
  a player's click would give, see a miner's slaves and a slave's miner, and ask whether a unit
  takes an order; and the lint `CheckFrozenActors`, which finds a trait that a chrono beam's
  hold should stop but that doesn't name its condition, and now knows the new traits, so that
  the hold stops the grinder, the miner and its dock.

The importer writes what makes each of them the original's, from Wenbo's rules and art: the
grinder's share and each unit's own value, the miner's slaves and their delays, the ranges and
the delay of its seeking, a harvester's load, and the slave's shovel and carry animations.
Three new tools lay out the test maps: `tools/testmaps/map_cells.py` reads and writes a map's
cells, `ore_map.py` lays ore on them, and `flood_map.py` lays water.

Five new self-checking maps play 63 cases: `grinder` 7 and `grinder-orders` 10 for the grinder,
and `slave-miner` 15, `slave-miner-hands` 11 and `slave-miner-seek` 20 for the slave miner.
Each case but one was shown to fail when what it checks is broken: 83 breaks, every one
caught ("Verification"), where the seven bugs that writing and first playing the slave miner's
maps turned up are listed too. The first independent review asked for changes, four of them
blocking, and testing the fixes turned up three more bugs. A second asked for two more fixes,
both blocking: a miner could still go back and forth for good between two small patches of ore,
and one put into a grinder took its slaves with it. Each finding is fixed or answered
("Independent review"). A third review approved, with four smaller points; a fourth found that
two of the earlier fixes together let a miner go back and forth on one cell when it found
nowhere to deploy as it moved up, and a new rule ends that. A fifth found that this rule also
kept in place miners that no seek had brought down, and that a slave could lock onto ore under
its own miner. Both are fixed, with three more holes that fixing them turned up, each with a
case of its own. A sixth review approved with three smaller points, now fixed, two of the
points with a case of their own. A seventh approved with five smaller points in tests and docs,
now fixed, two of them with a new case each. An eighth asked for one blocking fix, a comment
line one column too wide for luacheck, and made three smaller points, all now fixed, one of
them with a new case. A ninth asked that one case's end, copied from another case's, be shared
between the two, and made three smaller points, all now fixed. A tenth approved, with three
smaller points in two test maps' scripts, and an eleventh and a twelfth with two each in one of
those scripts, all now fixed; a thirteenth approved with nothing left to fix. The last play of
every break then found that since an earlier fix one case, `hemmed-in`, passed whatever the
let-out did; the case is made over. A fourteenth review approved it with one smaller point and
a fifteenth with two, all now fixed, and a sixteenth approved with nothing left to fix. All
32 self-checking test maps pass on the final code, 284 cases in all, the 20-minute AI
skirmish that M3 was accepted on among them; M4's own thirty-minute skirmish waits for M4g
("Acceptance").

**Size.** M4b changed 8,411 lines of code and tests against `main`, and 1,061 of docs besides
this report, where M3c's plan gave each part of M4 about 3,000 lines of code or fewer: 2.8
times that, past the double at which CLAUDE.md asks me to stop and ask. Work went on, as Wenbo
asked when M3 grew past double: most of the excess is the slave miner's test maps and what they
found. It goes up as four stacked PRs, each under the cap: part 1, the two design notes and the
grinder with its two maps, 1,706 lines of code (and 505 of docs); part 2, the slave miner's C#,
the importer's rows, the map tools and the actors' rules, 2,757 (and 249); part 3, the slave
miner's three maps and what they, the breaks and the first two reviews led to, 2,627 (and 392);
part 4, what the later reviews led to, 1,939 (and 399 besides this report). By kind: Lua 3,182,
C# 2,438, YAML 980, C# tests 703, Python tests 585, Python 285, TOML 138, engine patch 77 and
`.luacheckrc` 23.

## Acceptance

PLAN.md checks M4's acceptance at the end of M4g, and M3c's report gives each part its rows of
FEATURES.md, four for M4b. Each criterion stands like this:

| Criterion | M4b |
|-----------|-----|
| Every Yuri row of FEATURES.md ✅ with a test map | partial, as planned: `SMIN`, `SLAV`, `YAREFN` and `YAGRND` work and each names its test maps; M4c makes them buildable on the Yuri side, and M5 gives the AI its count of miners and the units their sounds (D-072) |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Verification") |
| A skirmish of Yuri against Allied and against Soviet, AIs on all sides, runs thirty minutes without exceptions | at M4g: the Yuri side has no country, buildings or AI until M4c |
| Screenshots of each superweapon and of mind control at work | M4b adds neither; its own frames are in "Screenshots" |

## What was built

### The grinder

**What a unit is worth (D-066).** `GrinderPayment` pays a unit whose rules give it a value of
its own (`Soylent`) exactly that, whatever its price under its country's multiplier or an
industrial plant's discount, and a unit without one its cost under the multipliers in force
when it is ground. Damage doesn't change the money, as nothing in ModEnc ties it to health. Two
consequences are the original's, as ModEnc records them, and the mod keeps both: a unit whose
value is above its price under a discount returns more than it cost, and a plant lost between
building and grinding raises what a unit without a value is worth.

**Who is paid what (D-067).** A human player is paid `RefundPercent` of the cost of a unit
without a value of its own and a computer player its whole cost, since ModEnc ties that share
to human players; a unit's own value is paid whole to either. The money goes to the grinder's
owner with a cash tick at the grinder, as a cash delivery pays.

**Who may go in (D-069).** The grinder takes its owner's infantry and vehicles that move on the
ground: no aircraft, and not the rocketeer, which flies as they do. An engineer clicked on a
damaged grinder repairs it, as at any of its owner's buildings, and one clicked on a whole
grinder goes in, as ModEnc says. The engine's repair order outranks the grind order and takes
any building that can be repaired, whole or not, so the grinder can be repaired only while it
is damaged, which leaves a whole one to the grind order. A unit under mind control belongs to
its controller (M4a), who may grind it and is paid.

**A transport's passengers (D-065).** ModEnc is silent on them, so the `Grind` activity puts
every passenger out beside the grinder with the engine's unload activity before the transport
goes in; a transport with no room to put them out waits there until it has.

**How the grinding looks (D-068).** ModEnc says the grinder's special animation, drawn over the
building, replaces its active animation while it plays. The engine's
`WithAcceptDeliveredCashAnimation` plays a sequence of the building's body instead, which would
hide it, so a render trait of ours, `WithAcceptDeliveredCashOverlay`, plays an overlay once for
each unit, unless it is still playing, and grants a condition while it plays, whose absence the
active animation's overlay requires. It hears of each unit as a cash delivery's acceptor does,
and is an upstream candidate. The grinder plays its sound as each unit goes in.

**Holds, changes of hands and a grinder lost.** A chrono beam's hold stops a unit on its way,
which goes on once the hold ends, and a held grinder takes no one in, so units wait at its
door; a unit already on its way in when the hold begins steps back out to the door and waits
there too, since the engine checks the building only before the unit goes in. A unit on its way
stops where it is, unharmed, when it or the grinder changes hands, or when the grinder is sold
or destroyed: the activity gives up once the grinder no longer accepts the unit or is no longer
a valid target, and the engine counts an actor that changes hands as a new one.

**Scripting.** `OrderGrind` orders a unit into a grinder as a player does, and `ClickOrderFor`
gives the order a player's plain click on an actor would give a unit. A script's orders bypass
the priorities by which a click picks among the orders that apply, so the maps check that pick
through it.

### The slave miner

**The slaves and their work.** The slave miner (`SMIN`) gathers nothing itself: its slaves
(`SLAV`) go out to ore near it and bring each load back. It holds `SlavesNumber` of them,
replaces one that dies after `SlaveRegenRate`, and sends one out again `SlaveReloadRate` after
it unloads; the importer reads these and `Enslaves`, which names the slave.

**Riding in and coming out (D-074).** Slaves ride inside the moving miner and come out when it
stands idle with ore within the slave scan, which it checks when it becomes idle, stops moving
or makes a slave rather than every tick; the deployed form lets them out whenever it stands
idle. A slave comes out on the free cell nearest the miner that it could walk back from,
walking there from the miner's centre, as a passenger leaves a transport, and never on the
cells the deployed form would stand on: the engine moves only idle units out of a deploy's way,
and a slave is never idle. A slave with no such cell stays inside, counted as having found no
ore, so that a deployed miner hemmed in leaves to seek ore after its kick delay, and the miner
tries again a second later; one that goes free comes out on the miner's own cell. The riding
miner takes its slaves in when it moves off, and once every slave it has out has found no ore.

**Following and docking (D-070).** A slave on its way back follows a moving miner with the
engine's `MoveWithinRange`, which paths again as the miner's cell changes, and unloads, or is
taken in, within the miner's `DockRange`, a field of ours that no key names. Its `Harvester`
has a dock type that no refinery has, and the miner's dock, `SlaveDock`, takes only that
miner's own slaves, any number at once, each followed by the reload delay. Both forms take the
ore with the engine's `Refinery`, as any refinery does; engine patch 0014 lets one stand on an
actor without a sprite body, as the riding miner is (D-070).

**The ore under the riding miner (D-079).** A slave that found no ore near its last cell
searches again from its dock's cell, which is the riding miner's own, and would nudge the miner
aside to reach the ore there, setting it moving and calling every slave in.
`ClaimsResourcesUnder` claims the cell the riding miner stands on when the cell holds
resources, until the miner leaves it, which keeps the harvesters of its owner and of their
allies off it.

**Deploying.** The miner deploys into `YAREFN` and back with the engine's `Transforms`, as the
MCV does, and keeps every slave across it, out or in. The engine disposes the old actor after
it creates the new one, and a spawner disposes every child it still tracks, so
`SlaveMinerParent` hands its slaves to the new form in an init of its own, `SlavesInit`, as
`Cargo` hands over its passengers, and forgets them; the new form links them when it is
created, and those out of the world ride inside it. A slave that the old form was taking in on
the transform's tick stays out and works for the new form, which counts it out. A slave tells
each miner it hasn't told yet whether it found ore, so the new form knows at once.

**Seeking ore (D-071).** An undeployed miner that has stood idle for the kick delay drives to
the nearest ore that suits it by path within the long scan, as a harvester finds its ore, so
that ore it can't reach, such as ore across water, never draws it, and deploys over it once it
stands there. It goes first where its deployed form can stand and would stay: where that form's
own slaves would find ore outside its footprint, within their scan, that its stock-take
wouldn't at once move it up to, as `SlaveMinerDeploySite` judges by the terrain alone. Where
there is no such site, as among sparse ore, it goes where those slaves would still find ore, so
that they keep gathering; one search finds both kinds of site. It never deploys where they
would find none, so it doesn't go back and forth between patches its slaves can't work. A
deployed miner takes stock once every kick delay: it undeploys to look further off when its
slaves found no ore over the whole delay, and to move up when its nearest ore outside its own
footprint lies within the short scan but farther than the correction. One that its own seek
brought down where it would move up at once never moves up, and stays while its slaves find
ore: moving up could only bring it down where it would only gather again, or where it stood
when nowhere ahead lets it stand. One that a player or a script deployed there moves up like
any other. The seek counts as its own only the deploy it runs itself, so a deploy called off as
the miner turns to deploy, and any later one, aren't the seek's. One that undeploys to seek
seeks again at once, and never deploys again over the cells of a deployed form it has left
since its slaves last found ore, where walls or other slaves may keep them from ore that the
terrain alone would give, and those cells go on with it through every transform, whoever orders
it; a player's order stops the seeking until the miner is idle again, and one queued behind the
seek takes over from it, so the miner doesn't deploy where the seek's move ends, and a later
undeploy of the player's waits the idle time. ModEnc names the keys and the move toward better
ore but not the rest of the loop, which is our reading. `SlaveMinerSeeking` and
`SlaveMinerStockTaking` hold these rules apart from the world, where their tests pin them down,
and `SlaveMinerOre` searches the cells nearest first in the map's own order, measuring in whole
cells rounded up and leaving out ore the slaves can't walk to. The deployed form allows ore
under it and lists the ore's terrain types, which the base template leaves out.

**The AI and two sounds wait for M5 (D-072).** ModEnc gives the count of slave miners the AI
keeps a value per difficulty, and our bots get their difficulties in M5, with a bot module of
ours that counts deployed miners too, which ModEnc says the original doesn't. Until then the
test bot builds the deployed form as its refinery. The freeing sound and a slave's voice while
enslaved come with M5's sound work.

**Orders (D-076).** An enslaved slave works for its miner alone and takes no order from a
player or a bot: its `enslaved` condition enables the engine's `RejectsOrders`, which the
harvester bot module's orders meet too, and the move and grinder cursors, which ask it first,
offer it none. It stays selectable, and takes orders again once freed.

**Transports (D-077).** No transport takes the miner for now: its `Passenger` has a cargo type
of its own. Which transports take it in the original, and what then becomes of its slaves out
at work, wait for M5's checks against the game.

**Where the slaves go (D-073).** A destroyed miner frees its slaves to the player who destroyed
it, as ModEnc says, or to the neutral player when no player is to blame; those inside are put
out at the wreck first, and a freed slave drops its load and works no more. A miner sold, in
either form, frees them to its owner, so selling never loses units, and so does one put into a
grinder, which pays for it through the engine's cash-transfer notice before it disposes of it.
A miner that changes hands takes its slaves with it, and back again when a control ends; a
slave taken alone leaves its miner for good, which replaces it after the regeneration delay,
and doesn't rejoin it when the control ends.

**The chrono hold (D-052).** The erase's frozen condition disables the miner's spawner and its
dock and pauses its transform, so a held miner makes, lets out and takes in no slaves, seeks no
ore and takes no loads. The engine's dock sequence goes on unloading into a host that has been
disabled, so the dock stops the slaves bound for it, and they dock again once the miner is let
go. The lint that finds a trait not naming the frozen condition knows the new traits.

**Scripting.** `Slaves` on a miner and `SlaveMiner` on a slave let the maps follow each slave,
and `AcceptsOrder` on any actor asks the world's check of a player's or a bot's order, which a
script's own orders bypass.

### Shared

**Harvesters' claims (D-075).** Since upstream's 058b725ca9, of July 2024, the engine has kept
no harvester's claim on the cell it goes to harvest, so harvesters that search on the same tick
all went for the nearest cell, and a slave miner's slaves, let out together, all set off for
one cell. Engine patch 0015 records the claim again, for every harvester, and is an upstream
candidate.

**Harvesters' targets (D-078).** The engine's harvest search takes the cell a harvester last
harvested, or its dock's cell, as its target without entering it, so a slave whose ore near its
last cell ran out went for the ore under its deployed miner, couldn't reach it and went for it
again, for good, and the miner never left an exhausted field. Engine patch 0016 has the search
skip a cell the harvester can't enter even by nudging allies aside, for every harvester, and is
an upstream candidate; an order to harvest a given cell still takes that cell, as before.

**The importer's rows.** The grinder's: `Grinding` marks the grinder, a unit's `Soylent`
becomes its `Grindable` value and [General] `RefundPercent` the grinder's share, and the
grinder's build-up and overlays come from Wenbo's art, as the psychic tower's do (D-041). The
slave miner's: `SlavesNumber`, `SlaveRegenRate`, `SlaveReloadRate` and `Enslaves`, and the five
[General] keys of its seeking, of which the slave scan goes to the slave's `Harvester` alone
through a new `with_trait` on a [General] row; a harvester's `Storage` becomes the load it
carries; and the slave's shovel and carry animations come from its art. A spawner row may now
name the keys it reads, so that the miner's row reads only its own. The actors' rules hold
upstream's values as stand-ins, which the import replaces.

**Tools for the test maps.** `tools/testmaps/map_cells.py` holds what the tools know of a map's
binary, its header and its cells, which `flood_map.py` now shares, and `ore_map.py` lays ore of
a chosen density on chosen cells, so that each lane of a map carries the ore its case needs and
no more; `flood_map.py` lays the water that cuts ore off in the seek map. A test map whose case
needs ore to turn up as it plays lists `mods/yr/rules/test-ore-drop.yaml` and its weapon, which
give the map an actor that takes up no cell and lays ore on its own cell as a script kills it.

**Determinism and cost.** All of it is integers and the world's shared random, and nothing
iterates in hash order. The miner looks for ore when it becomes idle, stops moving or makes a
slave rather than every tick, a hemmed-in one tries to let its slaves out once a second, the
seeking counts its delays in ticks, and trait lookups are cached when an actor is created.

## Verification

**Test maps.** Each map plays itself and prints a verdict per case
(`tools/testmaps/run_test_map.py <map>`), one case after another, each in its own lane or
around its own cell. The last column of the table below lists 83 breaks, each made for
one run of the cases that should catch it and undone afterwards: 67 in C#, all ours but
three, one in upstream's mind control and two that undo engine patches 0015 and 0016, patched
into the source and built for its run; 12 in the rules, the actors' or a map's; and four in
cases' scripts. Two of those in the rules give the rocketeer and an aircraft the trait that
lets a unit go in, a trait that needs ground movement: the game refuses to load either, so no
rules can make them groundable, and their cases check that a click sends neither in. Of the
four in scripts, three break a case's premise, as one in a map's rules does, and that case's
own check catches each; the fourth sends the miner of each of three cases on from where it must
stay, as broken code would, and each case's check that its miner stays put catches the break.
Every break was run again on the final code, some of them rewritten for code that the reviews'
fixes changed, and one, which puts ore under `ore-turns-up`'s lane, when its first run showed
that it laid none, and every break failed each case it was made for. One, `killed-by-no-one`'s,
failed its case only on a second run: on the first, the case passed, though nothing the break
touches had changed since the break last failed it; run again, with checks that the build
changed the mod's DLL and that the DLL held the break, the break failed the case as it should,
so the first run's game had most likely loaded a DLL without the break. One, which has a
deployed form brought down to gather ore move up all the same, was also run against `sparse`,
which passed: that case ends once a slave carries ore, before the first stock-take, and the
break changes that stock-take. Nine more breaks, of the seeking rules, the stock-take and the
load checks that the unit tests pin down, were each built on the final code, and each failed a
unit test.

| Map | Cases | Breaks that fail it |
|-----|-------|---------------------|
| `grinder` | share, valued, damage, passengers, controlled, bot, plant | a human player paid a unit's whole worth (share); a unit's own value ignored (valued); the payment scaled by the unit's health (damage); a transport that goes in with its passengers (passengers); a controller that still holds a unit once it is ground (controlled); a computer player paid a human player's share (bot); the cost multipliers ignored, and a unit's own value put under them (plant) |
| `grinder-orders` | aircraft, rocketeer, engineer, unit-held, grinder-held, held-entering, grinder-owner, unit-owner, sold, destroyed | an aircraft and the rocketeer made groundable, which the game refuses to load (aircraft, rocketeer); the grind order ranked above the repair order, and a whole grinder that can be repaired (engineer); a hold that ends a unit's walk, and a held unit that walks on (unit-held); a held grinder that takes a unit in (grinder-held); a unit already going in when its grinder is held that goes in (held-entering); a unit that walks on into a grinder that changed hands (grinder-owner); a grinder that takes in a unit not its owner's (unit-owner); a unit on its way that never asks again whether its grinder takes it in (unit-owner, sold); a grinder being sold that still takes units in (sold); a unit that walks on to where its grinder was (destroyed) |
| `slave-miner` | freed-with-ore, killed-inside, killed-by-no-one, transform-out, side-by-side, transform-in, transform-returning, moving-away, ran-dry, standing-on-ore, alone-on-ore, left-ore, ore-turns-up, undeploy-lacking, no-transport | a freed slave that keeps its load, and a slave let out on the cell it last stood on (freed-with-ore); the slaves inside a dead miner that stay inside (killed-inside); a death that no player caused freeing the slaves to the miner's owner (killed-by-no-one); a deploying miner that hands over no slaves (transform-out); a miner's dock that takes any slave (side-by-side); the new form counting the slaves handed over inside as out (transform-in); the new form taking over only the slaves inside (transform-returning); a moving miner that leaves its slaves out (moving-away); a riding miner that leaves out slaves that find no ore (ran-dry); a riding miner that claims none of the ore it stands on, and one whose claim stays on the cell it came into the world on (standing-on-ore); a riding miner that counts the ore under it as its slaves' (alone-on-ore); a riding miner whose claim stays on a cell of ore it leaves for one that holds none (left-ore); a riding miner that looks for resources under it only as it comes to a cell (ore-turns-up); ore under the case's lane before it lays any, which the case's check of its premise catches (ore-turns-up); a slave handed over that tells the new form nothing it told the old (undeploy-lacking); transports that take vehicles taking the miner (no-transport) |
| `slave-miner-hands` | taken-over, released, deployed-taken-over, slave-taken-alone, chrono-hold, held-lacking, held-unloading, miner-sold, yarefn-sold, miner-ground, slave-no-grind | a miner's slaves that leave it when it changes hands (taken-over, deployed-taken-over); an enslaved slave that takes orders (taken-over); a slave taken alone that keeps its place (slave-taken-alone); a held miner that still lets slaves out and makes them (chrono-hold); a held riding miner that calls in slaves that found no ore (held-lacking); a held miner that takes the rest of a load under way (held-unloading); a sold miner's slaves lost with it (miner-sold, yarefn-sold); a miner put into a grinder that takes its slaves with it (miner-ground); a slave at work whose cursor offers to go into its owner's grinder, and slaves that no grinder takes in, which the case's own control must catch rather than pass (slave-no-grind) |
| `slave-miner-seek` | seek-ore, queued-order, queued-facing, ore-gone, move-up, deployed-short, called-off, queued-turning, deploy-lacking, moves-on, unreachable, hemmed-in, stopped-undeploy, lone-cells, no-way-out, sparse, stay-first, no-return, no-site-ahead, ore-underneath | a deployed form that can't stand on ore (the first four); an idle riding miner that never seeks (seek-ore); a seek's deploy that goes ahead with an order queued behind the seek, before the deploy or as the miner turns (queued-order); a seek's deploy that begins with an order already queued behind the seek, where the miner has no turn to make (queued-facing); the case's own miner made facing away from the way it deploys, which the case's check of its premise catches (queued-facing); the case's own miner's deploy facing in the map's rules made another way, which the case's check as it ends catches (queued-facing); the miner of the three queued cases scattered as their watch begins, which their check that it stays where its move ended catches (queued-order, queued-facing, queued-turning); a deployed miner that stays when its slaves find no ore (ore-gone); a deployed miner that never moves up (move-up); a deployed form that no seek brought down that never moves up (move-up, deployed-short); every deploy keeping the deployed form where it came down, a player's and a script's too (deployed-short); a seek's mark that stays once its deploy has ended (called-off); a seek's deploy that never calls its transform off for an order queued as the miner turns, or that can't, since the transform ticks first (queued-turning); a riding miner that lets slaves out where it would deploy, a slave handed over that tells the new form nothing it told the old, and engine patch 0015 undone (deploy-lacking); a miner that undeployed to seek and may deploy over the ore it left (moves-on); a riding miner that seeks the nearest ore by distance, reachable or not, and slaves' ore that counts ore they can't walk to (unreachable); a slave let out where it can't walk back from, and the case's own miner put back on the island, where its slaves have no ore it counts, which the case's check of its premise catches (hemmed-in); a stopped undeploy to seek that leaves the next undeploy seeking at once (stopped-undeploy); a riding miner that, with nowhere its deployed form would stay, deploys by any ore, whether its slaves would gather there or not (lone-cells); a slave with nowhere to come out that isn't counted as finding no ore (no-way-out); a riding miner that deploys only where its deployed form would stay (sparse); a riding miner that takes the nearest site where its slaves would gather before one where its deployed form would stay (stay-first); sites left that aren't handed on to the deployed form, a slave's finding ore that doesn't free them, and a player's undeploy that drops them (no-return); a deployed form that its seek brought down where it would move up at once that moves up all the same, and a seek's deploy that isn't marked as the seek's, or whose mark goes before its transform reads it (no-site-ahead); engine patch 0016 undone (ore-underneath) |

**One case has no break of its own.** `released` gives a miner that `taken-over` handed to
another side back to its owner and checks that its slaves follow it and work for it again. It
goes on from `taken-over`'s state, so it can't run alone, and it runs the same code as
`taken-over` the other way: any break of that code fails `taken-over` first.

**Five cases were made stricter** when a break or a check showed that they could pass without
what they test:

- **deploy-lacking.** Its break, a riding miner that lets slaves out where it would deploy, at
  first survived: the case ordered the deploy once a slave carried ore, when no slave stood
  near the miner whatever the let-out had done. It now orders the deploy as the slave sent for
  the lane's one cell of ore nears it, checks that slaves stand by the miner then, fails as
  soon as the miner drops the deploy, and starts the miner facing the way it deploys, so that
  the deploy is decided on the next tick. Its first run found no slave standing by, because
  every slave had set off for the one cell: the engine's bug below, which the case now catches
  too (`c3698e1`).
- **transform-returning.** A local model's check of the `slave-miner` and `slave-miner-hands`
  maps' cases (0890) found that it began to watch the full slave's loads only once it saw the
  deployed form, up to a second late, so a load dropped at the riding miner before the deploy,
  or in that second, went unseen, and the next load passed the case. The watch now begins with
  the deploy order, and the first drop counts only if the riding miner is gone by then
  (`44d4bbd`).
- **side-by-side.** Once patch 0015 made the claims hold, the two miners' slaves spread over
  the ore between them, each side's taking the cells nearest its own door, and the break of a
  dock that takes any miner's slave passed: no slave filled up nearer the other door. The ore
  now lies nearer the east miner, though within reach of the west one's slaves, and the miners
  stand far enough apart that an unload at a slave's own door can't be read as one at the
  other's (`6bfdc33`). The case had also counted each look that found a load lower, and a load
  goes out over several, so its two unloads a miner could be one; it now counts each unload
  once (`ddacff6`).
- **grinder-held.** Once a unit steps back out of a grinder held as it goes in (finding 10
  below), the break of a held grinder that takes a unit in passed: the unit walked in and back
  out, and the case, which compared the unit's cell at two looks, couldn't tell, since a unit
  walking into a building keeps its cell all the way in. It then watched the unit's position
  every tick while it looked (`4265e87`), but a local model's check (0904) found that it looked
  for one second only, fifteen seconds into the hold, so a unit that walked in before then and
  stood still again would pass. It now watches from when the unit has stood still at the door
  until a second before the hold ends (`85c618c`).
- **hemmed-in.** Once a riding miner stopped counting the ore under it as its slaves'
  (`a2129bf`), the case's miner, alone on an island of ore, let no slave out at all, so the
  case passed the break of a let-out that puts slaves where they can't walk back from, as the
  final play of every break showed. The miner now stands on dry land beside the water, with a
  gawall on each dry cell no farther from it than the island, so that the island is the first
  free cell the let-out comes to, and its slaves' ore lies past the water. The case fails if a
  slave comes out on the island, and if the miner never lets one out (`dcdbe18`). On the
  fourteenth review's point, how far the walls reach now follows from where the island lies
  (`0eb51bb`).

**Seven bugs turned up as the slave miner's maps were written and first played, one of them
in the engine.** Each fix has a case that fails without it, its break in the table above:

- **Slaves let out where they last stood.** The spawner's let-out, made for aircraft, only
  moves a child to where it is drawn, so on the first play every slave came out on the cell it
  had last stood on, off the map for a new one. A slave now comes out on the free cell nearest
  the miner and walks there from its centre, as a passenger leaves a transport (`d7b96f5`,
  D-074).
- **A deployed miner that never learned its slaves found no ore.** A slave told its miner only
  when its answer changed, so one that a transform handed to the other form never told the new
  form, whose answers start empty, and the deployed miner waited on ore its slaves couldn't
  find. A slave now tells each miner it hasn't told yet (`5f8812d`).
- **A deployed form that couldn't stand on ore.** The seek map's first play found that the
  miner never sought: a cell with ore takes the ore's terrain type, which the building
  template's list leaves out, so the deployed form could stand on no ore cell. Its list now
  holds the ore's types, in the actors' rules of part 2 (`04bca23`).
- **Slaves standing by that stopped a deploy.** The engine moves only idle units out of a
  deploying actor's way, and a slave is never idle, so slaves that found no ore beside the
  riding miner refused its deploy. The riding miner lets no slave out where its deployed form
  would stand (`ecd736b`, D-074).
- **Slaves that all set off for the same cell.** A harvester claims the cell it goes to
  harvest, so that a side's harvesters don't all go for one cell, but since upstream's
  058b725ca9, of July 2024, the engine has made each cell's list of claimers without adding
  the claimer to it, so no claim held, and slaves let out together all went for the nearest
  ore. Engine patch 0015 adds it again, for every harvester (`eb4f766`, D-075), a candidate
  for upstream.
- **A held miner that took the rest of a load.** The engine's dock sequence goes on unloading
  into a host that a hold has disabled, so a slave halfway through its unload when the hold
  began still delivered. The dock now stops the slaves bound for it (`9a1de0f`).
- **Slaves left standing about.** A riding miner whose ore had run out, or that stopped away
  from ore, left its slaves out until it moved. It now takes them in once every slave it has
  out has found no ore (`fd9afc6`).

**Checks.** At the last commit:

- `make check` (StyleCop and the analyzers, warnings as errors): passes, with no warnings from
  the mod's projects;
- `make test` with the real import, and with the placeholder import that CI uses: passes both
  ways, and the lints report nothing;
- the C# unit tests: the mod's 398 NUnit tests, the Metal renderer's 125 and its 223 Swift
  tests pass;
- `pytest`: 2,134 passed and 1 skipped. Line coverage is 99% on `tools/` (6,346 statements,
  22 missed) and on `tools/import/` (2,969, 7 missed); of the new map tools, `map_cells.py` is
  covered whole, and `ore_map.py` and `flood_map.py` miss only the line that runs each from the
  command line;
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warnings in 41 files;
- no shell script changed, so `shellcheck` had nothing new to read.

**Every commit.** Each of the branch's 102 commits before this report's was checked out
in a scratch copy with CI's placeholder import and the engine patched as that commit's patches
say, built with warnings as errors, and passed the YAML checks of both mods and the interface
checks, the C# unit tests where its C# changed, `luacheck` where its Lua changed, and `ruff`,
`mypy` and `pytest` where its Python changed. Each part's last commit passed CI's checks in
full, as its PR says.

**Every map.** All 32 self-checking test maps, every milestone's so far, were played in full
one after another on the final commit: 284 of 284 cases passed, among them the 20-minute
skirmish of AIs, which ran without an exception.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/m4b/` and are never committed:

- `m4b/grinder/tick-150.png`: a conscript at the grinder's door (`share`); `tick-175.png`: the
  grinding played over the building once, its active animation hidden meanwhile (D-068);
  `tick-200.png`: the active animation back;
- `m4b/slaves/tick-250.png`: two deployed miners side by side, each one's slaves gathering and
  carrying ore to their own miner alone (`side-by-side`), in the shovel and carry animations of
  `WithSlaveBody`;
- `m4b/deploy/tick-150.png`: a riding miner by ore, its slaves out at work, and `tick-250.png`:
  the same miner deployed, its slaves gone on working for its deployed form (`transform-out`);
- `m4b/hands/tick-100.png`: a miner and its slaves in Tester's colour, and `tick-200.png`: the
  same in Enemy's once the miner changed hands, its slaves with it (`taken-over`);
- `m4b/ground/tick-250.png`: a miner at the grinder's door, its slaves out in the field with
  loads of ore, and `tick-300.png`: the miner ground, its slaves left free in the field
  (`miner-ground`);
- `m4b/seek/tick-200.png`: a riding miner whose ore lies beyond its slaves' reach, idle where
  the case made it, and `tick-600.png`: the miner, which drove itself to that ore, just before
  it deploys over the ore (`seek-ore`);
- `m4b/settle/tick-100.png`: a deployed miner by a row of ore along a wall that leaves the
  miner no room to stand nearer, its slave walking out to the ore; `tick-600.png`: the miner
  undeployed, having found nowhere ahead to deploy; and `tick-1000.png`: the miner back down
  where it stood, its slave at work (`no-site-ahead`);
- `m4b/underneath/tick-100.png`: a riding miner by a small field of ore, with a patch a few
  cells off; `tick-700.png`: the miner deployed in the field's middle, its slaves gathering the
  patch; `tick-1000.png`: the miner undeployed to seek more, once its slaves had gathered all
  the ore they could reach; and `tick-1300.png`, after the case has cleared the miner away: the
  ore it stood over, which no slave went for (`ore-underneath`);
- `m4b/hemmed/tick-10.png`: a riding miner walled in beside a ring of water round an island,
  its slaves let out on dry land beyond the walls rather than on the island, the nearest free
  cell, and `tick-90.png`: the slaves at the ore past the water, which they walked round to
  (`hemmed-in`).

## Independent review

### The first review

The `code-reviewer` subagent read the branch at its 48th commit, now `4874ce1`, with fresh
context, built it, ran `make check`, `make test`, the C# unit tests, the Metal and Swift tests,
`luacheck`, `pytest` and the repo's pre-commit checks over every file, and searched the tree
for the game's data. It asked for changes, with four blocking findings and eight smaller ones.
Each was fixed in part 3 or answered:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Blocking: a miner that undeployed to seek ore could deploy again over the ore under the form it had just left, which no slave could reach, and so loop for good; and it went for the nearest ore by straight distance, so ore across water could hold it at the shore for good | The seek searches by path, as a harvester's search does, out to the long scan; it leaves out the cells of the form just left; and it deploys only once it stands on the cell it drove to (`e219021`). Two new cases fail without it: `unreachable` without the path search, on an island that water cuts off, laid with a new tool, `flood_map.py`, and `moves-on` without the cells left out; `moves-on` found that the first fix didn't work in a game, below. The deploy on arrival has no case, below |
| 2 | Blocking: a player could order a slave, and an order that never ends, a guard, took it out of its work for good; the harvester bot module could order one too | An enslaved slave takes no order from a player or a bot (D-076, `2917632`); the checks of every linked slave and every freed one ask whether it takes an order, through a new Lua property, `AcceptsOrder` |
| 3 | Blocking: a slave taken in on the tick its miner deployed was handed over as one out in the world, then taken out of it at the tick's end, and lost | The take-in leaves alone a slave that a transform earlier in the tick handed to the other form (`1ab16eb`). No case times a take-in to a deploy's tick; `transform-in` and `transform-returning` check the hand-over on either side of it |
| 4 | Blocking: some values in the test maps' rules and the importer's tests were Wenbo's own, and prose restated them | Each is a value of ours now, checked against his by a script that prints no values, and the prose names ours. Each change went into the commit that brought the value, so none of his is in the branch's history |
| 5 | The miner kept the vehicles' `Passenger`, so two transports would take it in and leave its slaves out at work gathering for nothing | No transport takes it until M5 checks against the game which do (D-077, `0fe6091`); a new case, `no-transport`, checks that a click on either gives the miner no order to go in but gives a tank one |
| 6 | A slave could be let out on a cell it couldn't walk back from, across water | The let-out takes only cells it could walk back from, and a slave with none stays inside (`8f31f84`); a new case, `hemmed-in`, puts a miner alone on ore with water all around |
| 7 | `chrono-hold` couldn't fail: it looked for slaves inside once none were, and the hold on the undeployed miner was untested | It holds the deployed miner from the start and checks that no slave comes out, then holds it at work; a new case, `held-lacking`, holds the undeployed miner while its slaves come to find no ore (`6a57405`, `709e7a1`). Writing it turned up a bug, below |
| 8 | The design note said the refinery names the frozen condition, which it doesn't | Corrected (`ed7d377`) |
| 9 | D-072 gave a reason for leaving the sound names to M5 that the grinder's own sound contradicts | Its reason is now what naming the files alone wouldn't give: freeing has no sound of its own yet, and nothing changes a slave's voice while it works (`6af62c6`) |
| 10 | A unit already on its way into the grinder when a hold began went in all the same, against the design note | It steps back out to the door and waits there (`0d4bb83`); a new case, `held-entering`, holds the grinder as the unit goes in. The step back left `grinder-held` unable to fail, which its break found: it now watches the unit stand at the door ("Verification") |
| 11 | Part 2 has no test map of its own | Its PR says that parts 2 and 3 merge together, and why |
| 12 | A miner whose undeploy to seek was stopped kept the flag that skips the idle wait; and the miner took the first of its slave types for all | The flag goes once the miner stands idle at a tick's end with no transform under way (`adda8b9`); a new case, `stopped-undeploy`, stops the yarefn on the tick it begins to undeploy. The rules fail to load unless every place holds the same kind of slave, which unit tests check (`fa3dab7`) |

Three more bugs turned up as the fixes were tested:

- **A held miner took its slaves in.** `held-lacking` found that the undeployed miner still
  called in slaves that found no ore while a chrono beam held it, against D-052's rule that a
  held unit loads nothing: whether it calls them in didn't ask whether it was held. It asks
  now (`709e7a1`).
- **The seek's exclusion never held.** `moves-on` failed with the first fix of finding 1 in
  place: the smin that undeployed to seek deployed straight back over the ore it had left, on
  its first tick. The engine's `Mobile` sets the position it compares against only for an actor
  placed by its centre, so on the first tick of one made on a cell, as a transform makes it, it
  reports a move, and the miner took that for a move away and dropped the cells it had left.
  The miner now keeps them for its life; both fixes went into one commit (`e219021`).
- **The flag's first fix leant on the make animation.** The engine's `Transform` ends its
  activity within the tick when the actor has no make animation, and makes the new actor only
  at the tick's end, so a miner that cleared the flag whenever it stood idle would have
  cleared it just before its own undeploy. The check waits for the tick's end and skips an
  actor on its way out (`adda8b9`). Our yarefn has a make animation, so no case can tell the
  two apart.

Two of the fixes have no case: the take-in of finding 3, above, and the seek's deploy only
on arrival, since a move stopped short would need the way to the ore cut off for good, and a
unit standing in it doesn't do that: the engine's own move goes round it. Without the guard,
the miner would deploy where it stopped, find no ore and undeploy once more before seeking
again.

### The second review

The reviewer read the branch again at its 66th commit, `6bfdc33`, with fresh context, and ran
the same checks. It found the first review's findings 2 to 12 fixed and finding 1 fixed only
for a single patch of ore, and asked for changes again, with two blocking findings and five
smaller ones. Each was fixed in part 3 or answered:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Blocking: the seek left out only the footprint it had just left, so a miner could still go back and forth for good between two small patches of ore, each no bigger than its footprint and farther apart than its slaves reach | An smin now deploys only where its yarefn would stay: where the yarefn's own slaves would find ore outside its footprint, within their scan, that its stock-take wouldn't at once move it up to (D-071, `10d7ce1`). The cells it left stay barred, since a site is judged by the terrain alone, and walls or other slaves may still leave the slaves without ore. A new case, `lone-cells`, puts an smin by two lone cells farther apart than its slaves reach; `moves-on` is laid out anew, as the smin would no longer deploy at its old target: walls shut off the ore by a yarefn the case deploys |
| 2 | Blocking: a slave miner put into a grinder took its slaves with it, since the grinder disposes of the unit it pays for and the spawner disposes of its slaves with it | The miner frees its slaves to its owner on the engine's cash-transfer notice, which the grinder sends before it disposes of the unit, as a sold one does (D-073, `eb42934`); a new case, `miner-ground` |
| 3 | A deployed miner with nowhere to let a slave out tried again every tick, each time checking a path to every cell near it, and never left, since its stock-take counted only slaves that were out | A slave with nowhere to come out counts as having found no ore, so the miner leaves to seek ore after its kick delay, and it tries to let slaves out again a second later (D-074, `bfe39e2`); a new case, `no-way-out`, gives a yarefn slaves that can only swim, on dry ground |
| 4 | D-071, D-074 and D-076 were out of step with the code | Brought in line (`10d7ce1`, `bfe39e2`, `9b23660`, `274b091`) |
| 5 | Two fixed edge cases had no case: the seek's move stopped short, which a script could test by building on the target once the smin sets off, and the take-in on a transform's tick | The first still has none: a block on the target leaves the smin beside it, where whether its yarefn could stand depends on the footprint, which no committed map may encode, so a broken guard could pass as well as a working one. The reviewer found plausible the note's reason for the second: its case would need a slave's walk timed to the tick |
| 6 | Patch 0015 changes every harvester's claims, so `chrono-miner` needed playing again | It passes, with every other map, at the 68th commit ("Verification") |
| 7 | A miner that carries its slaves and seeks without `Mobile` threw in a game instead of failing when the rules load | The rules refuse it at load, as they now refuse a seeker without `Transforms` and a miner that transforms into anything but another slave miner (`be9744b`); unit tests check each |

The second review's summary for the PR body:

> Commits 49–66 answer the first review carefully: each fix has a test-map case that was
> checked against a deliberate break, the docs were brought back in line, and determinism and
> per-tick cost stay clean. Two problems remain. First, the seek fix remembers only the last
> footprint it left, so a miner can still bounce for good between two small patches of ore
> with no income. Second, grinding a slave miner silently destroys its slaves, against the
> "no units lost" rule of D-065 and D-073. Both are small, well-contained fixes, each with a
> test case to add. Verdict: request changes.

### The third review

The reviewer read the branch again at its 75th commit, `274b091`, with fresh context, and ran
the same checks. It approved the second review's fixes, found that each new case fails without
its fix, and made four smaller points. Each was fixed in part 4:

| # | Finding | Answer |
|---|---------|--------|
| 1 | A miner could still go back and forth for good between two sites whose ore walls shut off, or that its slaves could reach only by a long way round: the seek barred only the site it had left last, and it judges a site by the terrain alone | The sites a miner leaves to seek ore are now handed on from form to form, through its deploys too, and bar its seek until one of its slaves finds ore, which frees them (D-071, `15a5385`). A new case, `no-return`, leaves two such sites and goes back to neither; once its slaves find ore at the second, with the walls there knocked down, it goes back to the first when that ore runs out |
| 2 | Among sparse ore, such as a field's leftovers, no site passed, so a miner whose slaves couldn't reach the ore stood idle for good, where before it had hopped from patch to patch | The seek looks first for a site where the deployed form would stay and, finding none, for one where its slaves would still find ore (D-071, `5b7798d`); its deployed form then moved up again at its first stock-take, which the fourth review found could send it back and forth, below. Two new cases: `sparse` leaves a miner only lone cells too far apart for its deployed form to stay by either, and `stay-first` checks that a site where it would stay wins over a nearer one where it would only gather |
| 3 | Three slips in the docs: D-071 called the site estimate like the slaves' own search, when it's unlike it; D-074 and the note said that a miner tries a let-out again a second later, which only the deployed form does; and D-076 said that no cursor offers an enslaved slave an order, when only the move cursor asked | Each is corrected (`6c9991d`). The grinder's cursor now asks too, so it offers a slave at work no order, with a new case, `slave-no-grind` (`ad9b08b`); the engine's guard cursor still doesn't ask, and the world turns its order away |
| 4 | A nit: the deploy site built a whole `SlaveMinerSeeking`, tick counts and all, only to ask whether a miner would move up | The distance rules moved into an immutable `SlaveMinerStockTaking`, which both use (`b6d93d4`) |

The third review's summary for the PR body:

> The third review found no blocking issues. The miner now deploys only where its deployed form
> would stay, by the same move-up rule its stock-take applies. A miner put into a grinder frees
> its slaves, and a hemmed-in deployed miner leaves after its kick delay, retrying the let-out
> a second later. All three new cases would fail without their fixes. The remaining risks come
> from the terrain-only site estimate: it can still send a miner back and forth between two
> sites whose ore is walled off or reachable only by a long way round, and among sparse ore it
> can leave a miner idle. Both should be recorded in D-071, along with three small doc
> corrections.

### The fourth review

The reviewer read the branch again at its 80th commit, with fresh context, and ran the same
checks (that commit was remade afterwards, as `6c9991d`, for the note's wording alone). It
found that the five commits fix the points they target, but that two of them together made a
new loop, and asked for changes. Every point was fixed in part 4, or answered:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Blocking: a miner whose move-up found nowhere to deploy went back and forth between deploying and undeploying on one cell. Its riding form's slaves found the ore ahead, which lifted the bar on the site it had just left, and its seek brought it down there again | A deployed form that a deploy brought down where its stock-take would move it up at once now never moves up; it stays while its slaves find ore (D-071, `e1399c6`). The reviewer suggested barring the site just left for the riding form's life, which would leave the miner's slaves working from the riding form beside a site it could deploy at, and wouldn't end point 5. A new case, `no-site-ahead`, starts a miner by a row of ore along which a wall leaves no deployed miner room to stand: it comes back down where it stood and stays while the row holds ore |
| 2 | A player's undeploy dropped the bars, since the init that carried them also meant "seek at once" | Every transform hands the bars on, and a flag of its own, `SeekOreInit`, means "seek at once" (`c61b8b7`). `no-return` now has a player deploy the miner by the ore it left and undeploy it; its seek then deploys it at neither site |
| 3 | The bars can last for good: once every site in reach has been left, a seek that finds none lets no slave out again, so ore that comes free goes unnoticed until a player gives an order | Documented in D-071 and the note: a riding miner whose seek finds no site lets its slaves out once, so such ore draws it again only once a slave finds ore or a player's order sets it going |
| 4 | The second search cost as much as the first | One search notes the nearest site to gather by as it passes it. The engine's search takes cells cheapest first, so that's the site a second search would find (`f9b6741`) |
| 5 | The sparse case's steady state was untested: past its first stock-take, the miner would move back and forth between the two cells | The rule that answers point 1 ends this back-and-forth too. No case can show it among the sparse case's lone cells: the engine starts a lone cell of ore at the least density, by its neighbours, so the other cell is gathered before the first stock-take. `no-site-ahead` and three unit tests cover the rule |
| 6 | `.luacheckrc` didn't list `ReadyTimeout` for the hands map, so luacheck run on that map alone warned | Listed (`cad90c1`) |
| 7 | The grinder's cursor asked the engine's order check, which allocates, before it checked for a grinder | The grinder comes first (`76ad4b9`) |
| 8 | A nit: the static `WouldStay` takes a nullable instance of its own class | Kept: it lets the unit tests pin down a miner that never takes stock beside one that does |

The fourth review's summary, written before its fixes:

> The five commits answer the third review cleanly: the stock-take rules are split out and
> tested, sparse ore no longer strands a miner, sites left in turn are barred until the slaves
> find ore, and the grinder cursor respects `RejectsOrders`. Every new case is checked against
> a break, and their layouts hold under the imported footprint. The biggest risk comes from two
> of the fixes combined. A miner that undeploys to move up but finds no site to move up to has
> its own slaves lift the bar on the cell it just left, so it redeploys there and undeploys
> again every couple of kick delays. Keeping the footprint just left barred while the riding
> form stands on it would remove that loop. A test map with ore it can walk to but not deploy
> by would pin the fix down.

### The fifth review

The reviewer read the branch again at its 85th commit, with fresh context, and ran the same
checks. It found that commits 81 to 85 answer the fourth review, but that the new rule that
keeps a miner where its seek brought it down reached miners no seek had brought down, and,
reading the engine, that a slave could lock onto ore under the miner it serves, and asked for
changes. Commit 86 only rewords the seek's site rules; commits 87 to 93, in part 4, fix every
point or answer it, and fix three more holes that fixing them turned up:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Blocking: the rule that keeps a deployed form where its seek brought it down, when it would move up at once, also kept one that a player or a script had deployed short of a field. Every transform hands the slaves over, so every deployed form looked like the seek's | Only a form that its own seek brought down stays: the seek's deploy hands the deployed form a flag of its own, `SeekSiteInit` (`59c483a`). The rule is now a pure helper, `SlaveMinerStockTaking.ForDeployedForm`, with six unit tests. A new case, `deployed-short`, has a script deploy a miner short of move-up's ore, and needs it to move up |
| 2 | Blocking, older than the fourth review's fixes, found by reading the engine: a slave whose search from its last cell failed searched again from its dock, the deployed miner's centre, took the ore under the building as its target, couldn't reach it, and went for it again for good. The miner never learned that its slaves found no ore, so it never left an exhausted field | Engine patch 0016 keeps a harvester from taking as its target a cell it can't enter even by nudging allies aside (D-078, `aee3f68`). The reviewer's other option, a claim on the ore under the miner's centre, would cover that one cell only, while a slave's last cell may lie under any part of the building, and claims don't hold enemy harvesters back. A new case, `ore-underneath`, deploys a miner over ore with a small patch beside it, and needs it to leave once its slaves have taken the patch |
| 3 | A form its seek brought down stays for its whole life, even when a site where it would stay comes free later, or ore grows back | Kept, as the price of ending the back-and-forth, and recorded in D-071 (`59c483a`) |
| 4 | `no-site-ahead` would catch a missing rule only if the row's near end still held ore at the redeployed miner's first stock-take, which the reviewer's model put a few seconds inside | The case now checks, a second after that stock-take, that the band the miner would move up to still held ore, and fails otherwise (`dea4475`) |
| 5 | The one-search shortcut's comment said "nearest first", where the engine takes cells cheapest first, and didn't say the shortcut holds for forward searches only | Reworded (`1c8f03b`) |
| 6 | Whether a form stays wasn't in the sync hash; harmless, since it never changes, but free to add | Added (`59c483a`) |
| 7 | The rule's condition lived untested in `Created` | It is the pure helper of point 1, with its tests |
| 8 | Two commits say that their cases fail without their fixes: confirm it with the breaks | The breaks bore both out: without the rule, `no-site-ahead` fails, and with a player's undeploy dropping the sites left, `no-return` fails ("Verification") |

Three more holes turned up while these were fixed. Each has a case that fails without its fix:

- **The ore under a riding miner.** Patch 0016 still lets a harvester take an allied unit's
  cell, which it can nudge the unit off. A slave whose search failed searched again from its
  dock, the riding miner's own cell, and nudged the miner aside to reach the ore under it; the
  nudge set the miner moving, and a moving miner calls its slaves in. The riding miner now
  claims the cell it stands on, as the engine's harvesters claim the cells they go to, which
  keeps its owner's harvesters and their allies' off it (D-079, `50ca5f9`). `standing-on-ore`
  drives a miner onto a lone cell of ore beside a patch, and needs it still there, with that
  cell's ore, once its slaves have taken the patch.
- **An order queued behind a seek.** A player's order queued behind a seek's move, as a
  shift-click queues one, waited behind the call that deployed the miner, and that call queued
  the deploy behind the order: the miner carried the order out, then deployed where it ended,
  as if its seek had brought it down there. The deploy is now an activity of its own,
  `DeployAtSeekSite`, which deploys only on the seek's cell and only while no order waits
  behind it (`dd0787f`). `queued-order` queues a move behind a miner's seek as it sets off, and
  needs it to stay undeployed where the move ends.
- **A deploy called off.** The seek marked its deploy, so that the deployed form would know
  that its seek had brought it down, and dropped the mark only once the miner stood idle. A
  deploy turns the miner first, and an order given as it turned called the deploy off; orders
  that kept the miner busy until a later deploy carried the mark on to that deploy, so a miner
  that a player deployed elsewhere stayed where it would have moved up. `DeployAtSeekSite` now
  runs the transform itself and drops the mark when it ends (`167255c`). `called-off` lets a
  miner that turns slowly seek ore, calls its deploy off while it turns, deploys it short of
  the ore, and needs it to move up; the miner turns in place only to deploy, which tells that
  turn from its drive's. A local model's bug hunt raised this hole (0948); I first rejected its
  point, and took it on a second reading.

The fifth review's summary, written before its fixes:

> Commits 81–85 answer the fourth review soundly. The single search is exactly equivalent to
> the two it replaces, the sites left now survive every transform under a separate seek flag,
> the grinder cursor and luacheck fixes are correct, and every static check plus 392 NUnit
> tests pass. The settle rule ends the back-and-forth but goes too far: it also removes the
> move-up from a miner that a player or script deploys short of a field, which no case tests
> and the design's reasoning doesn't cover. Separately, reading the engine shows an older
> stall: a slave that has unloaded at a deployed miner falls back to a search from the miner's
> centre cell and locks onto any ore under it, so the miner may never leave an exhausted
> field. Both need a fix and a test-map case before merge.

### The sixth review

The reviewer read the branch again at its 93rd commit, with fresh context, and ran the same
checks. It found that commits 86 to 93 answer the fifth review, and approved, with three
smaller points to fix or document and five nits. Commits 94 to 98, in part 4, fix them all:

| # | Finding | Answer |
|---|---------|--------|
| 1 | An order queued as the miner turned to deploy at its seek's site, as a shift-click or a script's command queues one, was dropped: the deploy went ahead, and the order was lost with the miner that the deploy replaced. The note and D-071 said that an order queued behind a seek takes over from it | `DeployAtSeekSite` now ticks the transform itself, and calls it off for an order queued behind it while it can still be called off (`ff4525a`). A new case, `queued-turning`, queues a move as a slow-turning miner turns to deploy, and needs it to carry the move out and stay undeployed |
| 2 | A riding miner counted the ore under it when it decided whether to let its slaves out, though none can gather it, so one parked alone on a cell of ore let them out each time it came to rest; they found nothing and went back in | The check leaves the miner's own cell out (`a2129bf`). A new case, `alone-on-ore`, on a lane of its own, drives a miner onto a lone cell of ore and needs no slave to come out |
| 3 | The note understated what the riding miner's claim costs: each retry while an ally holds the cell allocates, and the engine's claim layer keeps an entry for every cell ever claimed, which upstream's harvesters keep in bounds by claiming only cells that hold resources | The miner now claims only a cell that holds resources, as they do, and the note says what the retries cost (`0b64f9b`) |
| 4 | Nits: the mark's setter was a delegate rather than a method; a field set once sat among those that change; the claim's trait didn't require a unit that moves; a doc comment said that any other form moves up, where it keeps its move-up rules; and patch 0016 reworded a line of upstream's that it doesn't otherwise touch | All fixed (`94a6eca`; the patch, `58932be`) |

The sixth review's summary, written before its fixes:

> Commits 86 to 93 answer the fifth review: only a deployed form its own seek brought down
> settles. The mark is set and cleared exactly around the seek's own transform, so a player's
> or a script's deploy never carries it. Patch 0016 is narrow and upstream-able: it only
> changes the harvest search's start cells, and `ClaimsResourcesUnder` keeps slaves off the
> riding miner's cell without leaving stale claims. Every check passes, and each new case
> would fail without its fix. The main remaining risk is small: a command queued while the
> miner turns to deploy is dropped. That should be fixed or documented, along with the
> let-out check that still counts the claimed cell.

### The seventh review

The reviewer read commits 94 to 98 at the branch's 98th commit, with fresh context, and ran the
same checks. It approved, with no blocking issue, and five smaller points, all in tests and
docs, and three nits. Commits 94 to 97 were made again with them, before anything was pushed,
so each fix sits in the commit it belongs to; the hashes here are the new ones:

| # | Finding | Answer |
|---|---------|--------|
| 1 | The design note's entry for `alone-on-ore` still described an earlier plan for the case | The entry describes the case as it is (`a2129bf`) |
| 2 | The claim's coverage was overstated: `alone-on-ore` can't show the claim, since no slave comes out there, and no case showed the claim let go on a cell that holds no resources. The note said that the claim lasts while the cell holds resources, where it stays, harmlessly, once the ore under a standing miner runs out, until the miner moves | The note, D-079 and the trait's comment say when the claim is made and when it goes. A new case, `left-ore`, drives a miner off its lone cell of ore onto a cell that holds none and needs its slaves to gather the ore it left (`0b64f9b`). A case for ore that turns up under a standing miner came with the eighth review's fixes |
| 3 | `queued-turning` copied `called-off`'s watch on the turn to deploy and `queued-order`'s check of the queued move | The cases share helpers for both (`ff4525a`) |
| 4 | The check before the deploy for an order already queued was shown to matter only together with the call-off as the miner turns: a miner that comes to its site already facing the way it deploys has no turn to make, and only that check keeps its queued move | With only that check undone, `queued-order` and `queued-turning` still passed. A new case, `queued-facing`, gives `queued-order`'s move to a miner that never turns, so that it comes to its site already facing the way it deploys, and fails without the check (`ff4525a`) |
| 5 | `alone-on-ore` would pass with no slave in the miner at all | It now fails unless the miner has slaves inside as it comes to rest (`a2129bf`) |
| Nits | The let-out's filter was made for the deployed form too; a comment still said that any other form moves up; and three paragraphs of the docs were left unreflowed after edits | All fixed, each in the commit it belongs to (`94a6eca` to `0b64f9b`) |

The seventh review's summary, written before its fixes:

> The five commits answer the sixth review correctly. DeployAtSeekSite now ticks its Transform
> itself: tick counts are unchanged, it ends only with its child, and it hands a queued order
> over in the same tick. Its seek mark is set only for the seek's own transform and cleared on
> every path. The let-out filter and the claim on cells that hold resources are right, and
> patch 0016 leaves upstream's line alone. What remains is in tests and docs: a stale note
> entry, an overstated claim test, a pre-deploy check no longer tested on its own, and
> duplicated Lua.

### The eighth review

The reviewer read the seventh review's fixes at the branch's 98th commit, with fresh context,
and ran the same checks. It asked for one blocking fix and made three smaller points. Commits
95 to 97 were made again with the fixes, before anything was pushed:

| # | Finding | Answer |
|---|---------|--------|
| Blocking | A comment line in the seek map's script was 121 columns wide, one past luacheck's limit, so CI's luacheck step would have failed. My width check had counted only the text after a line's tabs, and luacheck didn't run as each commit was made; the every-commit run, which ran alongside the review, marked the line too | The comment is rewrapped (`ff4525a`). The width check now counts a Lua line whole, as luacheck does, and luacheck runs after each commit as it is made |
| 1 | D-079, the design note and "Known gaps" said that no map could make ore turn up under a standing miner, since the scripting API lays none, but the engine can lay ore from a map's rules, as an ore drill's `SeedsResource` does | A new case, `ore-turns-up`, lays ore under a standing miner while its slaves gather a patch beside it, and needs them back in once the patch is gone, the miner still on its cell. `SeedsResource` lays ore on a random cell near its actor, so the case kills a test actor under the miner instead, whose death lays ore on that one cell through the engine's `CreateResource` warhead. The case fails when the miner looks at its cell's resources only as it comes to the cell (`0b64f9b`) |
| 2 | D-079's reason for keeping the claim once the ore under a standing miner runs out overstated what letting it go would cost: the miner already looks at its cell's resources on every tick it holds no claim | D-079 says that letting the claim go would add that look on the ticks it holds one (`0b64f9b`) |
| 3 | `queued-facing` didn't check its own premise, that its miner comes to its site facing the way it deploys: a miner with a turn to make would have its move kept by the call-off, and the case would pass without the check it is for | The case fails if the miner faces any other way before its move ends, and a new break, which makes the miner facing away from the way it deploys, shows that it does (`ff4525a`) |

The eighth review's summary, written before its fixes:

> The eighth review found all of the seventh review's points fixed, each with a case that fails
> on the break it targets: P1 fails queued-facing, L1 fails alone-on-ore and L2 fails left-ore.
> The engine's movement code guarantees that smin.noturn reaches its site facing its deploy
> facing, and the map's layout guarantees left-ore's premise. The shared Lua helpers keep
> exactly what each case checked before. The remaining defect is a 121-column comment in the
> seek script that fails CI's luacheck step. Two reasons given in D-079 are imprecise, and
> queued-facing does not yet assert its own premise.

### The ninth review

The reviewer read the eighth review's fixes at the branch's 98th commit, with fresh context,
and ran the same checks. It asked for one blocking fix and made three smaller points. Commits
95 to 98 were made again with the fixes, before anything was pushed:

| # | Finding | Answer |
|---|---------|--------|
| Blocking | `ore-turns-up`'s end, which waits for the slaves to come back in and then looks at the miner's cell and the patch, was `standing-on-ore`'s with the names changed, against the quality bar's rule on copied code, and the copies already looked in different orders: `standing-on-ore` looked at the patch first, so a nudge that called its slaves in while some still gathered could have been reported as an early call-in | The two cases share one helper, `WhenBackInOnOre`, which looks for a nudge first (`0b64f9b`) |
| 1 | `ore-turns-up` didn't check that its lane holds no ore before it lays some: with ore there from the start, the miner would claim it as it was made, and the case would pass on the code it targets | The case fails at once if its lane holds ore before it lays any. A new break, which lays ore there just before the check, fails the case at the check; another, which lays the ore there and drops the check, passes on the code the case targets, as the review said (`0b64f9b`) |
| 2 | `queued-facing` wrote the way its miner deploys twice, and nothing said that it must be the miner's deploy facing in the map's rules: were the rules to change, the case would pass without the check it is for | The facing is named once, with a comment that it must be the rules' facing, and the rules' comment names it (`ff4525a`) |
| 3 | D-079 named an ore drill's `SeedsResource` as a bare fact, not as the option passed over | D-079 says that the case lays its ore with the warhead rather than with `SeedsResource` (`0b64f9b`) |

The ninth review's summary, written before its fixes:

> The eighth review's fixes hold: the long comment is rewrapped, queued-facing now fails if its
> smin faces away, and the new ore-turns-up case fails under the break it targets. It also
> can't fail with the claim working, including through the one-tick lag between the ore
> appearing at frame end and the claim. The oredrop test actor is sound: nothing can select,
> target, show or be blocked by it, and its death lays ore on that one cell, once. Every check
> passes. The one blocking item is test-script duplication (ore-turns-up copies
> standing-on-ore's verdict block, and the copies already check in different orders); three
> small non-blocking points remain: a run-time premise check for ore-turns-up, a named deploy
> facing, and one D-079 clause.

### The tenth review

The reviewer read the ninth review's fixes at the branch's 98th commit, with fresh context, and
ran the same checks. It approved, with three smaller points, all in two test maps' scripts.
Commits 95 to 98 were made again with the fixes, before anything was pushed:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Only a comment tied `queued-facing`'s named facing to its miner's deploy facing in the map's rules. Were the two to drift apart, the miner's deploy would turn for ever at its speed of 0, the call-off during that turn would keep the move, and the case would pass without showing the check before the deploy | The case ends by telling its miner to deploy where it stands, and fails unless the miner is gone two ticks later. A new break, which changes the deploy facing in the map's rules, fails the case there (`ff4525a`) |
| 2 | `standing-on-ore` never checked that its cell holds ore, which the end it shares with `ore-turns-up` takes for granted: a map that lost that ore would fail the case with a slave said to have nudged the miner | The case fails at once if its cell holds no ore (`0b64f9b`) |
| 3 | The shared end's name, `WhenBackInOnOre`, read like the helpers that call back once something happens, where it reports the case's verdict, and one case's passing text was split mid-phrase, so its words couldn't be found in the source | It is `TakesSlavesInOnOre` now, and the text is split between phrases (`0b64f9b`) |

The tenth review's summary, written before its fixes:

> The ninth review's blocking point is fixed. standing-on-ore and ore-turns-up now share one
> end that looks for a nudge before the patch. That changes only which failure text a run
> reports, never whether a case passes, and blames the right cause in both cases.
> ore-turns-up's new premise check runs before anything can lay ore and cannot fire in a full
> run, since the case's own oredrop is the only thing on the map that lays ore. The no-turn
> deploy facing is now named once, and no stray `Angle.East` remains. All static checks, the
> 398 NUnit tests and the YAML lint pass, and no game data is tracked. The main remaining risk
> is confined to the test: queued-facing's link between `NoTurnDeployFacing` and smin.noturn's
> `Transforms` facing is only a comment, and if they drift apart the case would pass without
> testing the check it exists for.

### The eleventh review

The reviewer read the tenth review's fixes at the branch's 98th commit, with fresh context, and
traced the new deploy check through the engine's tick. It approved, with two smaller points in
one test map's script. Commits 95 to 98 were made again with the fixes, before anything was
pushed:

| # | Finding | Answer |
|---|---------|--------|
| 1 | The seek map's header still described `queued-facing` as it was before its new end | The header says that the case's miner, once told to, deploys at once (`ff4525a`) |
| 2 | `CarriesOutQueuedMove`'s `facing` argument also chose `queued-facing`'s end, so a later case that passed a facing would have its miner deployed and fail with a text naming another case's constant; and that text stated as fact a cause the check only infers | The end is an argument of its own, `onCarriedOut`, whose default is the old end, now `PassesUndeployed`; `queued-facing` passes `DeploysAtOnce`. The text says what the check saw, and names the deploy facing as the case where that happens (`ff4525a`) |

The eleventh review's summary, written before its fixes:

> This review covered only the three fixes made since the tenth review, in four files.
> queued-facing now ends by deploying its never-turning smin where it stands and requiring it
> to be gone two ticks later, so its deploy facing must match the one in the map's rules and
> the case checks it rather than a comment stating it. Traced through World.Tick,
> DelayedAction, the Transform and Turn activities, Activity.TickOuter and Actor.Dispose, the
> two-tick constant and its comment are exact. No path gives a wrong verdict, an error on a
> gone actor, a hang or a late onDone. standing-on-ore's new ore check can't fail a run that
> would otherwise pass, every static check and test passes, and the two remaining points are
> non-blocking: the map header's case description is out of date, and the shared queued-move
> helper uses its facing parameter as a hidden switch for a case-specific check.

### The twelfth review

The reviewer read the eleventh review's fixes, all in one test map's script, at the branch's
98th commit. It approved, with two smaller points in the same script. Commits 95 to 98 were
made again with the fixes:

| # | Finding | Answer |
|---|---------|--------|
| 1 | Nothing checked that the smin stays where its queued move ended through the watch, and `queued-facing`'s end now leaned on that: a regression that sent the smin on, to stop undeployed elsewhere, would have passed `queued-order`, an older gap, and now `queued-facing` too | After the watch, the shared helper fails the case unless the smin is still where the move ended, in all three cases that use it; a new break, which scatters the smin as the watch begins, fails each of them there (`ff4525a`) |
| 2 | The helpers' comments still said `passed` is the case's report, whatever the case's end checks | They say that the case's end reports `passed` if the case passes (`ff4525a`) |

The twelfth review's summary, written before its fixes:

> This round answers both of the eleventh review's points. The case list now describes
> queued-facing's final deploy. How a queued-move case ends is now a callback
> (`PassesUndeployed` by default, `DeploysAtOnce` for queued-facing) rather than a switch on
> `facing`, and the failure text says what it saw. queued-order and queued-turning run exactly
> the old code, and luacheck is clean on every re-made commit. The remaining weakness is in the
> test, not the code: nothing checks that the smin stays where the move ended during the watch,
> and queued-facing's final deploy check now relies on that.

### The thirteenth review

The reviewer read the twelfth review's fixes at the branch's 98th commit and approved, with no
point left, blocking or not. The review's summary begins:

> This round answers both of the twelfth review's points. After the watch, the shared
> queued-move helper now fails a smin that has left the cell where its move ended, so all three
> queued cases check that it stays put, and queued-facing's final deploy is known to happen
> there.

It goes on to say that the new check can't fail a correct run, since the watch ends well inside
the smin's kick delay in the map's rules, and that luacheck is clean.

### The fourteenth review

The last play of every break then found that `hemmed-in` passed whatever the let-out did, and
the case was made over in the branch's 99th commit ("Verification"). The reviewer read that
commit and approved, with one smaller point:

| # | Finding | Answer |
|---|---------|--------|
| 1 | The helper that walls the case's miner in took how far to wall from a fixed number, while the island that must be the first free cell is placed by a separate constant: with the island a cell farther out, it would no longer be the first free cell, and the case would pass the break of the let-out's water check again | The helper takes how far to wall from where the island lies, so the walls' reach and the island's place can't drift apart (`0eb51bb`, the branch's 100th commit) |

The fourteenth review's summary, written before its fix:

> hemmed-in can now fail only if a slave stands on the island or none comes out. A correct run
> can't fail, because the island is cut off by water and slaves come out on reachable dry land.
> With the let-out's water check removed, the case fails every time: the island is the first
> free cell, whatever the hash tie-break or the yarefn's footprint.

### The fifteenth review

The reviewer read the 100th commit and approved, with two smaller points:

| # | Finding | Answer |
|---|---------|--------|
| 1 | The helper kept a squared distance in a variable named as a distance, where it could be taken for one and compared with a number of cells | It is named as squared, as the engine names `LengthSquared` (`e45eba7`) |
| 2 | Outside the commit: the lint settings' list of what the slave-miner maps read from their shared helper left out one name the helper defines, so either map's script linted alone gave a warning for each use; CI lints all the scripts together and stayed clean | The list names it (`99c8df2`), and each map's script now lints clean alone |

The fifteenth review's summary, written before its fixes:

> 0eb51bb now works out how far to wall from where hemmed-in's island lies, instead of a fixed
> two cells. For the map as it stands it walls exactly the same cells in the same order. For
> any placement it walls every dry cell as near as the island and none farther, so the case
> keeps catching a let-out that skips its water check. luacheck is clean, and the only finding
> is a naming nit.

### The sixteenth review

The reviewer read the fifteenth review's fixes at the branch's 102nd commit, the last before
this report's, and approved, with no point left, blocking or not. The review's summary:

> The sixteenth review covered both follow-ups from the fifteenth. The rename in hemmed-in's
> wall helper changes behaviour not at all (the compiled code is byte-identical).
> `AreaHoldsOre` is added to the slave-miner maps' luacheck globals, which now match the shared
> helper's 24 definitions exactly. Each slave-miner map now lints clean alone as well as with
> the rest (41 files, 0 warnings), and no issues were found.

## Delegation

139 runs went to the three Macs' local models for M4b, from reading the engine for the
design to proofreading this report:

- Qwen4 35B-A3B with a 131K context on the first MacBook Pro, this one: 39;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 72;
- Gemma 4 26B with 8K on the Mac mini: 28.

In the same span of task ids, 0830 to 1028, nine more (0831 to 0833, 0837, 0838, 0840, 0841,
0851 and 0852) were the runner's own, for its PRs, and fifty-one (0916, 0922, 0923, 0926, 0929,
0931, 0934, 0963, 0970 to 0973, 0975, 0979, 0982, 0983, 0986 to 0988, 0990 to 0993, 0995 to
0997, 0999, 1001 to 1013, 1015 to 1022, 1024, 1025 and 1027) are research for M4c and the parts
after it; neither is counted here.

All ran on the runner that went up after M4a (#27 to #32), at the highest effort each model
offers, often several at once on one machine's slots.

What they did:

- **Research, 18.** How the engine and upstream do what the two mechanics lean on: upstream's
  spawner and carrier (0830, 0850, 0855), a transform and its hand-over (0834, 0868), docking
  and a harvester's delivery (0835, 0854, 0867, 0869), a refinery's payment (0836, 0844),
  following a moving target (0839), cash delivery, selling and entering (0842, 0845, 0846),
  the AI's harvester and MCV modules (0847, 0848), and the importer's row kinds (0853).
- **The design, 7.** First drafts of both design notes from my bullets (0843, 0849), the
  grinder's decision records (0860), and, for the fifth review's fixes, the records of engine
  patch 0016 (0949, 0950) and of the riding miner's claim (0951), and the note's paragraphs on
  both (0952).
- **Drafts, 36.** The C# behind the stubs: the grinder's traits and activity (0856 to
  0858), its overlay (0859), the seeking rules, the dock, the walk back, the slave's bond and
  work, the ore search, the parent and the slave's body (0870, 0871, 0873 to 0877, 0879); the
  importer's rows (0866, 0878); the map tools and their tests (0880, 0881, 0883); a rules
  check's test (0882); the maps' cases, eight tasks of two to four cases each and a shared
  helper (0861, 0863 to 0865, 0884 to 0887); a bot module for the slave miner, parked for M5
  with D-072 (0872); for the second review's fixes, the tests of the seeking rules and of the
  load checks (0905, and 0906 in two rounds), and the five new or changed cases (0907 to 0909);
  and, for the fourth's, the tests of the rule that keeps a miner where a deploy brought it
  down (0937) and the seek map's new case and leg (0938); and, for the sixth's, the seek map's
  new case (0964) and one for the slave-miner map, which I stopped before it answered, once the
  case had moved to a lane of its own (0965).
- **Checks, 73.** Ten bug hunts, in the grinder (0862), the let-out (0888), the ore
  reports (0889), the deploy site (0910), the fourth review's rule (0939, 0940), the fifth
  review's fixes (0948, 0954), the activity that now runs the seek's deploy (0957) and the
  riding miner's claim after the sixth review's fixes (0961), of whose points the deploy site's
  search radius and the settle's mark held, while one that found no bug (0954) showed in its
  notes that D-078 claimed more than patch 0016 does; checks of cases against what they claim,
  `slave-miner`'s and `slave-miner-hands`' (0890), the seek map's (0892), `deploy-lacking`'s
  after it was made stricter (0898, 0899), `side-by-side`'s after it was relaid (0900, 0901),
  `grinder-held`'s (0904), the second review's new seek cases' (0913), `miner-ground`'s with
  `grinder-held`'s again (0914), the third review's new seek cases' (0924, 0925), the fourth's
  (0943), those of the fifth's fixes (0955, 0958), the sixth's (0967, 0968), the seventh's
  (0976, 0977), the eighth's (0978, 0980) and the tenth's (0989), and the remade `hemmed-in`'s
  (0994); reviews of the second review's fixes (0911) and two of the third's (0919, 0928);
  proofreads of the design note's changes (0891, 0912), of the docs' changes for the third
  review (0920, 0921), of the note's lists and the commit messages that its fixes changed
  (0930), of the seek docs that the fourth review's fixes changed (0942), of the records and
  note text that the fifth's changed (0953), of the text its later fixes changed (0956, 0959),
  of the sixth's, seventh's and eighth's fixes' messages and text (0966, 0974, 0981) and of
  this report's drafts (0897, 0902, 0917, 0927, 0932, 0935, 0936, 0941, 0946, 0962, 0969, 0984,
  0985, 0998, 1000, 1014, 1026, 1028); and checks of the PRs' bodies (0903, 0945) and of part
  4's against its commits (1023), of this report's account of the second review (0915, 0918)
  and of its seeking paragraph (0933), of the fourth review's commit messages (0944) and of a
  decision record on patch 0016 (0960) against what they describe.
- **This report, 5.** Drafts of "What was built" and of the M4c plan (0893 to 0896), and of the
  failure patterns below (0947).

**In commits: 84 tasks**, named by 102 `Delegated-To` trailers (eleven tasks went into more
than one commit), the report's own commit naming its drafts and the proofreads whose points it
used. Their outcomes: 80 edited and 4 rewritten. Each took one round, but for a proofread that
took three and a test draft that took two. By machine:

- the 131K slot's 26: 25 edited and 1 rewritten;
- the second MacBook Pro's 49: all edited;
- the Mac mini's 9: 6 edited and 3 rewritten.

Of 0907's three seek cases, `no-way-out` was rewritten: it made a plain yarefn where the case
needs one whose slaves can't walk, and watched for a slave to come out before it waited for the
transform, so it could hang. The other two were kept with edits. D-079's draft (0951) gave way
to the record I wrote from the same facts while the model ran; mine read more clearly. On 0965
the model reasoned on through five compactions without an answer while its case moved to a lane
of its own, so I wrote the case myself.

Every line kept from a draft was reviewed, built and tested first.

**Share.** 33% of M4b's counted code lines (1,688 of 5,146) and 25% of its test lines (207 of
814) started as a local model's draft, as measured by `tools/llm/delegation_share.py`: below
M4a's 41% for code, up from its 19% for tests, and below the 70% target, for these reasons:

- **The actors' rules and art** (`yuri-structures.yaml`, `yuri-vehicles.yaml`,
  `yuri-infantry.yaml`, the sequences and the hold's conditions), about 330 lines, are mine at
  0%: they were written against the traits' final fields, which review kept changing, and
  each block names a condition that a lint or a case checks.
- **The maps' own rules and `map.yaml` files**, about 440 lines, are mine too, at 0% or nearly:
  each number in them fixes what a case checks, and they were written with the cases.
- **The core tests are mine**, as CLAUDE.md asks: the payment's, the seeking rules' and the
  stock-take's tests and the importer's slave-miner rows, at 0% to 8%.
- **The money and the scripting properties are mine**: `GrinderPayment`, the arithmetic of what
  each grinding pays, and the five Lua properties, which are small.
- **What the maps, the breaks and the first review led to** is mine: the seven fixes from the
  maps' first plays, four of the five cases made stricter ("Verification") and the first
  review's fixes, about 800 lines in all, written as each was found and checked against its own
  case and break. Of the second review's fixes, about 570 lines, the C#, `SlaveMinerDeploySite`
  included, is mine, and its tests and cases started as drafts. The third and fourth reviews'
  fixes, about 560 lines as they stand, are mine but for 78 lines of unit tests and cases that
  started as drafts (0937, 0938): `SlaveMinerStockTaking`, the one search, the rule that keeps
  a miner where a deploy brought it down and four of the seek map's cases among them, each
  checked by a local model's review, hunt or case check (0919, 0924, 0925, 0939, 0940, 0943).
  The fifth review's fixes, about 640 lines, are mine: the rule that settles only a miner its
  own seek brought down and the mark that tells it so, the activity that runs the seek's
  deploy, the riding miner's claim, patch 0016 and five new cases, each checked by a local
  model's hunt or case check (0948, 0954, 0955, 0957, 0958). The sixth to twelfth reviews'
  fixes, about 610 lines, are mine but for one case that started as a draft (0964): the
  call-off of a seek's deploy for an order queued as the miner turns, the let-out that counts
  no ore under a riding miner, the claim that holds only a cell of resources, a test actor that
  lays ore, five new cases and the queued cases' checks that the miner stays where its move
  ended and, in one of them, deploys there at once, each checked by a local model's case check
  (0967, 0968, 0976 to 0978, 0980). The remade `hemmed-in` and the fourteenth and fifteenth
  reviews' fixes, 85 changed lines, are mine, and a local model's case check found the remade
  case sound (0994).

Where the drafts held, the share was high: of the map tools, `ore_map.py` 89% and
`map_cells.py` 78%; `slave-miner` 50%, `slave-miner-hands` 63% and their helper 67%; the
overlay 84% and the slave's body 80%. It fell where the fixes rewrote a draft: the seek map
23%, `SlaveMinerParent.cs` 37%, the ore search, `SlaveMinerOre.cs`, 59%.

**Failure patterns**, most frequent first:
1. **Wrong points in research, checks and hunts**, each weighed before anything changed. Of ten
   bug hunts, two had a point hold, the deploy site's one in four and the settle's one in
   three, and the rest found nothing that held: in the grinder, 0 of 7 (MBP2, 0862); in the
   let-out, 0 of 5, among them an in-world guard taken for a strand and the documented fallback
   to the miner's own cell taken for a bug (MBP2, 0888); the deploy site's others took a
   comparison of cell vectors for boxing (MBP2, 0910); of the fourth review's rule, one raised
   three points, none sound, taking the riding form's lack of a stock-take for the deploy
   site's (MBP2, 0939), and the other found nothing by reasoning that missed that ore found
   lifts the bars (Gemma, 0940); the settle's other two were on a draft of the claim that patch
   0016 made moot (131K, 0948); and a hunt on the activity that now runs the seek's deploy took
   the engine's wait during a make animation, which only buildings have, for a mark left set
   (Gemma, 0957), and one on the riding miner's claim said that a deploy or a sale leaves the
   claim behind, where the engine takes an actor that it disposes of out of the world, which
   lets the claim go (131K, 0961). Weighing cut both ways: I rejected two points that held, the
   settle's, reasoning that the transform runs in the tick that marks it, which a second
   reading showed it doesn't, and a case check's, that `called-off` could call off the seek's
   move rather than its deploy (MBP2, 0955), which the break meant to show that the case
   catches its bug proved right when the code before the fix passed it. Research answers
   misread the engine in places: the payment said to take the full count and to snapshot its
   modifiers (MBP2, 0844); a sale said to queue nothing (MBP2, 0845); the dock's move result
   read backwards (MBP2, 0869). Case checks took the deployed miner's undeploy, which is how it
   moves on, for a failure (Gemma, 0892), a case's own failure message for its problem (Gemma,
   0914) and a watch's failure branch for its success (Gemma, 0943), and two cells for unequal
   because they are separate objects, where the engine's scripting compares cells by value
   (Gemma, 0967); both of the third review's were wrong, one taking a wait on the deployed
   form's type for a wait on the miner (MBP2, 0924, 0925); three of the four points on the
   cases of the fifth's fixes misread how their polls nest (MBP2, 0955); one on the seventh's
   took a check of the miner's cell for one that could fail as the miner drives, where its
   slaves come out only while it stands (MBP2, 0976); and none of three on the eighth's held: a
   wait it said could run out took 310 ticks of its 2,250, the claim under test keeps off the
   slave it said could go for the ore under the miner, and the slaves it said could be gone are
   cleared in the tick the case finds them all inside (MBP2, 0978). A second review of the
   fixes ran out of answer passes and, on its last, rewrote three files instead of listing
   problems, and its Lua edits broke a case (131K, 0928); a hunt on patch 0016 and the riding
   miner's claim put its reasoning before its answer, none, and ran out of answer passes too
   (131K, 0954). Checks of this report took the head commit the reviewer read for one of the
   fixes and judged by the commits' subjects which decisions they changed (MBP2, 0918), or said
   the code never judges reach by the terrain alone, which the ore search, a file my spec left
   out, says it does (MBP2, 0933); the check of part 4's description rightly found that it left
   out how parts 3 and 4 change part 1's grinder, but wrongly said that a lint fix lay outside
   every item the description lists, where an item's own commit made the fix needed (131K,
   1023). Proofreads were uneven: the whole report's had 4 of its 17 points hold, most of the
   rest counts it got wrong (131K, 0936); the rewritten paragraphs' 1 of 5 (MBP2, 0946); the PR
   descriptions' 3 of 7 (MBP2, 0945); the fifth review's records and note text 5 of 8 (MBP2,
   0953), and the later fixes' 5 of 8 (MBP2, 0956, and again, 0959); the sixth review's fixes'
   messages and text 8 of 8 (MBP2, 0966), the seventh's 7 of 8, the one I rejected having taken
   the deploy's replacing of the miner for a mistake (MBP2, 0974), and the eighth's 4 of 8, the
   others each reading a word as pointing at a second thing where only one fits (MBP2, 0981);
   this report's later passages 7 of 8 (MBP2, 0962), 6 of 8 (MBP2, 0969), 8 of 8 (MBP2, 0984),
   3 of 8, the others misreading clauses whose subject is plain (MBP2, 0985), 5 of 7 (MBP2,
   0998), 4 of 4 (MBP2, 1000), 3 of 6, the others misreading pronouns that have one antecedent
   (MBP2, 1014), 1 of 1, though its fix read the sentence the wrong way (131K, 1026), and 1 of
   1, though its fix would have left a preposition hanging (131K, 1028); the design note's 2 of
   7, two of the others rejected because my own spec wrongly said the note uses no contractions
   (MBP2, 0891). Most rejected points misread a rule, took an aside for a contradiction or
   asked to change a reviewer's quoted words.
2. **Code drafts that would not build.** A `using` of a namespace that doesn't exist (Gemma,
   0856); a field declared with a constant as its type (MBP2, 0859); a readonly field set in
   `Created` and a public override of a protected method (131K, 0871); a property that doesn't
   exist (MBP2, 0873); a base constructor called with the wrong argument (MBP2, 0879); a call
   to an undefined Lua function (131K, 0885); test cases' arguments passed one by one where the
   tests take tuples, with the actor a miner turns into put among its fields (MBP2, 0906, fixed
   in its second round); and a stray file-name comment above a file's header, which the header
   check refuses (MBP2, 0876).

3. **Logic errors in code drafts**, each caught in review before it built: the grinder and the
   unit passed to `Accepts` swapped (MBP2, 0857); in the parent, a field never set, a range
   rule dropped, a deployed form stalled without ore in its slaves' reach, an undeploy without
   a guard, a respawn of zero never refilled and a double let-out on a sale (131K, 0877); a
   range measured from the centre where the move measures to the edge (131K, 0871); and a test
   whose slaves lacked the store their harvester needs, so the rules refused every case before
   it ran (MBP2, 0882).
4. **Test-map cases that would not have tested what they said**: passengers made outside the
   world before they were loaded (131K, 0861); a wait on a slave that took one still inside its
   miner (131K, 0884); slaves cleared after their miner, which freed them first (131K, 0886); a
   case that made a plain yarefn where it needed one whose slaves can't walk, and could hang on
   a watch begun before the transform it waited for (131K, 0907); and a new leg that took the
   place of the watch it was meant to follow, dropping that check, beside a watch that would
   have failed on correct code, since a lone cell of ore holds a single load (131K, 0938).
5. **Tests that misread the code under test**: refusal cases built on a map header of zero
   sizes, and the model's reasoning left in comments (Gemma, 0881, rewritten); header sizes and
   an off-map position wrong (Gemma, 0883).
6. **Docs drafts**: the grinder note's first draft garbled sentences and implied cases the
   design rules out (131K, 0849, rewritten); the slave miner note's draft (0843) and three of
   this report's (0894 to 0896) broke the width rule, and those three ran out of answer passes
   on it, though their last answers were usable; a draft of the M4c plan repeated its first
   bullet word for word (MBP2, 0893); a draft of this list kept a count that its own additions
   made wrong and put a style slip among the build failures (MBP2, 0947); a record of engine
   patch 0016 never came back in a record's form and ran out of answer passes, though its
   second run did (MBP2, 0949, 0950); a record of the riding miner's claim had a comma splice
   and a claim with no clear referent (Gemma, 0951, rewritten); and the note's paragraphs on
   both called the miner riding where the note's lists say undeployed, and gave an edge case a
   circular reason (131K, 0952).
7. **Costly runs.** Four 8K runs on Gemma outgrew their window again and again: a study of the
   harvest loop (0867, 27 rounds, 13 compactions), the seek map's check (0892, 23 rounds, 11
   compactions), the check of the fourth review's cases (0943, 22 rounds, 20 compactions) and a
   draft of a case, stopped without an answer (0965, 11 rounds, 5 compactions).
8. **Style slips.** A draft of three unit tests put a stray `[Test]` above the `[TestCase]`
   lines of one, with no blank lines between the tests (MBP2, 0937).

## Known gaps

- **Buildable in M4c.** The grinder, the slave miner and its deployed form exist only on test
  maps until M4c gives the Yuri side its buildings and the sidebar; their cameos, the AI's
  build lists and their place in a skirmish come with it.
- **The AI's miners and two sounds in M5 (D-072).** The AI's count of slave miners has a value
  per difficulty, and the bots get their difficulties in M5, with a bot module of ours that
  keeps the count; until then the test AI builds the deployed form as its refinery, and the
  miner seeks ore by itself. The sound of slaves going free and a slave's voice while it works
  name entries of the original's sound list, which no importer reads yet.
- **A deploy refused while a slave works on the footprint (D-074).** A slave that walks back
  with a load across the cells that the deployed form would stand on, or unloads on them,
  still refuses a player's deploy order given then, so the player has to give it again, as
  with any blocked deploy. The miner's own seeking calls its slaves in while it drives, so it
  deploys where it stops.
- **Choices ModEnc doesn't settle**, each recorded in a design note and a decision record: a
  transport's passengers put out before it is ground (D-065); a computer player paid a unit's
  whole cost (D-067); a grinder that can be repaired only while damaged, so that a click on a
  whole one sends an engineer in (D-069); the slave miner's seeking beyond the keys ModEnc
  names (D-071); where slaves go when the miner is sold or changes hands (D-073); where a slave
  comes out (D-074); and a slave that takes no order while enslaved (D-076). M5's faithfulness
  pass compares each with the original.
- **No transport takes the slave miner until M5 (D-077)**, as "What was built" says.
- **A riding miner whose seek finds no site waits (D-071).** Once it has left every site in
  reach without its slaves finding ore, it stands where it is, and its slaves go out once if
  ore lies within their scan. Ore that comes free by a site it left, as when its walls go,
  draws it again only once a slave finds ore or a player's order sets it going.
- **A miner its seek brought down to gather doesn't move up (D-071).** Where a miner's own seek
  brought its deployed form down by ore that the form would move up to at once, the slaves
  walk to that ore until they find none, farther than they would walk from a miner standing
  by that ore, for the reason "What was built" gives.
- **Whether the AI grinds** is the grinder note's open question: nothing describes what the
  original's AI does, and M4b leaves it out. PLAN.md gives M5's bots the grinder.
- **The importer reads no `BaseNormal`** for any building yet; M4c, which brings the side's
  buildings, makes it read it.
- **C# coverage is unmeasured**, as in M4a: measuring it needs a coverage collector, which is
  a download that Wenbo hasn't approved. The C# that M4b adds is covered by its unit tests and
  the five maps' cases instead.
- **One case has no break of its own**: `released`, which runs `taken-over`'s code the other
  way ("Verification").
- **Two fixes have no case of their own**: the take-in of a slave on the tick its miner
  deploys, which a script can't time a slave's walk back to, and the seek's deploy only on
  arrival, since whether the deployed form could stand where a blocked move ends depends on
  its footprint, which no committed map may encode ("Independent review").

## Pull requests

M4b goes up as four stacked PRs, since its code came to more than twice the 3,000 lines that
CLAUDE.md allows a PR. The counts are changed lines, added plus removed, from `git diff
--numstat`; the test maps' generated `map.bin` files are left out, and the engine patches count
as code but their README as docs.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|------|
| Part 1 | `m4b-1-grinder` → `main` | 16, `ae45966` to `0588ef6` | 1,706: Lua 601, C# 516, YAML 319, Python tests 87, C# tests 83, TOML 57, Python 35, `.luacheckrc` 8 | 505 |
| Part 2 | `m4b-2-slave-miner` → `m4b-1-grinder` | 22, `6f11be6` to `04bca23` | 2,757: C# 1,277, Python tests 490, C# tests 379, YAML 262, Python 243, TOML 81, engine patch 25 | 249 |
| Part 3 | `m4b-3-slave-miner-maps` → `m4b-2-slave-miner` | 37, `d7b96f5` to `274b091` | 2,627: Lua 1,689, C# 475, YAML 256, C# tests 149, engine patch 20, `.luacheckrc` 15, Python 13, Python tests 10 | 392 |
| Part 4 | `m4b-economy` → `m4b-3-slave-miner-maps` | 28, `b6d93d4` to this report's | 1,939: Lua 1,044, C# 528, C# tests 182, YAML 145, engine patch 32, `.luacheckrc` 8 | 399, and this report |

Part 1 holds both design notes and the grinder whole: its traits, activity and payment with
their unit tests, the importer's rows, the actors' rules and art, the overlay, the Lua
properties and its two test maps. Part 2 holds the slave miner: engine patch 0014, its traits
and activities with their unit tests, the importer's rows, the map tools and the actors' rules
and art; no test map uses them yet. Part 3 adds the slave miner's three test maps and what
they, the breaks and the first two reviews led to: six of the seven fixes ("Verification"), the
seventh, the deployed form's terrain types, being in part 2's rules; engine patch 0015; the
stricter cases; the two reviews' fixes, among them a unit stepping back out of a grinder held
as it goes in and the deploy site's rule; D-074 to D-077 and the docs. Part 4 holds what the
later reviews led to, each fix with its cases: the stock-take's distances split out, a site
where the slaves would only gather, the sites a seek has left, barred to it until the slaves
find ore, the grinder's cursor for a slave at work, the rule that keeps a miner where its seek
brought it down to gather, engine patch 0016, the riding miner's claim on the ore under it and
a let-out that no longer counts that ore, an order queued behind a seek taking over from it,
even as the miner turns to deploy, and the activity that runs the seek's own deploy;
`hemmed-in` made over, after the last play of every break found that the case no longer tested
the let-out; and this report. Parts 3 and 4 change part 2's traits and rules and part 1's
grinder, so the four are meant to be merged together, in order.

## Next: M4c plan

M4c is the Yuri side itself, the small part that M3c's report planned: the thirteen rows with
no new mechanic (`YuriCountry`, `YURI`, `YURIPR`, `YENGINEER`, `LTNK`, `PCV`, `YHVR`,
`YACNST`, `YABRCK`, `YAWEAP`, `YAYARD`, `YATECH`, `GAFWLL`), with the sidebar and chrome
boilerplate. It is mostly YAML: each actor inherits the shared templates, and its numbers come
from Wenbo's rules through the importer.

- **The side.** Its country and side entry, its sidebar and chrome, and its cameos from
  Wenbo's art; the construction yard, barracks, factory, naval yard, tech centre and wall; the
  engineer, the light tank, the MCV and the hover transport; and Yuri and Yuri Prime, whose
  control M4a built, on the side at last.
- **What becomes buildable.** What M4a and M4b built for test maps only: the Mastermind, the
  psychic tower and the dominator, and the slave miner, its deployed form and the grinder, each
  with its cameo and its place in the AI's build lists. The AI's count of slave miners and
  these units' sounds wait for M5 (D-072).
- **The importer** learns the building keys it reads for no building yet, `BaseNormal` among
  them.
- **What M4a left:** the survivors of a destroyed dominator, once the side's infantry exists.

Every row gets a test map. The rows without a mechanic of their own can share one map that
builds the side from its MCV: each building placed and each unit made, the engineer taking a
building, the MCV deploying and undeploying, and the hover transport carrying infantry over
water. Each case is checked against a break of what it tests, as M4a's and M4b's were.

M4c keeps `/effort max` on Opus 5.5, PLAN.md's setting for M4.
