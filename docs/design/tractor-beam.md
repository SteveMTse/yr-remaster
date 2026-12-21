# M4f — the Magnetron's tractor beam

One row of `docs/FEATURES.md`: `TELE`, the Magnetron, whose beam lifts an enemy vehicle off the
ground and draws it towards itself, and whose second beam shakes buildings. This note fixes the
approach, the interfaces and the tests before any of it is built.

Sources: ModEnc's pages on `IsMagBeam`, `IsLocomotor`, `Locomotor`, `JumpjetControls`,
`JumpjetHeight`, `JumpjetClimb`, `JumpjetCrash`, `JumpjetSpeed` and `NoParachuteMaxFallRate`
(2026-12-16); the engine's `Mobile`, `Parachute`, `Parachutable` and `Carryall`, read in its source
(studies 1011 and 3003); cookgreen/Yuris-Revenge's `Tractable`, `TractorWarhead` and
`TractionFallToEarth` (GPL-3.0, `master`, read, not copied).

## How the original's beam works (ModEnc)

- A weapon with `IsMagBeam=yes` draws a wave between its firer and its target. A warhead with
  `IsLocomotor=yes` gives the vehicle it hits another locomotor for as long as the beam holds
  it, and the Magnetron's gives the jumpjet's: the vehicle rises and is drawn along as a jumpjet
  is. Only vehicle and aircraft types can be given a locomotor this way.
- The lift takes the vehicle's own jumpjet keys, whose built-in defaults ModEnc gives:
  `JumpjetHeight` 500 leptons above the ground, `JumpjetClimb` 5, `JumpjetCrash` 5 and
  `JumpjetSpeed` 14. ModEnc calls a height under 208 leptons void, and a vehicle climbing below
  208 leptons doesn't yet count as in the air. `[JumpjetControls]`, which would set other
  defaults, ModEnc believes obsolete in Yuri's Revenge.
- The beam has no effect on a vehicle inside a tank bunker: the attack goes on, and the vehicle
  stays inside. Nor does it affect a unit already more than 128 leptons up.
- Let go, the vehicle falls at its climb and crash speeds added together; neither gravity nor a
  parachute's rate applies.
- The Magnetron's second weapon, also a wave, has no such warhead: it harms what it hits, and its
  warhead's armour table aims it at buildings.

ModEnc doesn't say how close the vehicle is drawn, whether it fires while held, or what a fall
does to it where it lands. Those are M5's to compare in play (open questions 1 to 3).

## Behaviour

