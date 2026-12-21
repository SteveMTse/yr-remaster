# M4f — the Yuri side, part f (vehicles and ships): report

**Branches:** `m4f-1-gattling-ship-repair`, `m4f-2-gattling-boomer`, `m4f-3-tank-bunker`,
`m4f-4-magnetron`, `m4f-vehicles-ships` · **Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-19

Written on 16 December; the third and fourth reviews, their fixes and the last runs are of 18 and
19 December, after a pause in which only the local models worked.

## Summary

M4f is the sixth of M4's seven parts, one of the five that Wenbo asked on 16 December to run beside
M4d (D-087): the Yuri side's vehicles and ships, six rows of FEATURES.md in four groups, and the
ships' repair at a naval yard that M4c left to this part. It adds:

- **the gattlings** (`YTNK`, `YAGGUN`): the gattling tank and the gattling cannon, whose rate of
  fire rises while they aim at a target and falls while they don't, through stages that each fire
  their own weapons; a promoted gattling takes its elite stages and keeps its rate, a temporal
  beam's hold keeps it, lost power and a change of hands bring it down (D-100, D-101);
- **the Boomer and its cruise missile** (`BSUB`, `CMISL`): the Yuri side's submarine fires
  torpedoes at ships and launches missiles, actors of their own as the dreadnought's are, at
  targets on land, whichever way its hull faces;
- **ships repaired beside a naval yard**: no ship of any side was ever repaired, since the
  engine's repair moves a unit onto the repair building's centre, which a naval yard covers; ships
  now wait beside an allied yard while it repairs them (D-102);
- **the tank bunker** (`NATBNK`): a vehicle with a turret drives into it and fires out of it with
  the bonuses its own rules give it inside; its walls rise round the vehicle; it stays in the world, a
  move order takes it out and an attack or a stop keeps it in, and it leaves when the bunker goes or
  the two stop being allies (D-104);
- **the Magnetron** (`TELE`): its beam lifts an enemy vehicle, draws it in and holds it while it
  keeps hitting; let go, the vehicle falls, and lands unharmed where it could drive or is lost
  where it can't stand; lifted, it refuses every order but an attack or a stop and is an air
  target; no beam takes a vehicle in a tank bunker or one already in the air; its second beam
  harms buildings (D-106 to D-111).

The code of ours, all in `OpenRA.Mods.YR`:

- `GattlingRate` and `Gattling`, with `GattlingStage` for scripts;
- `RepairableNearProperties`, the scripting twin of `OrderRepair` for ships, and `RepairOrders`,
  which the two share;
- `TankBunker`, `Bunkerable`, the activities `EnterBunker`, `LeaveBunker` and `DriveClear`, and
  their scripting properties; and `WithRaisedOverlay`, which draws the bunker's walls going up and down;
- `LiftMotion`, `Tractable`, `IPreventsLift`, the `TractorBeam` warhead and `BeamHold`, which
  the temporal beam's warhead now shares, the `CheckTractableActors` lint, and `IsLifted` and
  `LiftedBy` for scripts;
- the freeze lint's checks of `Gattling` and `TankBunker`;
- `ClickOn` and `ClickAt`, through which a test map gives an actor the order a player's click
  would, and `PressStop`, the order of the stop key (D-105);
- `RulesJsonCommand`'s own keys of each rules node, for the import's inherited removals (D-103);
- `ListBlankSequencesCommand`, which names each sequence of our own images that shows nothing.

And in `tools/import`: the `[[gattling]]`, `[[range_bonus]]` and `[[unit_weapon]]` rows, the
bunker's `[[general]]` and removal rows, the jumpjet rows, four new conversions and the range
bonus's arithmetic; for the art, animations that play through once and parts with a depth of their own;
and a last step of `make import`, which fails if a sequence of ours shows nothing.

Five test maps play 92 cases, and 62 of the 64 breaks made for them are caught ("Breaks" says why the
other two can't be). It comes to about 12,500 changed lines of code, tests, rules and test maps, so
it goes up as five stacked PRs ("Pull requests").

## What was built

### The gattlings

- **`Gattling`** (`OpenRA.Mods.YR/Traits/Gattling.cs`) runs the original's rules as ModEnc
  documents them, over a rate kept in whole numbers by **`GattlingRate`**
  (`OpenRA.Mods.YR/GattlingRate.cs`, pure logic with its NUnit tests): in a tick in which an
  attack of the actor aims at a target the rate rises by `RateUp`, in any other it falls by
  `RateDown`, and the stage is the number of stage ends it has reached, the last not counted;
  the trait grants its condition once per stage past the first, which the stage armaments ask
  for. "Firing" is aiming at a target in range, as ModEnc leaves it open (D-100). Promotion
  keeps the rate and switches to the elite ends; a temporal beam's hold pauses it, and disabling
  the trait drops it to zero. Scripts read `GattlingStage`. The freeze lint checks that a
  gattling pauses while a temporal beam holds its unit.
- **`ytnk`**, the gattling tank, on the Rhino's rules (D-083), and **`yaggun`**, the gattling
  cannon, on the flak cannon's, whose attack pauses on low power. The tank has four stand-in
  armaments, ground and air for each rank, and the cannon two, with two stand-in weapons of
  ours, so that a checkout without the import loads and fires.
- **The import** (D-101): a `[[gattling]]` row writes each type's rates, stage ends and, for
  each stage, a copy of each stand-in armament that fires the stage's weapon and requires the
  stage's condition joined to its own, and removes the stand-ins; a stage weapon our rules lack
  is written as a weapon that inherits its stand-in's, so that the weapon rows give it the
  original's numbers. The cannon inherits the flak cannon, so the import wrote one removal into
  both, and the engine refused the second: `RulesJsonCommand` now writes each rules node's own
  keys, from which the import resolves an inherited removal as the engine does, and writes it
  once (D-103).

### The Boomer and its cruise missile

- **`bsub`** inherits upstream's attack submarine: it hides underwater and fires its torpedoes at
  ships and submarines, with the submarine's frontal attack. Its missiles have a frontal attack of
  their own whose arc is the whole circle, as the dreadnought's (M4b), so a launch doesn't wait
  for the hull to turn; the missile weapon refuses targets on water, so one attack order of
  either kind fires torpedoes at sea and missiles on land.
- **`cmisl`**, the missile, is an actor of its own that `MissileSpawnerParent` launches and
  `BallisticMissile` flies, as M4b built them for the dreadnought. No new code: rules, art and
  importer rows (`[[missile]]`, the spawner's and the flight's).

### Ships' repair beside a naval yard

No ship was ever repaired at any naval yard, upstream's included: `Repairable` moves a unit onto
its repair building's centre, which a naval yard covers. Every ship (`^Ship`), the dolphin and the
giant squid now take the engine's `RepairableNear` and wait within reach of an allied yard of any
side while it repairs them (D-102). The hover transport, a ship in our rules, is repaired the same
way, on the water or the shore. Scripts keep `OrderRepair(building)`, which gained a twin for
`RepairableNear`; both share `RepairOrders`. The orders keep upstream's voices.

### The tank bunker

- **`TankBunker`** on the building and **`Bunkerable`** on the vehicle (D-104). A vehicle with a
  turret and a turreted attack takes the enter order on an empty allied bunker; **`EnterBunker`**
  drives it next to the bunker, reserves it, drives it to the centre and turns it to the bunker's
  facing. Inside, it stays in the world: drawn, its turret turning, its own attacks firing and
  open to attack, with the condition `bunkered` that its rules' firepower, reload and range
  multipliers ask for. A gattling inside spins up as it does outside, so the gattling's hook for
  a carrier's aim, written for a bunker that would have taken the vehicle aboard, went.
- **Staying and leaving.** Every move the vehicle makes through its `Mobile` goes through
  `Bunkerable`'s move wrapper (the engine's `IWrapMove`). Inside, a move is dropped with the
  activity it serves, so an attack on a target out of reach ends rather than waiting on a chase;
  once an order of `LeaveOrders` comes after the latest of `StayOrders` or into a bunker, the
  next move leaves, through **`LeaveBunker`**, which drives the vehicle from the bunker's centre
  to the centre of its cell before the move goes on. A script's move, which the engine builds
  without the wrapper, takes it out as a chronoshift does. The cell under the centre of a bunker
  no more than two cells across one way or the other is next to a cell outside it, which the
  drive out needs, and `TankBunker` refuses a bigger building as the rules load.
