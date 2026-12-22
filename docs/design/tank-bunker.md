# M4f — the tank bunker

One row of `docs/FEATURES.md`: `NATBNK`, a building a single vehicle drives into, where it gains
the bonuses of firing from cover. This note fixes the approach, the interfaces and the tests
before any of it is built.

Sources: the engine's `Enter`, `Cargo`, `Passenger`, `RideTransport`, `UnloadCargo`, `Mobile` and
`Attack` activity, read in its source; ModEnc's pages on the original's `Bunker`, `Bunkerable`,
`BunkerDamageMultiplier`, `BunkerROFMultiplier` and `BunkerWeaponRangeBonus` keys (2026-12-16);
cookgreen/Yuris-Revenge's bunker traits (GPL-3.0, `master`, read, not copied).

## How the original's bunker works (ModEnc)

- A building with `Bunker=yes` takes one vehicle whose `Bunkerable` holds; the original admits only
  a vehicle with a turret that doesn't hover. The vehicle stops at the building's centre, its
  body turned south.
- The vehicle stays in the world: it is drawn there, it fires its own weapons, and enemies can
  attack it, except with a weapon of less than a cell and a half of reach.
- Inside, its weapons deal `BunkerDamageMultiplier` times their damage, fire `BunkerROFMultiplier`
  times as often, and reach `BunkerWeaponRangeBonus` cells farther, all from `[CombatDamage]`.
- Sounds play as the walls go up and down (`BunkerWallsUpSound`, `BunkerWallsDownSound`).

ModEnc documents no armour for a vehicle inside. Whether the original gives it any, and how a
player gets it out, is M5's to compare in play (open questions 1 and 2).

## Behaviour

- **The bunker** (`natbnk`) is a building that holds at most one vehicle, built once its owner has
  a Yuri construction yard, as our rules' `~structures.yuri` asks. Its size is one cell in our
  rules until the importer writes the original's, as for every building. It takes no vehicle until
  it stands, nor once it is sold (`build-incomplete`).
- **Entering.** A vehicle that can be bunkered takes an order to enter an empty allied bunker, with
  the enter cursor. It drives next to the bunker, then into it, to the bunker's centre, and
  turns its body to the bunker's facing. One vehicle on its way reserves the bunker, so a second
  is refused.
- **Inside**, the vehicle's own traits grant `bunkered` while it is in, which its three bonuses ask
  for. Its turret turns and its own attacks fire. It stays a target and takes damage as it would
  outside. A gattling inside spins up from its own attack's aim, as outside
  (`docs/design/gattling.md`).
- **Staying put.** Every move a vehicle that can be bunkered makes through its `Mobile` goes
  through `Bunkerable`'s move wrapper (the engine's `IWrapMove`, as a deployed unit undeploys
  before it moves). Inside, a move is dropped together with the activity it serves, unless the
  vehicle may leave: an attack on a target out of reach ends, so that the vehicle's
  auto-targeting can pick one in reach, rather than waiting on a move that never comes.
- **Leaving.** The vehicle may leave once an order of `LeaveOrders` (move, attack-move, scatter,
  guard, enter a transport, repair, the grinder) comes after its latest order of `StayOrders`
  (attack, force-attack, stop) or into a bunker; an order in neither list, such as a change of
  stance, changes nothing. Its next move then leaves: the vehicle loses `bunkered` and drives
  clear of the bunker, from its centre to the vehicle's own cell's and on to the free cell beside
  it that lies nearest to where the move goes, and only then begins the move. Nothing cuts that
  drive short, neither another order nor the stop key, and it doesn't count on the move to take
  the vehicle out: one to a cell that nothing leads to ends where it begins, and a guard whose
  charge stands beside the bunker is near enough already. The engine paths out of a blocked cell
  next to an open one, which the cell under the centre of a bunker no more than two cells across
  one way or the other always is, and `TankBunker` refuses a bigger building as the rules load.
  The bunker takes the next vehicle once this one is on the cell beside it. An order into another
  bunker leaves this one first. A script's `EnterBunker(bunker)` gives the player's order, and its
  `LeaveBunker()` leaves and drives out to the nearest free cell. A script's `Move` builds the
  engine's move activity itself, which no wrapper sees, so it takes the vehicle off the bunker's
  centre and out, as a chronoshift does.
