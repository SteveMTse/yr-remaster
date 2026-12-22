# M4g — the Yuri side, part g (effects left behind): report

**Branches:** `m4g-1-berserk-gas`, `m4g-2-virus-cloud`, `m4g-effects` · **Claude Code setting:**
Opus 5.5, max · **Date:** 2026-12-19

Written on 16 December; the later reviews, their fixes and the last runs are of 18 and 19 December,
after a pause in which only the local models worked.

## Summary

M4g is the last of M4's seven parts, one of the five that Wenbo asked on 16 December to run beside
M4d (D-087): three mechanics of the Yuri side that each leave something behind which changes what
happens around it. Each was designed first, in a note of its own:

- **the chaos drone's berserk gas** (`caos`, `docs/design/berserk-gas.md`): the units it reaches
  take no orders and attack whatever is nearest, their own side included, for a time that the gas's
  damage and their armour decide;
- **the virus's poison cloud** (`virus`, `docs/design/virus-cloud.md`): a soldier whom the virus's
  poison kills leaves a cloud of gas where he fell. Its puffs drift with the wind, hurt whatever stands
  in their cell, whoever owns it, and leave late puffs behind when they end;
- **the floating disc's drain** (`disk`, `docs/design/disc-drain.md`): a disc that hovers over a
  drainable building takes its owner's money for the disc's owner, puts its owner out of power, or
  stops the building itself for want of power, for as long as it drains.

Nothing upstream does any of this. The C# is ours:

- `BerserkWarhead`, whose damage is a time, grants a unit the berserk condition, and `Berserkable`
  picks a target for it whoever owns that target while the condition holds (D-120, D-121); `AreaFire`
  bursts the gas at the drone's own cell; the lint `CheckBerserkActors` checks what both need;
- `SpawnGasWarhead` releases the cloud's puffs, each a `GasPuff`, a world effect without an owner
  (D-122), and `CellDamageWarhead` hurts every actor in a puff's cell and no other (D-123);
- `DrainWarhead` drains the building that a disc fires on, only from over it (D-124), and
  `Drainable` keeps each disc's hold, pays and cuts the power without cutting a longer outage short
  (D-125);
- `WithSpinningVoxel` turns the disc's dome, and `CompletesNormalsPalette` lights the voxels whose
  normals the engine's table leaves out (D-061).

The importer gives each its numbers, its targets and its art from the game's files (D-126, D-128), and
reports a type that inherits a template which its own section asks not to have (D-129).

Three new self-checking maps play 53 cases: `berserk-gas` 23, `virus-cloud` 11 and `disc-drain` 19;
`slave-miner` has two more. Forty-two breaks were made for them, and each is caught. Every self-checking map
of the mod has been played once on M4's whole stack, 49 maps with 540 cases, and all passed ("Every map of
the mod").

It comes to about 8,900 changed lines of code, tests, rules and maps, where M3c's plan gave each part
of M4 about 3,000, so it goes up as three stacked PRs, one for each mechanic ("Pull requests").

## Acceptance

PLAN.md's acceptance for M4 is checked once its last part is on `main`. Where M4g stands:

| Criterion | M4g |
|-----------|-----|
| Every Yuri row of FEATURES.md done, with a test map | M4g's three are: `CAOS` (`berserk-gas`), `VIRUS` (`virus-cloud`) and `DISK` (`disc-drain`). Each row says what M5 still brings, their voices and sounds first |
| `make check` and `make test` pass | Yes, CI's own targets at the last commit of each part, with the placeholder import that CI uses; the YAML check also with the real import ("Checks") |
| Yuri against the Allies and against the Soviets, AIs on all sides, thirty minutes without an exception | Once M4's parts are on `main`; `skirmish`, twenty minutes of four AIs, passes on this tip |
| Screenshots of each superweapon and of mind control at work | Not M4g's, which adds no superweapon; its own effects are under "Screenshots" |

## What was built

### The berserk gas