- **Endings.** Destroyed or removed, the bunker lets its vehicle go where it stands; sold or
  disabled, it sends it out, through **`DriveClear`**, to the nearest cell no building holds,
  since the engine's own search for a cell keeps a vehicle on its own; a vehicle taken under
  control, or whose bunker is taken, drives out the same way once the two stop being allies; a
  vehicle killed inside leaves the bunker free. A temporal beam's hold keeps the bunker from
  taking a vehicle in (the freeze lint now checks `TankBunker` too).
- **How it is drawn.** An empty bunker is a plate in the ground. Its walls, one behind the vehicle and one
  before it, are two **`WithRaisedOverlay`**s, which rise as it takes a vehicle in, stay up and sink again
  once it has gone. Each part has a depth of its own: the plate lies under whatever drives onto it, the
  back wall stands behind the vehicle, the front wall covers the vehicle's lower part, and whoever stands
  before the bunker covers that wall.
- **Scripts** (**`BunkerProperties`**): `EnterBunker(bunker)`; `LeaveBunker()`, which sends the
  vehicle out as a sale does; `Bunker` on a vehicle and `Occupant` on a bunker.
- **`natbnk`** on the Yuri side, with its sequences and art row; the bot builds none, having no
  way to send a vehicle in, and defends one it owns.
- **The import**: two `[[general]]` rows read the damage and rate-of-fire bonuses into the
  template's multipliers, the rate of fire as the reload's reciprocal percentage; a new
  `[[range_bonus]]` row turns the original's additive range bonus into each vehicle's percentage
  of its first weapon's reach; and a removal row takes the template away from a vehicle whose
  section says it can't be bunkered. Such a vehicle gets none of the bonuses' values either: the rows
  for values that many types share now ask which traits the removals leave an actor (`51ab42b`). In the
  art import's list, `whole` reads an animation from its first frame to its last instead of its loop, as
  the walls rise, and `depth` gives a part that isn't drawn at its building's depth its own.

### The Magnetron and its tractor beam

- **`Tractable`** (`OpenRA.Mods.YR/Traits/Tractable.cs`) on every ground vehicle, through
  `^Tractable` in `rules/lift.yaml`, with the motion's arithmetic in **`LiftMotion`** (pure logic
  with its NUnit tests). A hit of the beam's **`TractorBeam`** warhead holds the vehicle for a
  window that each further hit renews, through **`BeamHold`**, which the temporal beam's warhead
  now shares. Held, the vehicle stops: it takes no order and ends what the engine lets nothing cut
  short, such as a step between two cells or the drive out of a bunker (D-110). Then it rises at
  its climb speed to its lift height and is drawn in at its drag speed, to its hang distance from
  the Magnetron or to just outside the beam's minimum range, whichever is farther (D-111). Moved
  by anything else, such as a chronoshift, it is let go where it then is. Let go, it falls at its
  crash speed, and lands unharmed where its locomotor could drive or is killed where it can't
  stand: on water, or on a building. No two vehicles hang over one cell, and a miner taken from
  its harvest goes back to it.
- **One beam at a time**: the first holds; another takes the vehicle only once it has fallen to
  `MaxTakeHeight` or lower, and no beam takes a vehicle in a tank bunker, through the
  `IPreventsLift` that `Bunkerable` implements (D-107).
- **Lifted**, the vehicle refuses every order but an attack or a stop, keeps firing, and from the
  airborne height is no ground target but an air one: the rules restate the ground targetables'
  conditions with it, and the freeze lint's rules keep theirs (D-108). Nothing goes in or out of it
  in the air: its cargo, or a slave miner's slaves, are shut in. **`CheckTractableActors`** checks
  that a vehicle whose own rules pause its moves on more than the frozen condition pauses them on
  `lifted` too, and that the traits that let something in or out are off then.
- **Scripts** (**`TractableProperties`**): `IsLifted` and `LiftedBy`.
- **`tele`**, the Magnetron, on the Rhino's rules for the Yuri side, built at its war factory:
  the beam and, against buildings, the magnetic wave, each with its elite twin; its art; its
  place in the AI's vehicle list. A wave lands on its target's centre rather than on the actor,
  where a warhead that harms only the actor it lands on harms nothing, as the beam map's second
  run showed when a second Magnetron's hits never registered; so each beam's damage spreads from
  that centre, as upstream's chrono legionnaire's does, too short a way to reach another actor.
- **The import**: our rules name the Magnetron's two weapons for what they do, and a new
  `[[unit_weapon]]` row fills each from the weapon the Magnetron's section names (D-106). Four
  `[[actor]]` rows read each vehicle's jumpjet keys into its `Tractable`, through three new
  conversions, `jumpjet_height`, `lepton_rate` and `climb_rate`; a vehicle that sets none keeps
  ModEnc's built-in defaults, the trait's own, which each row names, so that M5's rules diff compares
  such a vehicle too (D-109).

## Known gaps

- **Open questions for M5's comparison with the original**, each in its design note: whether a
  gattling's rate rises while its target is out of reach, whether a stage whose weapon can't hit
  falls back to the stage before, whether a frozen gattling's rate falls, and whether a stage's
  first shot waits for the last stage's reload; whether the original repairs ships one at a time
  in the yard's dock; whether a bunkered vehicle takes less damage, whether the bunker itself can
  be hit while occupied, and how a player gets a vehicle out; how close the Magnetron draws a
  vehicle, and two of them to each other, whether a held vehicle fires, what a fall does where it
  lands, whether a miner goes back to its harvest, whether ships are lifted, and the unit of
  `JumpjetSpeed`.