- **Queued orders.** Orders are read as they come, so the latest decides: a move queued after an
  order into a bunker leaves once the vehicle is in, but one queued between orders into two
  bunkers is dropped in the first. A refused order into a bunker, such as a click on a full one,
  decides nothing.
- **The bunker gone.** Destroyed or removed, the bunker lets its vehicle go where it stands: the
  vehicle stops, loses its bonuses and drives back to its cell's centre. Sold or disabled, the
  bunker sends it out to the nearest free cell, as the building stays a while.
- **Owner changes.** A vehicle taken under control, or whose bunker is taken, so that the two are
  no longer allies, leaves the bunker and drives to a free cell beside it.
- **The vehicle gone.** A vehicle killed or removed inside leaves the bunker empty; so does one
  moved away from the bunker's centre by anything else, such as a chronoshift.
- **Held by a temporal beam**, a bunker takes no vehicle in; the vehicle inside keeps its place
  and its bonuses (D-052). A held vehicle inside neither fires nor leaves, as anywhere: told to
  leave, it stays the bunker's until the beam lets it go.
- **Which vehicles.** Our rules give the bunkerable template to the vehicles whose rules give them
  a turret and a turreted attack: the Rhino, the Grizzly, the Apocalypse, the Tesla tank, the flak
  track, the IFV, the prism tank, and with the Rhino's rules the Lasher, the gattling tank and the
  Magnetron. The robot tank hovers in our rules, and ModEnc says the original takes no hovering
  vehicle in; the miners are left out because a miner inside would stop harvesting. The importer
  takes the template's trait away from a vehicle whose section sets `Bunkerable=no`.
- **The bot** builds no bunker, as it has no way to send a vehicle into one; it defends one it
  owns as it does its other buildings, through its `ProtectionTypes`.
- **The import.** `[[general]]` rows read two keys from `[CombatDamage]` into the
  template's multipliers: the damage multiplier as a percentage, the rate-of-fire multiplier as
  the reciprocal percentage of the reload. The range bonus is additive in the original and a
  percentage in the engine, so a `[[range_bonus]]` row turns it into each vehicle's percentage of
  its first weapon's reach: exact for that weapon, close for a second of similar reach.

## How it is drawn

An empty bunker is a plate in the ground, which vehicles drive onto; its walls stand only round a
vehicle inside, one behind it and one before it. Each part is an animation of its own in the game's
art, with one for the damaged building beside it; which key of the art rules names which part stands
in the art list (`tools/import/art_sequences.toml`).

- **The plate** is the building's body (`idle`, `damaged-idle`).
- **The walls** are two overlays, `WithRaisedOverlay`, on the bunker's `OccupiedCondition`: they rise
  as the vehicle is taken in, stay up while it is there, and sink once it has gone, from whatever
  height they have reached: the walls that sink are the rising ones played backwards, so any
  animations of sinking walls that the art has stay unused.
- **Depth.** The engine draws by depth as well as by order, and each part has a depth of its own.
  - The plate follows the ground's (`ZRamp: 1`), so whatever drives onto it is drawn over it. So does the
    build-up, which a sale plays backwards: at a building's depth it would hide the vehicle that drives out.
  - The back wall stands at one depth, just before the bunker's centre: under the vehicle inside, and
    over what stands behind the bunker.
  - The front wall falls back from its corner towards both ends, by the depth sprite that upstream's
    buildings have, and stands nearer than a building of this size would: over the vehicle's lower
    part, and under whoever stands before the bunker or at its ends. At one depth it can't do both,
    since a soldier at an end stands hardly nearer the viewer than the vehicle is drawn.
- **Their speed and their sounds** come with M5's work on the rates and sounds of every building's
  animations; until then they move at the engine's default rate.