**Berserk is a condition (D-120).** The drone's weapon, `ChaosAttack`, bursts at the drone's own cell
through the `AreaFire` projectile, so attacking and deploying gas the same ground. Its `Berserk` warhead
is a spread warhead whose damage is a time: each unit in its spread gets `ExternalCondition@berserk`
for that many ticks, scaled by falloff, by its armour and by its own damage modifiers as damage would
be, so that what keeps damage off a unit, such as the iron curtain, keeps the gas off. It never touches
a unit of the firer's player, nor one without the condition to take: a unit that the game's files make
immune, a building. A second gassing leaves the longer of the two times (D-121).

**The drone aims only at what its gas can send berserk.** The engine fires a weapon at whatever the
weapon's own target types take and never asks its warheads, so the weapon is valid against one type
alone, which only units that can go berserk carry.

**What a berserk unit does.** `RejectsOrders@berserk` refuses every order, from players and bots alike.
`Berserkable` overrides the unit's auto-targeting: when idle it picks, every few ticks, what the unit
would attack if all were enemies, by its own target priorities, then the nearest, then the lowest actor
id, so that no order of the actor map decides; types marked `BerserkFriendly` are spared. The unit is
tinted. Going berserk and coming to its senses both stop it as a stop order does. A harvester then goes
back to its search for ore, and a slave to its miner.

**In the air and held.** A unit that a temporal beam holds takes no gas, and one held while berserk
stops attacking while its time runs on. A tank that a tractor beam lifts is no target for the drone and
takes no gas; a berserk one fires from the air and takes none of the orders that a lifted tank otherwise
takes.

**The drone** (`caos`) attacks the enemies that come within its reach; deploying fires the same gas at
once, as upstream's `yuri` fires his wave, with the gas's reload as the deploy's cooldown.

### The poison cloud

**A soldier whom the poison kills leaves a cloud.** The virus's weapons kill with the damage type
`VirusDeath`; every soldier fires `VirusCloud` where he fell on a death of that type. The cloud's gas
kills with the same type, so a soldier it kills leaves a cloud too.

**Puffs are world effects without an owner (D-122).** Each lives its time and a bonus drawn from the
shared random, moves every tick by the wind's step and a drift of its own, and hurts its cell every few
ticks with the world as the attacker, as upstream's radiation does, so no player gets its kills. One
that ends leaves a late puff; one that drifts off the map ends without. `GasPuffMotion` holds the
arithmetic, with NUnit tests.

**The gas hurts its own cell (D-123)**, every actor in it by its armour's share, the virus's own side
included, but for a type immune to poison, which the puffs' weapons don't take for a target.

### The disc's drain

**The disc is a hovering aircraft (D-127)**, as upstream's Kirov is, built by the Yuri war factory. Its
laser attacks units, aircraft and the buildings it can't drain; its drain attacks only those it can, so
an order to attack one drains it.

**It drains from over the building (D-124).** The drain reaches less than half a cell, so the engine's
attack moves the disc over the footprint before it fires, as the original's hovering does.
`DrainWarhead` drains only while the disc is over one of the building's cells, those that units drive
over included, for a window of twice its reload.

**A drained building keeps each disc's hold** (`Drainable`), and lets go at once of a disc that dies,
leaves the world or changes hands; a building that changes hands or is held by a temporal beam lets every
disc go. While a disc holds it:

- a refinery's owner pays the disc's a set amount every few ticks, or what he has if less;
- a power plant's owner is out of power, but never for less than an outage already running has left, so
  a spy's isn't cut short (D-125);
- any other drainable building goes without power itself, as if its base were low on it: a drained Tesla
  coil stops striking, unless its troopers charge it.

### The importer

- **The gas**: its weapon's damage becomes its time and its warhead's armour shares scale it; a removal
  row takes `^Berserkable`'s traits from the types immune to psionics; `[[flag_inherit]]` rows mark the
  types that berserk units spare; and the gas's reload becomes the deploy's cooldown.