- **A vehicle with a terror drone inside** can enter our tank bunker, which ModEnc says the original's
  refuses. It is one of the bunker note's open questions for M5.
- **The Magnetron's beams** are waves in a colour and a size of ours, until M5 looks at the original's.
- **The bunker's walls** move at the engine's default rate and without a sound, until M5 maps the rates and
  the sounds of every building's animations.
- **The tank bunker's range bonus** is a percentage of each vehicle's first weapon's reach, as
  the engine's range modifiers are percentages: exact for that weapon, close for a second of
  similar reach (D-104).
- **The bot** builds no tank bunker, having no way to send a vehicle into one, and uses the
  Magnetron as any tank; M5 tunes the bot.
- **Voices and sounds** stay upstream's or the Rhino's until M5 maps the original's.
- **C# coverage is unmeasured**, as in M4a to M4c: it needs a coverage collector, a download
  that Wenbo hasn't approved. M4f's pure-logic classes, `GattlingRate` and `LiftMotion`, have
  NUnit tests of their own, as do the checks of `Tractable`'s and the beam warhead's rules, of
  the bunker's size and of the two lints; the traits are covered by the five maps' cases.
- **Found on the way, for another part:** three traits of earlier milestones, `AirstrikeOnAttack`
  (M3), `MissileSpawnerParent` (M3) and `SlaveMinerParent` (M4b), mark members for the sync hash
  without implementing `ISync`, so the engine leaves them out of it, as it did M4f's `Gattling`
  until the bunker's commit; M4f leaves those three alone.

## Verification

### The test maps

Five new self-checking maps play 92 cases. Each map's header lists its cases; each case has a
lane of its own or goes on in an earlier case's, and its verdict starts the next, so a failed
case stops the later ones. Every map pins the numbers its cases count on, each one different
from Wenbo's (checked privately before the commit), so that no case depends on the
import.

- **`gattling`, 14 cases:** the tank trained at the war factory, spinning up against a tank and
  firing at an airship; the map's own four-stage gattling reaching each stage on time, firing
  each stage's weapon at its rate, spinning down on time, keeping its rate across a switch of
  targets, firing at aircraft, slowing while a target is out of reach, promoted mid-fire, taken
  by a controller mid-fire, held by a temporal beam; and the cannon against both kinds of target
  and on low power.
- **`boomer`, 8 cases:** built at the Yuri naval yard; torpedoes at a ship and no missile; a
  missile at a tank on land while the hull faces away; the missile rebuilt and launched again;
  the Boomer holding still while a missile stands aboard; a missile in flight flying on when its
  Boomer is killed or taken; an elite Boomer's elite missile.
- **`ship-repair`, 11 cases:** a destroyer repaired whole beside each side's yard at the cost of
  each step; the giant squid and the hover transport too; a ship whose owner has no money waiting
  for it; repairs that stop when the ship is sent away or its yard is destroyed, sold or taken;
  a whole ship that stays put.
- **`tank-bunker`, 23 cases:** the bunker built at the construction yard; a tank driving in, and a
  second refused while it is full; the first killed inside, after which the bunker takes the
  second; inside, the tank's greater reach, harder hits and faster fire; an attack on a tank
  beyond even its reach inside, which it drops and stays; a move order taking it out, and a move
  queued after the order into the bunker, which takes it in and then out; a script's leave and
  move; the bunker destroyed, sold and taken with a tank inside; the tank taken under control
  inside; a bunker a beam holds refusing a tank until the beam lets go, and one that is still being
  built refusing it until it stands; the gattling tank
  spinning up inside; the V3 launcher, which the bunker doesn't take; an enemy's bunker, which
  doesn't take a tank either; a bunker of two cells by two, into and out of which a tank drives
  without a jump; and a bunker that goes to the enemy and comes back while a tank drives to it,
  which drops the order and takes a new one.
- **`tractor-beam`, 36 cases:** the Magnetron built at the Yuri war factory; a tank lifted to its
  height, an air target and no ground target once up, and drawn in to hang at its distance from the
  Magnetron; a lifted tank refusing its owner's move and firing when ordered; a tank falling
  unharmed when its Magnetron is killed; the Magnetron's stop order letting go once the last hit's
  hold ends; a tank let go over water or a building, killed as it lands; a slave miner let go out
  at sea, lost with the slaves it carries; a lifted tank changing hands, and a Magnetron changing
  hands, each letting go at once; the first beam keeping its tank from a second; a falling tank the
  second beam takes only once low enough; a bunkered tank that stays down; a transport lifted and
  landing with its soldier aboard; infantry, which a Magnetron can't aim at; a building the second
  beam harms; a tank teleported out of the beam, let go where it was sent; a tank the beam first
  hits as it drives, which finishes its step, taking no order, and only then rises, from the cell
  it ends on; one let go before it has finished that step, never lifted; a miner that goes back to
  its harvest once let go, but not once told to stop; a miner taken on its way out of its factory,
  which goes out to harvest once let go; a tank taken from its repair, which rises there instead of
  driving off to the depot's rally point; two tanks drawn to one place, which hang over cells of
  their own and both land; a tank under one that hangs, which rises only once the other has gone; a
  tank hit on its way into a bunker, or out of one, which stays where it lands; a robot tank that has
  stopped on its way for want of its control centre, which is lifted like any other; a tank hit by the
  beam of a Magnetron that dies as the beam lands, which drives on; an IFV shot down as it hangs, lost
  with the soldier aboard, and a slave miner, whose slaves come down free; a soldier who can't board an
  IFV in the air and can once it is down; a tank that hangs where its Magnetron's beam, with a long
  minimum range, can still hit it; and a miner taken as it unloads, which goes back and unloads the rest.

### Breaks

A scratch script, after M4d's runner, plays a copy of a map once for each break: rules
appended to the map's own that break what one case checks. The case must fail with a reason of
its own, not as one that never ran, and the cases before it must still pass. 64 breaks, 62 of
them caught. The report's first draft claimed 56 of 58 before twelve of them had been played; all
64 have been now, those of the two maps that the third review's fixes touch on the fixed code, and
the last three with their own case alone:

- **`gattling`, 14 of 14 caught:** the war factory unable to build the tank; the tank never
  reaching its second stage, or without a weapon against aircraft; the map's gattling spinning
  up half as fast or down a third as fast, firing the third stage's weapon at the top stage,
  without a weapon against aircraft at its first or third stage, driving ten times as fast,
  keeping a rookie's stage ends when promoted, stopping while controlled, or not pausing under a
  beam's hold; and the cannon never reaching its second stage, or firing on at low power.