No map can see any of this. The report's screenshots show it, with a vehicle inside and soldiers on
every side.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| The bunker ordered from a yard | Built and placed as any building of the side | Its rules | `built-at-yard` |
| A tank ordered into an empty allied bunker | It drives in and sits at the bunker's centre | `EnterBunker` | `enters` |
| A second tank ordered into it | Refused while the first is in or on its way, and once that leaves, until it has driven clear | The bunker's reservation; `TankBunker` looks at who stands under its centre | `full-refused`, `next-waits` |
| A vehicle that can't be bunkered, or an enemy's bunker | Refused | The rules; the order's targeter | `not-bunkerable`, `enemy-refused` |
| Inside, firing at a tank | More damage a hit, hits closer together, and reach beyond its own | The three multipliers on `bunkered` | `reaches-farther`, `fires-harder`, `fires-faster` |
| Ordered to attack beyond its reach | It stays in, and the attack ends | The move wrapper drops the chase with its attack | `holds-on-attack` |
| Ordered to move | It leaves, loses the bonuses and moves | `LeaveOrders` | `leaves-on-move` |
| Ordered to guard a tank beside the bunker | It drives clear, though it was near enough where it was | `LeaveBunker` drives clear before any move | `guard-leaves` |
| Ordered to a cell that nothing leads to, as one cut off by water | It drives clear, and the move ends there | The same | `cut-off-cell` |
| Told to stop, or given another order, as it drives out | It ends the drive first | `DriveClear` can't be interrupted | `stopped-on-its-way` |
| Ordered to move while a temporal beam holds it inside | It keeps its place, and leaves once the beam lets go | `LeaveBunker` waits while `Mobile` is paused | `held-inside` |
| Units on every cell beside the bunker, its own side's or an enemy's | It drives out once one of them has gone; until then it stays the bunker's, with the bonuses, and another order takes the place of this one | `LeaveBunker` asks them to make way (`WayOut`), which only idle friends do, and looks again every ten ticks | `hemmed-in`, `friends-make-way` |
| The same, and the bunker is sold, destroyed or taken | It loses the bonuses and waits on its cell; it fires on what it is told to in reach, but drives nowhere until one of them has gone, or, the bunker being gone, the cell is its own | `DriveClear` asks and looks in the same way, and can't be interrupted | `ringed-in-taken`, `held-in-the-ruins` |
| Every way out closed by buildings | It stays on its cell without the bonuses, and takes the next order, as the one back into the bunker | `DriveClear` ends where no unit stands on a cell that it could go to | `walled-in` |
| A cliff beside the bunker, on the side of the order | It drives out beside the cliff and round it | `DriveClear` asks whether the step up is one to drive, which the engine's `CanEnterCell` doesn't | `beside-a-cliff` |
| A script's `LeaveBunker()` | It drives clear of the bunker, which is empty again | `DriveOut` | `script-leaves` |
| A script's `Move` | It leaves and goes on to the cell; the bunker is empty again | Moved off the bunker's centre | `script-move-leaves` |
| The bunker destroyed, or sold | The vehicle, unharmed by the release, stays on its cell, or drives out | `INotifyKilled`, `INotifySold` | `bunker-destroyed`, `bunker-sold` |
| The vehicle killed inside | The bunker takes another | `INotifyKilled` on the vehicle | `vehicle-killed` |
| The vehicle taken under control | It leaves and serves its new owner; the bunker is free | `INotifyOwnerChanged` | `vehicle-controlled` |
| The bunker taken by an enemy | Its vehicle drives clear of it and keeps its owner | `INotifyOwnerChanged` on the bunker | `bunker-taken` |
| The bunker taken by an enemy and back before the vehicle gets there | The vehicle drops the order and stops; a new one takes it in | `EnterBunker` asks whether its target still stands: one that changed hands doesn't, though an ally has it again | `changed-hands-twice` |
| A bunker of two cells by two, whose centre is no cell's | The vehicle drives to the corner the four cells share, and back to a cell's centre as it leaves | `MoveIntoTarget`, `ReturnToCell` | `wide-bunker` |
| A gattling tank inside | It spins up as outside | Its own attack aims | `gattling-inside` |
| The bunker held by a temporal beam | It takes no vehicle in, and takes one once the beam lets go | `PauseOnCondition: chronodisable` | `held-refuses` |
| The bunker still being built | It takes no vehicle in, and takes one once it stands | `RequiresCondition: !build-incomplete` | `unfinished-refuses` |
| Chronoshifted away | It leaves the bunker, which takes another | `INotifyCenterPositionChanged`, as a script's `Move` | — |
| A move queued after the order into the bunker | It leaves once in | The order of `LeaveOrders` came last | `queued-move-leaves` |
| A transport carrying it off | Can't happen: an order into a transport takes it out first | `LeaveOrders` | — |
| The bunker damaged or repaired while its walls are up | They change to their other set where they stand, and go on from there | `WithRaisedOverlay` keeps the frame | the screenshots |
| The bunker sold or taken while its walls are up | Its vehicle drives out, and the walls sink behind it | `occupied` ends as the vehicle goes | the screenshots |