- **The cloud** (D-128): a `[[gas]]` row follows a rules key to the virus's death animation, the particle
  that spawns and that particle's next, and writes their counts, lives, pulses, frames, damage and the
  wind's step (`particles.py`). A row whose weapon our rules lack is reported, and so is a life or a
  pulse that the gas would refuse. `[[flag_inherit]]` rows give `^PoisonImmune` to the types immune to
  poison.
- **The drain**: a `[[flag_inherit]]` row gives `^Drainable` to the buildings that the game's files mark,
  and a `[[drain]]` row writes what each gives: money, its owner's power or its own.
- **The animations** (D-126): `[[effect]]` rows follow a rules key to each of the three effects'
  animations and write their sequences into the git-ignored `sequences/imported/effects.yaml`. CI gets
  placeholders, as for the other imports.
- **Templates and heirs** (D-129): a template that a row gives a type reaches whatever inherits that type in
  our rules too. The import reports an heir whose own flag asks for none, and the rules diff then wants a
  reason.

The disc's drain reach is the only number of its weapons that isn't imported (D-124).

### How they look

Nothing that a test map checks tells how an effect looks, and four faults showed only in the frames:

- **The disc was an empty ring.** Its dome is a voxel of its own, the original's turret, which our rules
  left out. `WithSpinningVoxel` draws it and turns it all the time, as the original turns it.
- **The dome had black specks.** Red Alert 2's table of voxel normals ends with the same normal once more
  than the engine's copy does, and a voxel that uses that last one got the ambient light alone (D-061).
- **A building hid the disc that drained it**: the engine hides what is behind a building, however high it
  flies, and a disc over a building's middle is behind its front walls. The disc flies as high as upstream's
  Kirov now, which draws it clear above most buildings; one that rises higher still hides a part of it. Its
  selection box also fits what is drawn.
- **The ground cut off the lower part** of the virus's burst, its clouds, the gas's wave and M4e's mutation: an
  effect is drawn at one depth, its cell's middle or a little nearer, and the ground in front of that is nearer
  still. The burst and the mutation stand nearer the viewer now, as upstream's explosions do, and the clouds and
  the wave lie on the ground. The price is upstream's explosions' too: behind a low building or a cliff, what
  rises high enough in the burst or the mutation shows over it.

## Known gaps

- **Choices where the original's answer is unknown**, each in its design note for M5's comparison: a
  second gassing keeps the longer time; berserk units chase a target out of their reach, as an attack
  order does; the units that a berserk unit attacks don't fire back if it is their own side's; whether the
  drone fires on its own, as ours does; whether its gas reaches a helicopter on the ground, a dolphin or a
  giant squid, which ours spares; one late puff for each that ends, where ModEnc's note on smoke says two;
  clouds that appear as the death animation starts; and an outage that ends within a window of the last
  drain, not at once.
- **A full cloud, not one puff**, for a soldier whom the original marks as not human or who dies in the air.
- **The gas's spread and falloff** are ours until M5, as the psychic dominator's are; the import gives its
  time and its armour shares.
- **The disc's flight** is ours until M5c maps the original's jumpjets: its speed, its height and how fast
  it climbs. So is how it looks as it falls.
- **The disc's laser** draws a plain beam. The original first draws a ring of light around the disc; M5 adds
  it with the other beams' looks.
- **Voices and sounds** are upstream's until M5 maps the original's. A soldier whom the virus kills falls
  without a cry.
- **The gas scores nothing:** no player gets its kills, as upstream's radiation gives none.
- **`drone-test.lua`** holds helpers that maps without a drone load too; M4's wrap-up gives them a script of
  their own, once every map that uses it is on `main`.
- **C# coverage is unmeasured**, as in M4a to M4f: it needs a coverage collector, a download that Wenbo
  hasn't approved. The pure logic (`GasPuffMotion`, `DrainHolds`, the gas's `PuffLife` and `PuffStep`, the
  completed table of normals) has NUnit tests of its own, as have the lints and the checks of the rules;
  `TimedHolds` is tested through the two classes that stand on it, `DrainHolds` and `ErasureProgress`, and
  has had tests of its own since; the traits are covered by the maps' cases.