- **`ship-repair`, 11 of 11 caught.**
- **`boomer`, 6 of 8 caught**; the other two cases, a missile in flight flying on when its
  Boomer is killed or changes hands, only the engine's spawner code decides: the breaks that
  tried rules for them (missiles dying with their Boomer, or with its change of owner) changed
  nothing, as no rule reaches that code.
- **`tank-bunker`, 12 of 12 caught:** the bunker unbuildable, or without its trait; each of the
  three bonuses inside set to nothing; an attack order among the orders that leave, or a move
  order not among them; the bunker not pausing under a beam's hold, or open while it is being built;
  the gattling pausing inside; the V3 launcher made bunkerable; the tank made immune to control. The
  other eleven cases only the engine's code and ours decide, with no rule to break: the full bunker's
  refusal, the queued move, the script's leave and move, the bunker destroyed, sold and taken, the tank
  killed inside, the enemy's bunker refused, the wide bunker and the bunker that changes hands twice,
  which the code before its fix fails (below).
- **`tractor-beam`, 19 of 19 caught:** the Magnetron unbuildable; the test tank's lift off; its
  airborne height above its lift height; its hang distance doubled; a lifted tank taking a move,
  or refusing an attack; a naval locomotor, on which the tank can't stand where it lands; a
  beam's hold ten times as long; a hover locomotor, on which it can stand on water; the power
  plant's cells passable; a falling tank taken at any height; the IFV's lift off; a soldier made
  a vehicle target; the Magnetron without its second beam; a tank that still takes orders while
  the beam stops it; the IFV open to soldiers in the air; the far Magnetron with the plain beam; a
  robot tank that drives on without its control centre; a lifted IFV that no weapon against aircraft
  can aim at. The other seventeen cases only the code decides: the tank and the Magnetron changing
  hands, the first beam's hold, the bunkered tank, the teleported one, the one let go early, the miner
  at its harvest, at its refinery and leaving its factory, the tank on a depot, the slave miner out at
  sea and the one shot down, the two tanks drawn to one place, the tank under another, those hit on
  their way into a bunker and out of one, and the one whose Magnetron dies.

**The old code.** The nine cases that came with the third round's fixes were also played on the code
before them (`9b26ab4`), each in a game of its own, and each fails there for its own reason. A tank
whose bunker changes hands twice stops the game with an exception. The tank caught by the beam
on its way into a bunker lands and goes on into it, two tanks drawn to one place hang one inside the
other, a tank below one that hangs is lifted into it, a miner that was let go stands idle, a tank let
go before it has stopped is lifted all the same, a soldier boards an IFV in the air, a tank that is
held but not lifted yet takes an order, and the beam draws a tank in closer than its weapon reaches.
The fourth round's three cases fail on the code before its fixes (`a2251f4`) in the same way: the
miner let go of on its way out stands idle, the tank on the depot drives off and never rises, and the
slaves let go at sea stand on the water. Three of the fifth round's cases, which no rule can break, were
played on code broken on purpose: a beam that holds for a Magnetron already dead stops the tank, one
that lifts a vehicle before its drive has ended never gets the tank from the bunker up to its height, and
one that forgets the harvest leaves the miner at the refinery idle.

Two games crashed under load before their scripts started (exit 139), the
gattling's third break's and the Boomer's third's, and were played again and caught. The
gattling's last break's first game stopped as the map loaded, on a script call whose actor
wasn't there, and its second was caught.

### Checks

**At the last commit:**

- CI's own targets with the placeholder import, warnings as errors: `make check` and `make test`
  are clean, and 645 C# unit tests of the mod, 125 of the Metal renderer and 223 in Swift
  pass. The same targets pass at the tip of each of the five parts;
- the YAML check on the real import: clean;
- `pytest`: 2,838 passed and 1 skipped in a checkout cleaned of every ignored file; the ten tests of
  the macOS dev app, which need a built engine and which CI's Linux skips, pass here too. Line
  coverage is 99% on `tools/` (8,217 statements, 24 missed) and on `tools/import/` (4,119, 8 missed);
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warning;
- M5a's rules diff on the real import, which M4f's types pass through for the first time: nothing is
  unexplained. Its first run on M4f's last part found the bonuses that a vehicle kept out of bunkers
  still got (`51ab42b`);
- no shell script changed, so `shellcheck` had nothing new to read.

**Every commit** was built with warnings as errors and unit-tested, and its YAML, Lua and Python
were checked, in a clean checkout or as it was made. Three slips have a later commit that mends them,
since their commits were pushed and stay as they are:

- the ships' repair commit (`f379493`) left `RepairableNear`'s order without a voice that the naval
  voice sets have, so the YAML check failed until the next commit but one (`d9c96ab`);
- the Boomer's commit (`210fbaa`) named its description without the message, which stayed out of the
  commit when I staged part of the file. `01ea25e` in part 3 adds it, and so does `ddd45d5`, for part
  2 on its own;
- CI lints the rules without the import and takes a warning as an error, and nothing in our own rules
  read the condition that the gattlings grant. So CI's `make test` fails at every commit from the
  gattlings' (`26999d0`) until `7d537d0`. My check of each commit ran the same lint without that
  setting and passed them; the fourth review found it, and each part's tip now goes through CI's own
  targets before it is pushed.

**Every map.** M4f's five maps pass on a fresh import of its last part. Every map of the mod is played
once more on the last commit of the stack, where M4e, M4f and M4g are together; M4g's report gives the
result.

## Screenshots

The game's own frames, saved by `CaptureFrames` from a replay of each map played back under Metal. The
gattlings' and the ships' were taken on the day's earlier import, before the bunker's walls came in, and
nothing that they show has changed since. They hold the original game's art, so they stay in
`build/screens/m4f/` and are never committed. I looked at every one. Each capture looks where its map
looks:

- `gattling/tick-200.png`: the Yuri war factory, which trains the gattling tank (`tank-trained`);
  `tick-400.png`: the gattling tank under the airship it fires at (`tank-fires-at-aircraft`);
  `tick-450.png`: the map's own four-stage gattling, a tank hull without a gun, and its target
  (`spins-up`); `tick-1300.png`: the same held by a chrono legionnaire's beam (`held-keeps-rate`);
  `tick-1400.png`: the gattling cannon beside its power plant, between a tank and an airship
  (`cannon-fires-at-both`), and `tick-1500.png`: the cannon once the plant is gone
  (`cannon-low-power`);
- `boomer/tick-1250.png`: a surfaced Boomer beside an enemy destroyer; `tick-1300.png`: the Boomer
  dived and dimmed, with its torpedoes' wakes and their hit; `tick-1450.png`: a missile over the sea
  with its shadow, and `tick-1500.png` its hit on a vehicle ashore; `tick-2100.png`: a missile that
  stands up as it launches; `tick-2200.png`: a promoted Boomer, which fires its missiles in turn;