## Alternatives

- **The vehicle as cargo** (the engine's `Cargo`, as the bio reactor, with the bunker firing the
  vehicle's armaments through a port, as garrisons do; cookgreen's approach). Rejected: the vehicle
  leaves the world, so it isn't drawn and its turret doesn't turn, and enemies hit the bunker,
  not the vehicle, where the original keeps the vehicle in the world.
- **The vehicle on a cell the building leaves open**, as a service depot does. Rejected: the
  original's bunker covers its centre, and units passing through would stop on it.
- **`Mobile` paused while bunkered**, with the leave orders unpausing it. Rejected: a paused chase
  keeps its attack locked on a target out of reach, so the tank would neither fire at another
  nor leave; the order's move starts at the centre of the vehicle's cell, half a cell from an
  even-sized bunker's centre, so the vehicle would jump; and which of `Mobile` and `Bunkerable`
  resolves an order first depends on the order of their rules.
- **Moves that wait in the wrapper** until an order lets them go. Rejected for the same lock: a
  waiting chase keeps its attack on the target that drove away.
- **Deciding at the order** whether its moves leave. Rejected: a wrapper may be made before or
  after `Bunkerable` sees the order, as traits resolve orders in the order of their rules, and
  an attack-move's or a guard's moves are made later. The wrapper decides as its move starts,
  after every trait has resolved the order, and drives the vehicle back to its cell first.
- **The walls as the engine's `WithIdleOverlay`,** with the rising walls as its `StartSequence`. It
  plays that sequence once, as the building is created, and has no way back down. Rejected.
- **An engine patch for an additive range bonus.** Rejected for now: the importer's percentage is
  exact for a vehicle's first weapon, and the engine's range modifiers are percentages throughout.

## Interfaces