## Verification

### The test maps

Each map plays itself and checks what it sees, case after case: a case places its units in a lane of its
own, and its verdict starts the next one, so a failed case stops the later ones. Every map pins the
numbers that its cases count on, so that no case depends on the import.

- **`berserk-gas`, 23 cases.** A gassed tank turns on its own side. The drone's own side, a tank immune to
  the gas and a building are unaffected; an ally's tank is not. Berserk ends when its time runs out, and
  the tank fires no more; a longer second gassing extends it, and a shorter one leaves it. Berserk units
  spare a type marked for it, and an unarmed bus harms nothing. Berserk outlives its drone and survives
  mind control, while a tank that Yuri holds for the drone's side is unaffected. A temporal beam's hold
  keeps the gas off and pauses a berserk tank. The soldiers in a gassed bus are untouched. The drone's
  deploy sends a tank berserk as its attack does. A chrono miner goes back to work. A tank whose armour the
  gas gives no time, and one under the iron curtain, obey on. A drone left to itself bursts its gas beside
  neither an immune tank nor a sentry gun, but at once for a tank farther off; nor under a tank that a
  tractor beam holds in the air, which the gas spares; and a berserk tank in the air fires on and takes no
  order.
- **`virus-cloud`, 11 cases.** A soldier whom the poison kills leaves a cloud, each puff of which hurts the
  soldier beside him, and one killed otherwise leaves none. The cloud hurts the virus's own side, a soldier
  it kills leaves a cloud of his own, a tank the poison kills leaves none, and one in the cloud takes its
  armour's share. The cloud spares the next cell, and a wind blows it downwind and never upwind. Late puffs
  take over when the cloud's end, and once they end nothing is hurt. A bus in the cloud is hurt, its
  passengers not; and a soldier immune to poison is spared beside one who isn't.
- **`disc-drain`, 19 cases.** A disc drains a power plant, and its owner's power goes out; a refinery, and
  its owner pays the disc's. Its laser spares what it drains, and burns a tank and a building no drain
  takes from. A drain from beside the building takes nothing, and one from over a yard that units drive
  across drains. Two discs are each paid, and a poor owner pays what he has. The outage ends within a
  window of the last shot. A disc that dies or that Yuri takes lets go, and so does a refinery that an
  engineer takes. A spy's longer outage runs its course. A plant that a temporal beam holds can't be
  drained, and a refinery that one takes hold of mid-drain pays nothing more. An ally's plant is drained
  only when forced; a building drained for both gives both. A drained Tesla coil stops striking and starts
  again once the disc lets go, and a charged one strikes on.
- **`slave-miner`, two new cases, and one of `slave-miner-hands` that now checks more.** A slave that was
  berserk, one whose berserk ended as it unloaded and one whose miner a temporal beam held as it unloaded all go
  back to their miner's work and come in when it calls.

### What the maps found

Each was fixed before its map's commit:

- **A berserk tank's turret fired on after its time ran out**, on its own side's tank: a cancelled attack
  leaves a turret its target. `Berserkable` now stops the unit as a stop order does.
- **The bystander of `kill-leaves-cloud` died with the soldier whom the virus shot**, since soldiers that a
  script creates in one cell all stand on one spot. The map gives each a spot of his own, as soldiers who
  walk into a cell stand.
- **A disc that the script took off the map went on draining**, and a drone under orders went on gassing:
  the scripting API's `Destroy` only queues the removal behind what a unit is doing. The maps' `Remove`
  now stops it first. A disc turned on another target has to be stopped first for the same reason.
- **The disc map hung on the imported file** once it ran on the whole stack: it left its Tesla coil's bolts
  their imported pause, and with it whether a disc lived to finish. The map pins the pause now.