- `repair/tick-200.png`, `tick-400.png` and `tick-600.png`: a destroyer beside the Allied, the Soviet
  and the Yuri naval yard; `tick-700.png`: a giant squid beside the Allied yard; `tick-900.png`: a
  hover transport on its way to the Soviet yard; `tick-1700.png`: a yard that blows up beside its ship
  (`yard-destroyed`);
- `bunker-look/snow/` and `bunker-look/temperate/`, a scene of its own with seven bunkers, two of them
  damaged: `tick-60.png`, the empty plates with vehicles driving up to them; `tick-80.png` to
  `tick-124.png`, the walls that rise round a Rhino, an Apocalypse, a Tesla tank, a gattling tank and
  an IFV; `tick-300.png`, soldiers on every side of the risen walls, each before or behind them as he
  stands; `tick-403.png` to `tick-412.png`, the walls going down; `tick-466.png`, the vehicles outside;
- `bunker-look/states/`, the same seven, all but one with a change while the walls stand or rise: one left
  by its vehicle as they begin to rise and one damaged meanwhile (`tick-92.png` to `tick-112.png`); one
  damaged with its walls up and repaired (`tick-152.png`, `tick-182.png`); one sold and one taken, whose
  vehicles turn and drive out (`tick-152.png` to `tick-170.png`); one destroyed, whose vehicle stays;
- `beam/tick-65.png`, `tick-100.png` and `tick-160.png`: the beam from the Magnetron to the tank it has
  lifted, whose shadow stays on the ground (`lifts`); `tick-180.png` to `tick-320.png`: the tank
  hanging beside the Magnetron (`drawn-in`); `tick-500.png` to `tick-540.png`: a tank held over water.

## Delegation

Eighty-three tasks went to the local models for M4f. Seventy-seven of them, 3001 to 3077, ran on 16
December at the highest effort each model offers, spread over the three Macs:

- Qwen4 35B-A3B with a 131K context on this MacBook Pro: 16, the tasks that needed whole files
  or long reasoning: the gattling's import (3006), the removal index (3015), the Boomer's map
  (3018), the range bonus (3022), `Bunkerable` (3027), the bunker map's framework (3028), the
  lift's trait (3037), the first group of the beam's cases (3045), the tests of the gattling
  import's refusals (3064), a bug hunt in the beam's code (3049), a review of the bunker map
  (3061), a check of the beam map's reach (3071), part 1's description (3076), two studies
  (3002, 3034) and one rejected draft (3014);
- Gemma 4 26B with 8K on the Mac mini: 23, small fully scripted tasks and proofreads;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 38. Its LM Studio's memory guard held some
  prompts for a while; the runner waited and sent them again.

The last six, m4f-1 to m4f-6, are fixes of the third review, which Qwen3.5 122B-A10B drafted on the
three Macs together on 18 and 19 December, each in one round (below).

What they did:

- **Studies, 5.** The engine's resupply activity and `RepairableNear` (3001), which showed why
  ships never reached a yard and how the near repair judges reach; `Cargo` and `Passenger`
  (3002), against which the bunker's design weighed the cargo approach and rejected it; the
  paradrop's landing (3003), which `Tractable`'s landing follows, killing a unit that lands
  where it can't stand; the radiation beam's projectile (3035), whose impact at a position
  made `BeamHold` read the actor the weapon was aimed at; and a study of a jumpjet's flight for
  the lift (3034), which I stopped when ModEnc and the paradrop study had answered it.
- **Drafts, 45.** The gattling's rate (3004), trait (3005) and import (3006); the removal index
  and the own-keys import and tests (3015 to 3017); the bunker's bonus conversions, `[General]`
  rows, tests and range bonus (3019 to 3022); the bunker's two traits, its activities and its
  scripting (3023 to 3027); the `[[unit_weapon]]` row and its tests (3041, 3042); the lift's
  motion, trait, warhead, lint and lint tests (3036 to 3040); the jumpjet conversions and their
  rows' tests (3043, 3044); and the cases of all five maps: gattling (3007 to 3010), ship-repair
  (3011, 3012), boomer (3018), tank-bunker (3028 to 3033) and tractor-beam (3045 to 3048), each
  from a spec that gave the map's header, cells, helpers and cases. After the first review came
  the tests of the gattling import's refusals (3064) and of the tractor beam's warhead (3070),
  and after the second the beam map's case of a tank hit as it drives (3074) and the tests of
  the bunker's size check (3075).
- **Checks, 14.** Bug hunts in the beam's code (3049), five findings, two of them real: a
  diagonal drag that stopped a world unit or two short, which `LiftMotion.Drag`'s comment now
  explains, and a hold window that reload modifiers could round to nothing, now at least a tick;
  the other three didn't hold. In the bunker's code (3059, 3060),
  18 points, in `BeamHold` and the two warheads (3063), five, and in `DriveClear` (3072), six:
  none held. Reviews of the beam map's four case groups (3053, 3062, 3054, 3055), one of whose
  16 points I used: fires-while-lifted now checks that the beam still holds the tank as its hit
  lands; and of the bunker map (3061), one of three: vehicle-controlled now clears its
  controller and tank. Checks of the notes' edge cases against the maps' cases: the beam's
  (3068), 20 points, none of which held, and the bunker's (3069), one of four: bunker-taken now
  checks that the tank stays Tester's. A check of this report's first sections against the
  commits (3066), three of whose 14 points I used and a fourth's wording; and the beam map's
  reach, lane by lane (3071), which agreed with my figures on ten lanes and was wrong on two,
  measuring from a tank's first cell rather than the cell where it is attacked.
- **Proofreads, 9.** The two new design notes in halves (3050 to 3052, 3056), one of whose three
  points I used; the new decisions (3067), none; and this report (3057, 3058, 3065, 3073), two
  of four, the other two taking the game's spelling of gattling for a typo.
- **Descriptions, 2.** The sections of parts 1 and 2's descriptions that say what each part adds
  (3076, 3077), from their commit messages. I kept their bullets with small edits, and rewrote
  part 1's last paragraph, which said the YAML check passed at every commit.
- **The third review's fixes, 6**, with the lines of each draft that stayed, of those it gave, and the
  lines its commit adds to the file: the conditions that shut a lifted vehicle's cargo in, in
  `lift.yaml` (m4f-1, 28 of 28, 28); the lint's check of them (m4f-2, 5 of 27, 23) and its tests
  (m4f-3, 40 of 102, 86); the beam map's new cases (m4f-4, 40 of 94, 360); the bunker map's (m4f-5, 44
  of 95, 110); and the gattling's note (m4f-6, 16 of 16, 16). I wrote the beam's own fixes, which
  decide the simulation, and turned the lint's three copies of one check into one helper.