- **`TankBunker`** (`OpenRA.Mods.YR/Traits/TankBunker.cs`), on the building, a pausable
  conditional trait: `Facing` (the vehicle's body inside), `OccupiedCondition`. `Occupant`;
  `CanTake`, `Reserve`, `Unreserve`, `TakeIn`, `Release`. It lets its vehicle go when it is
  killed, sold, removed or disabled, and sends it out when the two are no longer allies. It needs
  a `Building`, no more than two cells across one way or the other. Any vehicle that can be
  bunkered fits any bunker, as in the original, so there are no kinds.
- **`Bunkerable`** (`OpenRA.Mods.YR/Traits/Bunkerable.cs`), on the vehicle, a conditional trait:
  `Condition`, `LeaveOrders`, `StayOrders`, `Voice`, the cursors and the target line's colour.
  The enter order and its targeter, the move wrapper; `Bunker`, `LeaveRequested`; `CanEnter`,
  `TakeIn`, `Leave`, `LetGo`, `DriveOut`. It leaves when it dies, is removed or is moved off the
  bunker's centre, and drives out when it is disabled or its owner changes to one its bunker's
  owner isn't allied with. An actor with it may not have `GrantConditionOnDeploy`, the engine's
  other move wrapper, as `Mobile` uses only the first.
- **`EnterBunker`** (`OpenRA.Mods.YR/Activities/EnterBunker.cs`): next to the bunker, a
  reservation, a drive to the centre, a turn, the take-in; on the way in it backs out to its cell
  when the bunker can no longer take it or it is canceled. Not the engine's `Enter`, whose last
  step sends the unit back to its cell.
- **`LeaveBunker`** (`OpenRA.Mods.YR/Activities/LeaveBunker.cs`): the move wrapper's activity,
  which also sends a vehicle out that a script makes leave. While units hold every cell beside
  the bunker, it asks them to make way and keeps the vehicle inside. Then it has the vehicle
  leave the bunker and drives it clear, on the side of where the move goes.
- **`DriveClear`** (`OpenRA.Mods.YR/Activities/DriveClear.cs`): the drive out of a bunker, which
  can't be interrupted, and with which a sale or a change of hands sends the vehicle out. From the bunker's centre it goes to the vehicle's own cell's, and from
  there, unless the vehicle may stay on that, to the free cell beside it nearest to the heading.
  Where none is free, it asks the units on them to make way (`WayOut`, which both activities
  use), as a transport asks those on its exits, and waits for one to go; where buildings and the ground hold them all, it ends. The
  engine's own search for a cell to move to keeps a vehicle on its own cell even when a building
  holds it, so a vehicle sent out that way would stay in the bunker's cells.
- **`WithRaisedOverlay`** (`OpenRA.Mods.YR/Traits/Render/WithRaisedOverlay.cs`), on the building: an
  overlay whose `Sequence` plays forwards while the trait is enabled, holds its last frame, and plays
  backwards once it is disabled. `NextStep` decides which way it goes, and is unit-tested.
- **Scripts:** `EnterBunker(bunker)` (the player's order), `LeaveBunker()` and `Bunker` on a
  bunkerable actor, `Occupant` on a bunker. Test maps give the player's orders with
  `ClickOn(actor, queued)` and `ClickAt(cell, queued)` (`ClickOrderProperties`), which resolve the
  order a click would give as the world resolves a player's; a queued click waits for the orders
  before it, as one made with the queue key held does. `PressStop()` gives the stop key's order,
  after which a turreted attack drops its target, where the script's `Stop` leaves it firing.
- **Freeze check:** `CheckFrozenActors` requires a `TankBunker` to pause on the frozen condition.
- **Rules:** `mods/yr/rules/bunker.yaml`, loaded after the vehicles' files, holds `^Bunkerable`
  (the trait and the three multipliers), the vehicles' `Inherits@bunker` and `natbnk`;
  `frozen.yaml` holds the freeze rule. The bunker's sequences, its art row and its description
  sit with the other buildings'.
- **Art importer:** the plate, the walls and their depths, through the list's `whole` and `depth`
  (`docs/design/m3a-rules.md`, "Building animations from the art rules").
- **Importer:** `[[general]]` rows that read `[CombatDamage]` (D-096) and the `reciprocal_percent`
  conversion for the damage and rate bonuses; the `[[range_bonus]]` row, which reads a vehicle's
  first weapon of `Primary` and `Weapon1`; a `[[removal]]` row for `Bunkerable`, which takes the
  three multipliers away with it, as nothing would grant their condition.
- **Test map** `tank-bunker`, with the cases above. Its rules fix every number a case counts on:
  the three bonuses, the weapons' damage, reach and reload, the tanks' and the bunker's strength,
  the bunker's size of one cell, the gattling's stages, and the beam's and the controller's
  weapons. Upstream's blank map has neither water nor a cliff: `tools/testmaps/flood_map.py` lays the
  ring of water around `cut-off-cell`'s cell, and `raise_map.py` the ground of `beside-a-cliff`, with
  `--rect 173 -61 176 -58 --height 4`.

## Open questions

1. Whether a vehicle in the original's bunker takes less damage, and whether enemies can hit the
   bunker itself while it is occupied.
2. How a player gets a vehicle out in the original: a move order, as here, or another command.
3. ModEnc says that a vehicle with a parasite inside, such as a terror drone, can't enter a bunker.
   Ours takes one, and the drone goes on harming it there.
4. ModEnc says that a weapon of less than a cell and a half of reach can't attack a vehicle inside.
   Ours can: a vehicle inside is a target as it is outside.