### Breaks

A script of mine plays a copy of a map once for each break, rules appended to the map's own that break what
one case checks. That case must fail with a reason of its own, not as one that never ran, and the cases
before it must still pass. All 42 were played on the part's last C# code, and all 42 are caught. What changed
after the first of these runs is how deep the effects are drawn, and numbers and waits that the maps now pin.

Nine got away at first, and the fault was never the game's but the break's or the map's:

- two breaks gave a field an empty value, which MiniYAML reads as no change;
- one armed a bus without telling it what to shoot at;
- three left a safeguard in place that does the job alone: a held tank takes no damage whatever its target
  types, its turret is paused beside its weapon, and a held plant refuses a drain itself;
- the map had left the sentry gun's armour to the import, which the case now pins;
- two of the disc map's cases looked after four seconds whether a drain had come. That was enough until the
  disc began to fly above the buildings, and then both passed whatever the rules said. They now wait as long as
  the cases that do see a drain; one of the two breaks is also among the three above;
- the last is the slave's, below.

Corrected, each is caught:

- **`berserk-gas`, 20:** a tank without `Berserkable`; gas that spares allies, or that reaches the immune
  tank, the sentry gun or a tank in the air; gas that lasts half as long again, that no berserk tank takes
  twice, or that replaces a longer time; berserk units that spare nothing; an armed bus; a tank that comes
  to its senses under control; a held tank that stays a target, or that fires on; soldiers berserk from the
  start, which shows that the check of a bus's passengers can fail; a deploy that grants another condition;
  gas with a share for every armour; an iron curtain that lets damage through; a drone that aims at all that
  is on the ground, or at what is in the air; and a berserk tank in the air that takes an order.
- **`slave-miner`, 1:** a slave whose harvester searches for ore on its own. Since the fourth review's fix the
  code drops such a search, so the rule's break alone does nothing any more: the break takes out that fix too.
- **`virus-cloud`, 10:** no cloud, or one for every death; gas that kills with an ordinary death; a tank that
  leaves a cloud; puffs that hurt every armour alike, or that reach the next cell; no wind; no late puffs,
  or late ones that outlive the cloud; and an immunity by another name.
- **`disc-drain`, 11:** a plant's drain that cuts no power, a refinery's or a barracks' that moves no money;
  a laser that takes a drainable building for a target, or that reaches only the air; a drain that holds
  twice as long; a held plant that stays a target, a held refinery that goes on paying; an ally taken for a
  target unforced; a drained coil that keeps its power, and a charged one that stops.

**Cases that only the game's code decides**, since no rule can fail them without failing an earlier case:
the drone's own units and those that Yuri holds for its side, a drone that dies, a bus's passengers, the
miner back at work; the cloud that hurts the virus's side, and its bus's passengers; the drain from beside a
building and from over its yard, two discs, a poor owner, a disc that dies or changes hands, a building that
does, and a spy's outage. Three cases were also played on the code before their fixes, and fail there for their
own reasons: the disc over the yard drained nothing, and neither of the two slaves interrupted as they unloaded
ever worked again.

### Every map of the mod

M4e's and M4f's reports left one run to this one: every self-checking map of the mod, once, on the tip of
M4's stack, with M4d, the first parts of M5, M4e, M4f and M4g in it and the real import. It ran at `08b45991`:
49 maps, 540 cases, all passed. The commits after it change how effects are drawn, the disc's height and how far
it looks for enemies. So the eight maps in which a disc or one of those effects appears were played again after
them, at `d7806301`: `disc-drain`, `berserk-gas`, `virus-cloud`, `genetic-mutation`, `yuri-infantry`,
`yuri-only`, `yuri-units` and `skirmish` all pass. `disc-drain` was played once more with its longer waits, the
last change to it, and passes.

### Checks

**At the last commit:**