**Rejected, 2.** The first approach to inherited removals, the parents of each rules node in
the index (3013) and an importer that skipped a removal an ancestor makes (3014): reviewing the
two drafts showed the approach itself wrong, since a child's own key brings back a trait its
parent removes, and the index's own keys replaced it (D-103; 3015 to 3017).

**In commits: 51 tasks**, each named by a `Delegated-To` trailer and each after one round of review:
the 45 drafts of 16 December, all of them edited, the first MacBook Pro's 9, the Mac mini's 13 and the
second MacBook Pro's 23; and the six of the review's fixes, two of them taken as they were. The
trailers name drafts only. Each point of a check, a review or a
proofread that I used went into a commit of mine, and the counts above give them; the two
descriptions went into the PRs.

**Share of lines.** By `tools/llm/delegation_share.py`, which counts a line of the code as drafted
when the commit that last changed it names a task whose draft holds the same line: 2,877 of the 6,846
lines of code and rules (42%) and 803 of the 2,239 lines of unit tests (36%) started as local-model
drafts. By kind: 1,432 of 2,865 lines of Lua (50%), 867 of 1,441 of C# (60%), 556 of 1,153 of Python
and TOML (48%), 22 of 499 of the mod's YAML and Fluent (4%), and none of the 888 of the test maps'
YAML. That is short of the 70% target. The rest is of four kinds:

- **the core tests,** which CLAUDE.md §8 has me write: the gattling's rate, the lift's motion, the
  importer's rows and what each refuses;
- **the maps' heads and the fixes to their cases:** each head's cells and helpers, written before the
  cases were specified, and the edits that playing and reviewing made to the cases, the beam's most
  of all;
- **rules, the maps' rules and the import rows,** whose pins, prerequisites and rows I checked
  privately against Wenbo's files, which no local model may see;
- **the fixes of the last three reviews, and what the rules diff and the frames showed:** twenty-one small
  commits, four of them with drafts, each of which needed the whole history of its finding.

**Failure patterns**, most frequent first:

1. **Text and form**, in nearly every draft: `Desc` fields and comments reworded in most of the
   C# (3023, 3025, 3027, 3037, 3038), docstrings in most of the Python (3019 to 3022, 3041,
   3042, 3044) and the reports of most map cases, to say what was seen; licence headers wrapped
   another way (3004, 3070); file markers around the code, against the spec (3038, 3043); long
   lines (3005, 3040).
2. **Points of the checks that don't hold:** most of the bug hunts' and reviews' points read a
   choice the note documents as a fault (3054, 3059, 3072), or asked for engine code their
   context lacked, one hunt retracting its own first list for want of it (3060); nineteen of one
   check's twenty points were wording (3068), and two proofreads took the game's spelling of
   gattling for a typo.
3. **Map cases that go on or check the wrong thing:** a case that went on after it failed, so
   that a later report hid the first (3047, 3048); stage checks that didn't match the case
   (3008); the built bunker found the wrong way (3029); and time-outs handed to `TestMap.Poll`
   as text, where it calls a function, which would have raised an error at the time-out instead
   of a report (3074).
4. **Code that misses the engine or the spec:** the removal index's merge, which didn't follow
   the engine's for both lists as the spec spelled it out (3015); a test of the default delay
   that never ran the check (3070); expected values wrong where the suite already pins them
   (3017, 3064).
5. **Helpers shaped for the draft rather than its callers:** a test helper that took a flag and
   a dummy size to mean no building (3075), a message helper (3039), and positional parameters
   and an unused field (3006).

Some edits that the trailers name were changes of my design after the drafts, not their faults:
the bunker entered through a player's order (3025), the vehicle driving in rather than sliding
(3026), the lift's bunker and take-height checks (3037), the falling tank's take-height check
(3047) and a soldier boarded from outside the world (3048).

## Independent review

The `code-reviewer` agent read the whole branch against M4d's tip, with the uncommitted bunker
and beam work, and the engine's source.

**First round: changes required**, three blocking findings, all fixed:

1. **A vehicle sent out of a bunker stayed in its cells.** The drive-out asked the engine's
   move for the nearest cell it can move to, from its own; the engine's search returns the
   vehicle's own cell, and the move then drops a destination the bunker blocks. The bunker map's
   `script-leaves` failed on it before the fix. **`DriveClear`** now picks, as it starts, the
   nearest cell, the vehicle's own first, that no building holds and that it may stay in, for a
   script's `LeaveBunker()`, a sold or disabled bunker, and a change of hands.
2. **Two beam cases asked the wrong question.** `CanTarget` asks whether an actor may be targeted
   at all, not whether the asker's weapons can hit it, so `air-target` and `infantry-not-lifted`
   could never pass. They now ask the order a player's click gives, `ClickOrderFor` (D-105),
   which goes through the weapons.
3. **Four beam lanes began beyond the beams' reach.** A cell east along a screen row is 1,448
   long, and the lanes had counted such cells as 1,024. `dropped-in-water` and
   `dropped-on-building` now begin six of them from their Magnetrons, inside the beam's 9c0;
   `falling-not-taken`'s second Magnetron stands two rows south of the lane, in reach of the
   tank wherever the first beam draws it; and `building-harmed`'s Magnetron stands four from the
   building's top-left cell, inside the second beam's 6c0.

Of the non-blocking findings:

- **The bunker map's distance check** assumed the bunker's size that the rules import gives. Both
  maps now pin a one-cell bunker, as our rules have before the import, and the map's threshold
  lies between that cell's corners and the centres of the cells around it.
- **One leave flag for the whole order queue.** A refused order into a bunker, such as a click on
  a full one, no longer clears it; the note now says how queued orders behave: the latest
  decides.
- **A teleport while a held vehicle finished its step** went unseen, and the beam dragged the
  vehicle from where it was sent. The trait now records the cell the step ends on at the first
  hold and lets go if the vehicle stands anywhere else.
- **Sync.** The holder, the window's end, that cell, and whether and where the trait places the
  vehicle are now compared across players, not only whether it is lifted.
- **The documents.** D-100 lost a clause about a carrier's aim that the code no longer has; the
  bunker's note said every side builds it, where our rules ask for the Yuri construction yard;
  the note names the Magnetron among the vehicles bunkered; and D-106 to D-109 come in with the
  Magnetron's commit, which the code cites.
- **Two licence headers** lacked the region lines and wrapped the text differently.
- **Answered, not changed:** a unit test of `Tractable`'s decisions from tick to tick. Each
  decision reads the engine's `Mobile`, map and targets, and the beam map plays each: the first
  hold and its window, the firer's death and change of hands, the vehicle's change of hands,
  the teleport, the landing and the kill; the arithmetic is `LiftMotion`'s, which has its unit
  tests.
- **Answered, not changed:** leaving the bunker when the vehicle leaves the world. No path takes
  a bunkered vehicle out of the world without killing or disposing of it: a player's order into
  a transport or the grinder is one of `LeaveOrders`, so the vehicle leaves first, and the
  scripting API's `LoadPassenger` leaves its passenger in the world. A hook on removal would also
  run on every change of hands, as the engine takes an actor out of the world and puts it back
  then, and would take a vehicle out of its bunker when it passes to an ally.