- **The beam.** `TractorBeamWarhead`, like the temporal beam's warhead, acts only on the actor its
  weapon was aimed at, and holds it for twice its firer's reload (with the firer's reload
  modifiers), so a beam that keeps firing holds it without a break (D-052's window).
- **Who is lifted.** Every vehicle of `^Vehicle` takes `^Tractable`: our ground vehicles. Ships,
  aircraft and infantry are not lifted, nor is a hover transport, a ship that drives ashore;
  whether the original lifts ships is open question 4, and ModEnc says it lifts aircraft too,
  which ours never are. The template gives a target type of its own, `Tractable`, which is all
  that the beam aims at besides what hangs. A frozen vehicle is no target for the
  beam (D-052), and a lifted one none for the temporal beam or a terror drone, as a unit under its
  parachute isn't. A vehicle inside a tank bunker is hit but not lifted, as in the original: a
  trait that implements `IPreventsLift`, here `Bunkerable` while its vehicle is inside, keeps it
  on the ground (D-107).
- **One beam at a time.** The first beam holds the vehicle. Another beam's hits change nothing
  while the first still holds it, and take it once the first lets go, but only once it is no
  higher than `MaxTakeHeight`, 128 leptons: no beam takes a vehicle that is still falling from
  higher up, as the original's has no effect on a unit already in the air (D-107).
- **Stopped.** The first hold grants `stopping`, on which the vehicle takes no order, since each
  would give it more to do, and cancels what it is doing. The engine lets nothing cut short a step
  between two cells, nor the drive out of a factory or a transport, and a vehicle drives clear of
  a bunker before anything else, so the vehicle ends that first. Lifted before, it would go on
  with the drive once it has landed, and jump back to where the beam took it. What it does is
  cancelled again on every tick until it is idle: a cancelled repair would send it on to the
  depot's rally point, and a unit it blocks may nudge it (D-110). Only a chronoshift that waits
  for such a step to end is left to happen, as it would at any other moment.
- **Rising and drawn.** On the first tick it is idle, the vehicle rises at its climb speed to its
  lift height, then is drawn towards the beam's firer at its drag speed, until its centre is
  `HangDistance` from the firer's, where it hangs, or just outside the beam's minimum range where
  that is farther, as a beam that can't fire lets go (D-111). It doesn't turn. `Tractable` places
  it itself, at the same height above the ground under it as it crosses, and the cell it occupies
  follows the cell under it, so that no unit drives under it.
- **One vehicle over a cell.** Two that hang over one cell would come down on each other, so a beam
  draws none to a cell another hangs over: it hangs short of it. A vehicle on the ground under one
  that hangs, though held, waits there until the other has gone (D-110).
- **While lifted** (from when it rises until it is back on the ground) the vehicle has `lifted`:
  its `Mobile` pauses, it takes no one aboard and lets no slave in or out, and it takes no order
  but to attack or to stop, so its weapons still fire at what they reach from where it hangs. From
  208 leptons up it also has `airborne`: it stops being a ground target, for weapons and for
  repairs, and becomes an air target, `Air`, which the beam's weapon can still aim at as `Lifted`.
  Mind control still reaches it, as it reaches aircraft.
- **Let go.** The beam lets go once its window ends (its firer stopped firing, or the vehicle left
  its reach), at once when its firer dies, leaves the world or changes hands, and at once when
  the vehicle changes hands. The vehicle then falls at its climb plus crash speed, moving across
  to the centre of the cell under it as it falls.
- **Landing.** On the ground, it lands on that cell if it could drive onto it, crushing what it
  would crush driving there, and fights on, unharmed by the fall. Otherwise, over water, a cliff,
  a building or a unit it can't crush, it is killed, as the engine kills a paradropped unit that
  lands where it can't stand, and the beam that let it go gets the kill.
- **Back to work.** A harvester taken from its harvest goes back to it once the beam has let go and
  it is on the ground, as a harvest is the one thing a vehicle does that its owner didn't order and
  nothing else starts again. So does one whose harvest was still to come: a new one on its way out
  of the factory, or one that unloads. An order it takes while it hangs, to stop or to attack, or a
  new owner ends that, and so did an order to stop just before the beam took it, though it was
  still ending a step. Every other vehicle stays where it lands, without the order it had.
- **Moved by anything else**, such as a chronoshift or a script's teleport, the vehicle is let go
  where it now is, and falls from there if it is in the air.
- **Passengers** of a lifted transport stay inside through the lift and the landing; killed in the
  air, the engine kills them with it, as it does an aircraft's. A slave miner's slaves go free, as
  they do when it is lost on the ground, but out at sea, with no shore beside it, they are lost
  with it.
- **The buildings' beam.** The Magnetron's second armament fires its second weapon at buildings
  only, as a wave that harms.
- **The beams' look.** Both weapons fire `RadBeam`, the desolator's wave, in a colour and a size
  of our choosing, thick enough for a player to see what holds a vehicle, until M5 looks at the
  original's.
- **The beams' damage.** A wave lands on its target's centre, not on the actor, and a warhead
  that harms only the actor it lands on harms nothing there. So each weapon's damage spreads
  from that centre, as upstream's chrono legionnaire's wave does, too short a way to reach any
  actor but its target.

## Interfaces

- `TractableInfo : ConditionalTraitInfo, Requires<MobileInfo>`: `StoppingCondition` and
  `LiftedCondition` (both required), `AirborneCondition`, `AirborneHeight` (832), `LiftHeight`
  (1c976), `ClimbSpeed` (20), `CrashSpeed` (20), `DragSpeed` (56), `HangDistance` (1c512),
  `MaxTakeHeight` (512) and `DeathTypes` for a fatal landing. The numbers are ModEnc's in our
  units: four per lepton, and one tick a frame.
- `IPreventsLift`: `PreventsLift(self)`, true while a trait keeps its actor from being taken by a
  beam; `Bunkerable` implements it.
- `Tractable : ConditionalTrait<TractableInfo>, ITick, ISync, IResolveOrder, INotifyOwnerChanged`:
  `IsStopping`, `IsLifted`, `Holder` (the firer of the beam that holds it, or null) and
  `Hold(self, firer, minRange, window)`, which the warhead calls with its weapon's minimum range.
- `LiftMotion`, pure integer arithmetic the trait steps with, unit-tested: `Rise`, `Fall`,
  `HangDistance`, how far from the firer the vehicle hangs, and `Drag`, the step across that stops
  there.
- `BeamHold`, shared with the temporal beam's warhead: the actor a beam's weapon was aimed at, and
  the window a hit holds it for.
- `TractorBeamWarhead : Warhead`: no fields of its own; it needs a weapon with a reload.
- `TractableProperties` for scripts: `IsLifted` and `LiftedBy`.
- A lint, `CheckTractableActors`: on its `LiftedCondition`, an actor with `Tractable` has a `Mobile`
  that pauses, and so does an `AttackLeap`, if any, since a leap takes the actor out of the beam,
  and a `Cargo`, a `SlaveMinerParent` and a `SlaveDock`, if any, are off.

## Rules and import

- `mods/yr/rules/lift.yaml`, loaded after `frozen.yaml`: `^Tractable` (the trait, the orders a
  stopping and a lifted vehicle refuse and the air target that starts at `airborne`), inherited by
  `^Vehicle`, whose `Mobile` pauses on `chronodisable || lifted`. The ground targetables'
  conditions are restated there with `airborne` or `lifted`, after `frozen.yaml`'s, as they keep
  its `chronodisable`. The five vehicles whose own rules pause `Mobile` on more add `lifted` there,
  and so do the five with a `Cargo`, the terror drone with its leap and the slave miner with its
  two traits, which the lint checks (D-108).
- `tele`, the Magnetron, on the Yuri side, built at its war factory, with its two armaments, its
  weapons with the other beams', its art and its place in the AI's vehicle lists.
- The importer writes a vehicle's own `JumpjetHeight`, `JumpjetClimb`, `JumpjetCrash` and
  `JumpjetSpeed` into its `Tractable` with `[[actor]]` rows; a vehicle that sets none keeps
  ModEnc's defaults, the trait's own, which M5's rules diff compares with the rows'
  (D-135). Three new conversions read them: `jumpjet_height`, in whole
  leptons, which refuses a void height under 208; `lepton_rate`, leptons a frame with a fraction,
  rounded half up to world units a tick; and `climb_rate`, which refuses a climb that rounds to
  nothing, as it would never lift its vehicle. A refused value keeps the trait's and is reported
  (D-109).
- The Magnetron's cost, strength, speed and sight come in as every unit's do. Its weapons, which
  our rules name for what they do, `TractorBeam` and `MagneticWave` and their veterans', the
  importer fills from the weapons its section names, with `[[unit_weapon]]` rows (D-106).

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| The Magnetron ordered from a war factory | The Yuri war factory builds it | Its rules | `built-at-factory` |
| A beam hits a tank | It stops, rises to its lift height and is an air target from 208 leptons | `Hold`, `LiftMotion.Rise` | `lifts` |
| Held at its height | It is drawn to the Magnetron and hangs `HangDistance` from it | `LiftMotion.Drag` | `drawn-in` |
| The beam's minimum range is longer than `HangDistance` | It hangs just outside that range, and the beam holds it | `LiftMotion.HangDistance` | `hangs-in-reach` |
| A click on a cell while lifted | No order; it stays held | `RejectsOrders@lifted` | `move-refused` |
| Lifted, aimed at | A ground gun can't aim at it; an anti-air gun can | `airborne` | `air-target` |
| A click on the Magnetron while lifted | The tank attacks it, and its gun hits | `RejectsOrders@lifted` lets attacks through | `fires-while-lifted` |
| Berserk while lifted | It takes no order at all, and fires at whatever it reaches | `RejectsOrders@lifted` needs `!berserk` (D-120) | `lifted-stays-berserk`, in `berserk-gas` |
| The Magnetron killed | The tank falls where it hangs and lands unharmed | The firer's target turns invalid | `falls-unharmed` |
| The Magnetron stops firing | The tank falls once the window ends | The window | `stop-lets-go` |
| Let go over water | It is killed as it lands | `CanEnterCell` | `dropped-in-water` |
| A slave miner let go over water | It is killed as it lands; its slaves come out on a shore beside it, and out at sea are lost with it | `SlaveMinerParent` puts none where it couldn't stand | `slaves-drown`, out at sea |
| Let go over a building | It is killed as it lands | `CanEnterCell` | `dropped-on-building` |
| The tank taken under control | It falls, and serves its new owner | `INotifyOwnerChanged` | `vehicle-controlled` |
| The Magnetron taken under control | Its beam lets go | The firer's target turns invalid | `magnetron-controlled` |
| A second Magnetron's beam | The first keeps the tank | One beam at a time | `first-beam-holds` |
| The first Magnetron killed, the second firing | It takes the tank only once it has fallen to `MaxTakeHeight` | `MaxTakeHeight` | `falling-not-taken` |
| A tank inside a tank bunker | Hit, but stays inside, on the ground | `Bunkerable`'s `IPreventsLift` | `bunkered-stays` |
| A transport with a soldier inside | It lands with the soldier still inside | `Cargo` | `transport-lifted` |
| Infantry | No target for the beam | No `Tractable`, no target type | `infantry-not-lifted` |
| A hover transport, ashore too | The same | The same | — |
| A building | Harmed by the second beam | Its armament | `building-harmed` |
| Teleported while lifted | Let go at once; it stands where it was sent | The position it was left at | `teleported-let-go` |
| Chronoshifted as the beam hits it between two cells | Shifted once its step is over; it stands free where it was sent | `Tractable` leaves a waiting `Teleport` alone | `shifted-in-its-step` |
| A terror drone that hangs in the beam, ordered to attack a tank beside it | It leaps at nothing, and hangs on | Its leap pauses on `lifted` | `drone-does-not-leap`, the lint |
| Hit while it drives | It finishes its step, then rises from the centre of the cell it ends on | `Tractable` waits until it is idle | `lifted-while-driving` |
| Hit while it drives into a bunker, out of one or out of a factory | It ends the drive, then rises, and stays where it lands; one that units hem in beside its bunker rises once it has driven out | `Tractable` waits until it is idle | `lifted-while-entering` into a bunker, `lifted-while-leaving` out of one, `new-miner-goes-out` out of a factory |
| Hit while a depot repairs it | The repair's step ends, it leaves the depot's cells and rises there, instead of driving on to the rally point | `Tractable` cancels what the repair queues as it ends | `lifted-off-depot` |
| A robot tank that has lost its control centre on its way | It ends its step and stops; a beam lifts it as any other, and it stays where it lands | The engine pauses a drive only between steps, and a paused one still ends once it is cancelled | `robot-lifted` |
| Ordered while it ends its drive | No order is taken | `RejectsOrders@stopping` | `lifted-while-driving` |
| Let go before it has ended its drive | It stands where the drive ends, never lifted, and takes orders again | `Release` before `lifted` | `let-go-early` |
| A soldier ordered into a lifted transport | The order comes to nothing; once it has landed, another has them board | `Cargo` off on `lifted` | `boarding-refused` |
| A slave miner lifted with slaves in or out | No slave goes in or out until it has landed | `SlaveMinerParent` and `SlaveDock` off on `lifted` | the lint |
| A miner taken from its harvest | It goes back to it once let go, unless told to stop while it hung | `Tractable` queues the harvest again | `miner-goes-back` |
| A miner told to stop, taken before its step has ended | It stays where it lands | A harvest that is ending already was ended by its owner | `stopped-miner-stays` |
| A new miner taken on its way out of its factory | It goes out to harvest once let go | Its first harvest waits behind the drive, where `Tractable` finds it | `new-miner-goes-out` |
| A miner taken while it unloads | The same, and it delivers what it still carries | The engine queues the next harvest as an unloading ends, cancelled or not | `unloading-miner` |
| Two beams draw two tanks to one place | They hang over cells of their own, and both land unharmed | One vehicle over a cell | `apart-in-the-air` |
| A beam holds a tank under one that hangs | It stays on the ground until the other has gone | One vehicle over a cell | `none-from-below` |
| Let go over a vehicle it can't crush | It is killed as it lands | `CanEnterCell` | `none-from-below` |
| The Magnetron dies as its beam lands | The beam holds nothing, and the vehicle goes on | `Hold` asks whether the firer is in the world | `firer-dies-first` |
| Killed while lifted | It dies in the air, with its passengers, and a slave miner's slaves go free and come down under it; our vehicles leave no husk | The engine, `SlaveMinerParent` | `transport-shot-down`, `miner-shot-down` |
| Frozen by a temporal beam | No target for the beam, nor a lifted one for the temporal beam | D-052 | freeze check |

## Alternatives

- **A locomotor swap**, as the original. Rejected: the engine has no locomotor that another trait
  drives, and `Mobile`'s locomotor is fixed at creation.
- **The vehicle carried as a carryall's cargo**, out of the world and drawn by its carrier.
  Rejected: the original's lifted vehicle stays in the world, a target, and fires.
- **The engine's `Parachute` activity for the fall.** Rejected: it shows the vehicle's parachute,
  falls at one rate, and as an activity it would fight `Tractable` for the vehicle's queue.
- **Pausing every vehicle's attacks while lifted**, as the temporal beam's freeze does. Rejected:
  the original's vehicle fires while held, as the community implementation also lets it.
- **Fall damage**, as the community implementation deals a quarter of the vehicle's strength.
  Rejected until M5 compares it: ModEnc documents none.

## Test map

`tractor-beam`, on the boomer map's ground with its sea, with the cases above. Its rules fix every
number they count on: the Magnetrons' weapons, reach and reload, the lift's height and speeds, the
tanks' and the building's strength. Its guns' damage comes from warheads of its own, as the
imported warheads' versus would make a hit's damage depend on the original's armour.

## Open questions

1. How close the original draws a vehicle to the Magnetron before it hangs.
2. Whether a vehicle the original's beam holds fires its weapons.
3. What a fall does to a vehicle that lands on open ground, and where exactly it comes down.
4. Whether the original's Magnetron lifts ships, which are vehicle types there.
5. The unit of `JumpjetSpeed`: read here as leptons a frame, like `JumpjetClimb`.
6. Whether the original's miner goes back to its harvest once let go, as ours does.
7. How close two lifted vehicles come to each other in the original.