- CI's own targets with the placeholder import, warnings as errors: `make check` and `make test` are clean,
  and 767 C# unit tests of the mod, 125 of the Metal renderer and 223 in Swift pass. The same targets
  pass at the tips of parts 1 and 2 (680 and 731 tests of the mod);
- the YAML check on the real import: clean;
- `pytest`: 3,074 passed and 1 skipped in a checkout cleaned of every ignored file; the ten tests of the
  macOS dev app, most of which need a built engine and all of which CI's Linux skips, pass here too. Line
  coverage is 99% on `tools/` (8,630 statements, 24 missed) and on `tools/import/` (4,532, 8 missed);
- `ruff check`, `ruff format --check`, `mypy --strict` and `luacheck`: clean. No shell script changed;
- the rules diff of M5a on the real import, which M4g's types pass through for the first time: nothing is
  unexplained. Its first runs found faults that no map had shown: a flag that no row read, and a number of ours
  that stood in the import's way. [The public report](fidelity.md) has the tallies.

**Every commit** was built with warnings as errors and unit-tested, and its YAML, Lua and Python were
checked, as it was made or in a clean checkout. One slip: `bac4f73` took the executable bit from
`rules_from_ini.py`, which later commits give back.

### Screenshots

A capture script plays each map with the game's own renderer, then its replay, and saves a frame every 50
ticks, in `build/screens/`, which git ignores: they hold the game's art. I looked at close-ups of each effect
and of the disc. These show what the maps check:

- `m4g-ground/berserk/tick-1260.png`: the drone's gas spreads as a whole ring on the ground, and the tank in its
  middle turns red;
- `m4g-ground/virus/tick-370.png`: a soldier's cloud lies beside the one whom it hurts;
- `m4g-tip/disc/tick-3000.png`: a disc, its dome in place, drains a refinery from over it, as an engineer walks up
  to take it.

## Independent review

Each round was the `code-reviewer` agent's, on the branch's whole diff. Every finding below is fixed unless
it says otherwise.

**Rounds 1 and 2, 16 December**, before the pause, found four blocking faults and sixteen others. The
blocking ones were in the disc's map: its sentry gun lacked the freeze gate that the lint asks for, a
refinery couldn't take the temporal beam's condition, a case could never pass because its weapon landed
where no actor is, and no run had yet shown the maps passing with the first round's fixes. Of the others,
these changed the game: a harvester that stood idle for good once its berserk ended; a refinery held
mid-drain that went on paying; gas that went through the iron curtain; and `Berserkable`, which ticked every
unit of the map to count down.

**Round 3, 18 December**, by a reviewer who hadn't seen the code: three blocking findings and eleven others.

- **The drone aimed at what its gas can't touch** and stayed there for good, though the design said it never
  would: the engine doesn't ask a weapon's warheads. No map showed it, since each forced its attack.
- **A gassed slave left its work for good**, through the second round's fix for harvesters, and its slave
  miner could wait for it forever.
- **The report claimed that all three maps passed on the final code**, which nobody had seen. They have been
  played since, every break too, and this report says only what the logs show.
- Among the others: a disc that came to rest over a building's yard drained nothing; the bot sent its discs
  out with the ground squads; the importer's tests missed four faults put into its wiring; and two lists of
  holds did one job, now `TimedHolds`.

**Round 4, 19 December**, again by a new reviewer: one blocking finding and six others.

- **A slave whose berserk ended as it unloaded never worked again**: the engine's dock sequence, cancelled,
  queues a search that never ends. The same happened on `main` to a slave whose miner a temporal beam held.
- **A drainable building that is neither a refinery nor a power source** was drained for nothing. It now goes
  without power itself, as ModEnc describes.
- The importer reports a gas row whose weapon is missing, and an heir that a template reaches against its own
  flag. `[[missile]]` and `[[general_weapon]]` rows with a missing weapon stay counted among those that the
  mod doesn't have yet: their keys then show as unapplied in the rules diff, which asks for a reason.
- The maps repeated `^Berserkable` by hand for a reason that wasn't true, and the notes, STATUS and FEATURES
  lagged the code.