**Second round: approved**, with nothing blocking. It checked each first-round fix against the
code and the case that shows it, and accepted both answers. Its smaller points are all done:

- **A vehicle hit as it drives**, which no case showed: `lifted-while-driving`, the beam map's
  last case, orders a tank to drive past a Magnetron and checks that, hit between two cells, it
  rises only once it stands on the centre of the cell its step ends on, at most a step from
  where the hit found it.
- **`dropped-on-building` hung on the power plant's size**, which the rules import gives; the
  map now pins it, two cells by two, as it pins the bunker.
- **The bunker's size.** The note said the drive out needs a bunker at most two cells a side,
  which nothing checked. `TankBunker` now requires a `Building` and refuses, as the rules load,
  one more than two cells across both ways, which is what the drive out needs;
  `TankBunkerInfoTest` covers it.
- **The bunker's note** left the Magnetron out of the vehicles that take the Rhino's rules, and
  with them the bunker's; it names it now, in the Magnetron's commit.

Between the rounds the beam map found three faults of mine that neither review had: a script's
stop order left the Magnetron firing, since the scripting `Stop` only cancels activities while a
turreted attack keeps its target, so the maps now press the stop key's order (`PressStop`,
D-105); the beams harmed nothing, since a wave lands on a position, where a warhead that harms
only the actor it hits does nothing, so their damage now spreads from the target's centre; and
`Gattling` and `Bunkerable` marked members for the sync hash without implementing `ISync`, which
the hash needs, so they now do.

**Third round: changes required**, by a reviewer with fresh eyes on 18 December, who read the whole
branch again. Two findings blocked it:

1. **A vehicle the beam took as it drove into or out of something jumped back after it landed.**
   The first hit canceled what it was doing and paused it at once, but the engine lets nothing
   cut short a drive out of a bunker, a transport or a factory, so the drive stayed pending and
   went on after the landing. A beam now lifts a vehicle only once it has stopped (D-110).
2. **A bunker that changed hands twice ended the game.** A vehicle on its way to it asked only
   whether the bunker would take it, and then read the place of a target that no longer stood.
   `EnterBunker` now looks at its target first, and drops the order.

The other ten are done too. A beam whose firer died in the same tick holds nothing. Soldiers no
longer board a transport in the air, nor do slaves leave a lifted slave miner there, and the lint
checks both. A miner goes back to its harvest once let go. Two vehicles no longer hang over one
cell, where the first to come down was killed by the other. The gattling's note counts the
cannon's stand-ins as they are and tells of each stage's own reload. The bunker's map has a bunker
wider than a cell. This report no longer claims breaks that had not been played. And one needless
qualifier is gone.

**One more came up as the fixed maps were played**, which no reviewer had: a beam whose minimum range
is longer than the hang distance would draw a vehicle in to where it can't hit it, let it fall and lift
it again, over and over. The vehicle now hangs where the beam can still fire, whatever its ranges, and
the map pins its beams' minimum range (D-111).

**Fourth round: changes required**, by a fourth reviewer, at `a2251f4`, where M4d's last commits had
come in. Of the third round's twelve findings it found ten fixed, one answered and one, the idle miner,
fixed only for a miner at its harvest. One finding blocked:

1. **CI's `make test` failed in parts 2, 3 and 4** ("Every commit" above). The first stand-in of each
   gattling now reads the condition, as the bio reactor's first place does (`7d537d0`), and part 2 has
   the Boomer's description (`ddd45d5`).

The rest is done too:

2. **A miner caught on its way out of its factory** stood idle for good once the beam let it go. A beam
   now keeps in mind any harvest the vehicle still had before it, and the miner goes out (`8f729d0`).
3. **A tank under repair at a depot** drove off before the beam could lift it, since a repair that ends
   queues the drive to the depot's rally point. The beam now cancels on every tick until the vehicle is
   idle, and D-110 says so.
4. **Slaves let go out at sea** stood on the water. With no shore beside their miner they are lost with
   it.
5. **Importer rows that wrote nothing and said nothing.** A `[[general]]` or `[[range_bonus]]` row
   whose key or trait is missing, and a gattling without one of its rates, are now reported: the
   gattling's in `e59d443`, the others in part 3's first merge (`2d4f07b`).
6. **Documents**: the beam note's rows for a soldier ordered aboard and for a slave miner's slaves,
   STATUS.md, the rows that `importers.md` lacked, and this report's account of the checks.

**After it**, I found three more. M5a's rules diff showed the bunker's bonuses on vehicles that can't enter
one (`51ab42b`). The first frames of the beam map showed a beam one pixel thick that a player would hardly
see, so the waves are thicker and stronger now. And the first frames of the bunker's map showed no bunker:
our sequences drew none of the parts that show it, so a player could neither see it nor easily click on it,
though every case and every break of its map had passed, as none of them can tell what is drawn. Its plate
and its walls come from the art import now ("The tank bunker" above).

**Fifth round: approved**, by a fifth reviewer, at `7809b5f`, with nothing blocking and eleven smaller
findings, all done since:

- **The bunker took a vehicle in while it was still being built.** It waits until it stands now
  (`unfinished-refuses`).
- **Nothing would have caught another building that isn't drawn.** `make import` now ends with a look at
  every sequence of the images in our own files, in each theatre, and fails with the names of those in
  which no frame shows anything. None does today; run on the rules as they were, it names the bunker.
- **Rows of the beam's note without a case.** It has six more cases. One of them disproved its row: a robot
  tank that loses its control centre between two cells isn't held there. The engine pauses a drive only
  between steps, so the tank ends its step, stands, and is lifted as any other; the note and D-110 say so
  now.
- **An importer row that needs a trait its actor lacks** wrote nothing and said nothing; it is reported
  now. No row of ours is one.
- **The documents:** the bunker's note had a paragraph in the wrong place and no row for a bunker damaged,
  sold or taken while its walls stand, FEATURES.md called the bunker done while M5 still sets its walls'
  speed and sounds, and this report claimed more about the last map runs and frames than the logs showed,
  credited one commit with another's work, and left out what the first merges into parts 1 and 3 hold.
- **A bunker being sold hid its vehicle** for half a second, which those new rows had me film: its
  build-up, played backwards, was drawn over it. It lies under the vehicle now, as the plate does.
- **`fidelity.md`** still gives M5a's tallies. M4g's last part renews it, for the whole of M4.

### The pull requests' reviews

On 18 and 19 December 2026 each of the five pull requests was read once more by a reviewer of its own. Part 1's
was approved; the others needed changes. The branches were pushed by then, so the answers go up with those to
the rest of the stack, in pull requests of their own on top of it.