**Round 5**, on the last C# code: nothing in the code, the rules, the importer, the tests or the maps held the
branch. Two commit messages said more of the game's files than D-130 allows, so the last seven messages were
written anew, their contents unchanged, before anything was pushed. The other points were words: this report and
the notes claimed too much about the breaks, the maps' numbers and the disc's height, and didn't tell what
drawing an effect nearer the viewer costs. One map's number changed, and a bolt that had left its strength to the
import pins it now. The only change since is in the disc's map, where two cases wait longer ("Breaks"). The
round's summary, with both messages reworded:

> 1. The fifth review read M4g whole at its last commit; the fourth review's findings are closed in the code.
> 2. Part 1: a gas sends units berserk through a timed condition; they refuse orders and choose targets whoever
>    owns them.
> 3. Part 2: poison clouds are world effects without an owner; they drift by the wind and the shared random and
>    hurt only their own cell.
> 4. Part 3: the disc's drain keeps one account of who holds a building and until when, and lets go on death,
>    capture, mind control and freezing.
> 5. The simulation uses integers, the shared random and ordered lists only; the two new drawing traits keep no
>    state in it.
> 6. At the last commit CI's targets pass (767 C# tests of the mod, 125 Metal, 223 Swift); the YAML check and rules
>    diff on the real import are clean.
> 7. The diff holds no game data.
> 8. Known price: an effect drawn nearer the viewer shows over a low building or cliff just in front of it, as
>    upstream's explosions do, the soldier's mutation somewhat more.

**The local models' reviews.** Thirty-six runs checked the code, the notes and the maps before the first
round, each point weighed against the code before anything changed. Of about 140 points 22 held. One (4056)
named the fault in the disc's map, a disc taken off the map that goes on draining. The others led to an import
that leaves out an amount the drain would refuse; a puff's life as a function of its own; a harvester that can't
move and so isn't sent to search; cases for a gassing of no time, for the new owner of a taken refinery and for
the refinery that the disc Yuri takes was draining; and tests of some fifteen edges that nothing pinned, seven of
them kept as one run wrote them (4075). The rest misread the code or asked for what the engine already does.

### The pull requests' reviews

On 19 December 2026 each of the three pull requests was read once more by a reviewer of its own. Part 1's was
approved; parts 2 and 3 needed changes. The branches were pushed by then, so the answers go up with those to
the rest of the stack, in pull requests of their own on top of it.

| Part | Finding | Answer |
|------|---------|--------|
| 1 | A unit that never looks for a target by itself, as the terrorist, stood still while it was berserk | It attacks what upstream's armed units would; `picks-without-priorities` |
| 1, 2 | On a high bridge the gas burst and lay on the ground beneath it, and hurt whoever stood there | Both lie on the surface they come down on, deck or ground (`Surface`), and the dominator's wave takes units on a deck as it does those on the ground; four cases on bridges. They showed that the engine itself sets a unit that stops on a bridge on the ground beneath it, which an engine patch mends (D-136) |
| 2 | The comparison of the rules left the gas out: it ran all of the import but that step | It runs the import as a whole now, so no step can be missing |
| 3 | Several discs over a small building pushed one another off it, so it went on working for much of the time | Discs may hover over one another; `group-keeps-coil-dark` |
| 3 | A disc told to move and attack never gets past a building that it can drain | Meant; the note says so |
| 3 | The note promised the drain's animation only over a drained building | Corrected: it runs on for the last moment of a drain |
| 1–3 | Smaller points in the notes and in this report | Corrected |

## Delegation

Ninety runs went to the three Macs' local models for M4g, tasks 4000 to 4089, all on 16 December and at the
highest effort each model offers:

- Qwen4 35B-A3B with 8K on the second MacBook Pro: 55;
- Gemma 4 26B with 8K on the Mac mini: 20;
- Qwen4 35B-A3B with a 131K context on this MacBook Pro, a slot that the other tracks shared: 15.

What they did:

- **Studies, 7.** How upstream runs an outage (4000), gives a unit cash (4001), attacks from the air (4002),
  stacks an external condition's grants (4003), fires a weapon on a death (4004), plays a sprite effect (4005)
  and grants an attack's condition (4006). Each answer was checked against the engine's code. Two gave none:
  Gemma's looped, and the other held the shared slot for 35 minutes before I stopped it.
- **Drafts, 44.** The C# behind the stubs, eleven classes, and their tests (4010 to 4022); the importer's
  readers, rows and their tests (4023 to 4038; 4030 in two halves after its first run outgrew its window); the
  disc's rules (4033); the three maps' cases (4040 to 4047; 4043 in two rounds); and after the first reviews the
  gas rows' refusals (4079), four new cases (4080, 4081) and a lint's check (4085).
- **Checks, 39**, under "Independent review". The last three (4087 to 4089) were cut off when all work was
  paused, and the third round took their place.

**In commits: 43 tasks**, named by 45 `Delegated-To` trailers, after one round each but for one of two (4043).
I reviewed each line by line: 41 were edited, and two kept as they were written (4022 and 4075). One of them, the
inheritance resolver (4031), has gone again: M4f's own-keys index does the same for every kind of row.

**Share.** 40% of M4g's counted code lines (1,784 of 4,431) and 43% of its test lines (843 of 1,958) started as a
local model's draft (`tools/llm/delegation_share.py`, which counts only what survives). That is below the 70%
asked for. The first versions were drafts almost throughout; what came after was the reviews' work, fixes to the
simulation and to how the rows meet M4d's, M5a's and M4f's on one stack, which I wrote.

**Failure patterns**, most frequent first:

1. **Engine calls that don't exist, and the quality bar's waste.** Gemma's `Berserkable` (4017) measured in
   floats, sorted with LINQ on every scan and called members that the engine lacks; its scan was rewritten.
2. **Tests that say one thing many times.** The particle reader's (4026) came as 174 lines of near-copies, of
   which 25 were kept.
3. **Windows outgrown.** Two tasks (4030, 4057) outgrew their 8K and were split.
4. **Points that didn't hold.** All eight of the first code hunts (4048, 4049, 4052) were wrong, two of them the
   same misreading of when a target turns invalid.

Twenty-four later drafts for this part, which the cluster of the three Macs made without sight of the branch, were
all dropped in the third round: the branch already had each of them, working, and theirs didn't build.

## What waits on Wenbo

Nothing for M4g itself. After each part is merged, `make import` has to run. His eye is welcome when M5's
play-test comes: the red of a berserk unit is ours, and so is how fast the disc's dome turns.

## Pull requests

M4g goes up as three stacked PRs, merged in order after M4f's last part; each is based on the part before it
until that one is on `main`:

| Part | Branch | What | Changed lines of code, tests, rules and maps |
|------|--------|------|------|
| 1 | `m4g-1-berserk-gas` | the berserk gas and the chaos drone, its map; the slaves' fix; heirs of a template that don't want it | 2,597 |
| 2 | `m4g-2-virus-cloud` | the gas puffs, their import and the effects' animations, the virus, its map | 3,534 |
| 3 | `m4g-effects` | the drain and the floating disc, its map; how the effects look; this report | 2,737 |

Part 2 is over the 3,000 lines that a part should keep to. More than a third of it, 1,283 lines, are the tests of
the import's new readers and rows; splitting off the import would leave the cloud with numbers of ours, and
splitting off the map would leave it unshown.

## Next

M4's parts are all up: M4d (#40), M4e (#43 to #45), M4f (#46 to #50) and M4g, on M5's first parts (#39, #41,
#42). Once they are on `main`, M4's acceptance is checked: every Yuri row done with a test map, the thirty-minute
skirmishes and the screenshots. M5 goes on with the combat checks (M5b), then the values, countries and
technologies (M5c).