| Part | Finding | Answer |
|------|---------|--------|
| 1 | The dominator took a ship or a vehicle under repair, which then went on being repaired at its former owner's cost | What a unit does ends as the dominator takes it; `dominator-ends-repair` |
| 1 | A gattling aboard a transport went on aiming at what had been in range where it boarded | Out of the world it doesn't count as aiming; `spins-down-aboard` |
| 1 | Nothing tested what the gattling's rules refuse | `GattlingInfoTest` |
| 1 | The dolphin and the squid answered a repair order with another voice than upstream's | Upstream's again |
| 1 | The import could write a removal that an inherited one has made already, at which the engine stops | Refused as the import runs, with both names; tested |
| 2 | The gattling cannon's gun floated above and behind its pedestal | Its own offset. A closer look found more ([gattling.md](../design/gattling.md), "Its look"): guns drawn beneath the pedestals that they stand on, muzzle flashes behind their own barrels, voxels drawn at another size than the original's (D-138), and a badly damaged pedestal that the ground covered. All mended, for upstream's buildings and tanks as well |
| 2 | The Boomer had nothing that could hit a hover transport ashore | Such a transport is a target on water while it floats and a vehicle while it doesn't; two cases of `boomer` |
| 2 | The note said that a frozen Boomer stays cloaked | Corrected: its cloak drops |
| 2 | The Boomer fires without surfacing | Open: M5c settles it for every cloaked type |
| 3 | A vehicle told to leave the bunker with nowhere to go stood in it without its bonus, and another was let in on top of it | It drives clear of the bunker before anything else, and the bunker waits for that; seven cases |
| 3 | A vehicle that a temporal beam holds inside gave its place up as soon as it was told to move | It keeps its place until the beam lets go; `held-inside` |
| 3 | ModEnc has a vehicle in a bunker out of reach of the shortest weapons | An open question of the note |
| 4 | A terror drone could leap out of the beam that holds it | Its leap waits; the lint asks for it; `drone-does-not-leap` |
| 4 | A chronoshift that waited for a vehicle's last step was lost when the beam took it | It happens; `shifted-in-its-step` |
| 4 | A miner told to stop just before the beam took it went back to its harvest once it landed | It stays; `stopped-miner-stays` |
| 4, 5 | Some sentences said more about the game's own files than our notes may (D-130) | Reworded |
| 5 | The note on the beam promised that no vehicle is held on the ground for good | Narrowed: a robot tank that loses its control centre on its way out of the factory is (D-110) |

## Pull requests

M4f goes up as five stacked PRs on M4e's third part, since its code came to more than four times the
3,000 lines at which CLAUDE.md splits a PR. The counts are changed lines, added plus removed, against
the part below, from `git diff --numstat`; the test maps' generated `map.bin` files are left out. Each
part also holds the merges of the part below it. The first one into part 1 (`019e100`) and into part 3
(`2d4f07b`) hold code and tests of their own, told below the table, which reading commit by commit would
miss.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|------|
| 1 | `m4f-1-gattling-ship-repair` → `m4e-mutation-reveal` | 7: `ba2f5a6` to `d9c96ab`, `e59d443` | 2,415: Python 673 and its tests 764, C# 579 and its tests 360, TOML 22, YAML 17 | 341 |
| 2 | `m4f-2-gattling-boomer` → part 1 | 7: `26999d0` to `10ae5e6`, `7d537d0`, `ddd45d5` | 2,159: Lua 1,416, YAML 693, Fluent 24, TOML 18, Python tests 5, luacheck's list 3 | 86 |
| 3 | `m4f-3-tank-bunker` → part 2 | 5: `48a23ea` to `a3b8d4e` | 3,157: C# 849 and its tests 74, Python 429 and its tests 744, Lua 728, YAML 272, TOML 53, Fluent 5, luacheck's list 3 | 291 |
| 4 | `m4f-4-magnetron` → part 3 | 15: `d399967` to `d519f25` | 3,683: C# 753 and its tests 462, Lua 1,364, Python 102 and its tests 435, YAML 476, TOML 79, Fluent 8, luacheck's list 4 | 380 |
| 5 | `m4f-vehicles-ships` → part 4 | 10: `ded211c`, `b5920eb`, `cf034ca`, `c59e5ad` to `23c9954` and this report's two | 1,263: Lua 355, Python 154 and its tests 237, C# 152 and its tests 197, YAML 125, TOML 43 | 120, and this report |

Parts 3 and 4 are over the 3,000 lines. Part 3 would pass only by leaving its map, which is what shows
that the bunker works, to a part of its own. Part 4 is one mechanic, the beam, with its map, and the
fixes of two reviews, which belong to the beam almost whole. Part 5 is what the frames and the fifth
review showed.

Part 1 holds the gattling's rate, trait and import, ships' repair beside a naval yard (D-102)
and the inherited removals' fix (D-103). In its first merge the import of the gattlings meets M5a's
rules diff: the diff counts the gattling rows' keys as used, finds the ones that our actor has no
`Gattling` for at its fields, and takes a weapon that the import makes for a stage as ours; and the
engine's index gives each rules node's own keys beside the option that adds the imported values.

Part 2 holds the gattlings' and the Boomer's rules and art, and the test maps of the gattlings, the
Boomer and ships' repair.

Part 3 holds the importer rows the later parts use (the bunker's bonuses and who may enter, and the row
that fills a weapon of ours a unit names), the tank bunker, its click properties for test maps (D-105) and
its map. In its first merge the bunker's bonuses take the `section` that M4e gave a `[[general]]` row,
the removal of `Bunkerable` names its list, a `[[general]]` or `[[range_bonus]]` row whose key is missing
or whose trait no actor of ours has says so, with a test that ties the bunker's rows to our
`^Bunkerable`'s traits, the import tells the rules diff which of the game's weapons fill ours, and the
click orders for test maps keep this part's superset of M4e's.

Part 4 holds the Magnetron, the lift's numbers from the jumpjet keys, its map, and the tests of the
gattling import's refusals. The third review's fixes sit at its end, those to the bunker of part 3 and to
the gattling's note included, since the branch was already pushed. So part 3 on its own still has the
third round's second blocking finding, a game that ends when a bunker changes hands twice: part 4 is to be
merged right after it.

Part 5 holds the look of the beams and of the bunker, the fifth review's fixes, and this report. Each
part's base is the one before it, and the five are merged in order, after M4e's.

## What comes next

M4f ends here. M4g, the last of M4's seven parts, is stacked on this branch. Left by M4f for others:

- **M5** compares the open questions above with the original, and teaches the bot the tank bunker and
  the Magnetron.
- **The five PRs** wait for M4d's, M5a's and M4e's, which come before them in the stack. Each is
  retargeted to `main` once the one below it is merged, and merged in order.

Next: M4g, which keeps `/effort max` on Opus 5.5, PLAN.md's setting for M4.
