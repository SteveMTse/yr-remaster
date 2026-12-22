# M4g — the floating disc's drain

The Yuri side's floating disc (`disk`) is a hovering craft with a laser for units and
aircraft. Over an enemy's power plant it drains the power, putting the enemy's base out of
power as a spy does; over an enemy's refinery it drains money into its owner's account; any
other building it can drain, such as a defence that needs power, it puts out of power alone.
This note fixes the approach, the interfaces and the tests before any of it is built.

Sources: the engine's code, read in its source; ModEnc's public pages on `DrainWeapon`,
`Drainable`, `DrainMoneyAmount`, `DrainMoneyFrameDelay`, `DrainAnimationType`,
`BalloonHover`, `Vertical`, `Powered`, `ElectricAssault`, `TurretSpins` and `DiskLaser`;
upstream's Kirov; `UnitClass::Rotation_AI` in EA's published source of the first Red Alert;
Wenbo's files, through the importer, for every number and for which buildings can be drained.
None of these is typed here.

## What the original does (ModEnc)

- A `DrainWeapon` fires only at an object marked `Drainable`, and only while its firer is
  over a cell of the building's foundation; a firer with `BalloonHover` and a `Vertical`
  projectile moves over its target to attack, whatever its weapon's range. The weapon
  doesn't fire anything: it acts on the building and its owner while it keeps attacking.
- Against a building with `ResourceDestination`, every `[CombatDamage]
  DrainMoneyFrameDelay` frames it moves `DrainMoneyAmount` of money from the building's
  owner to the firer's. Against one whose `Power` isn't negative, it puts the building's
  owner out of power for as long as it keeps at it, as a spy in a power plant does.
  Against any other drainable building, it puts the building itself into low power.
- A building that needs power doesn't fire its weapons while its power is low, unless two
  units with an `ElectricAssault` warhead, such as Tesla troopers at a coil, charge it.
- While it drains, the firer shows `[CombatDamage] DrainAnimationType`.

## What upstream does

- **Hovering.** Upstream's Kirov is an `^Aircraft` with `CanHover`, `VTOL` and `CanSlide`,
  attacks with `AttackFrontal` and bobs with `Hovers`. An attack moves it until its
  armament's range reaches the target, measured on the ground plane: height doesn't count
  (`Target.IsInRange`). A building's targetable positions are its footprint's cells
  (`HitShape.UseTargetableCellsOffsets`).
- **Choosing a weapon.** An armament takes a target its weapon's `ValidTargets` meet and
  its `InvalidTargets` don't; a target type of a `Targetable` that only one weapon takes
  makes that weapon the only one used against it.
- **Power.** `PowerManager.TriggerPowerOutage(ticks)` sets the outage's time left to
  `ticks`, longer or shorter than what was left, and the outage turns off the owner's
  traits that `AffectedByPowerOutage` names, its power plants' power among them
  (`PowerManager.cs:190`). Nothing else can end it early, and the time left can be read
  (`PowerOutageRemainingTicks`). Upstream's spy calls it for its `Duration`
  (`InfiltrateForPowerOutage`).
- **Low power.** Each building that needs power has the condition `lowpower` while its
  owner's power is low (`GrantConditionOnPowerState`), and what stops then, such as a
  defence's attack, pauses on it. Upstream's Tesla coil doesn't take the condition while a
  trooper's charge holds it (`charged`); ours counts its troopers, as the original does (D-154).
- **Money.** A player's cash and stored ore together pay; `InfiltrateForCash` takes a share
  of both from the victim (`TakeCash`) and gives it to the spy's owner (`GiveCash`).
- **Held targets.** M3c's temporal beam holds its target for twice its reload from each
  hit and lets go at once when its firer dies, leaves the world or changes hands
  (`TemporalWarhead`, `ErasureProgress`); the drain holds the same way, through the same
  two pieces: `BeamHold`, which says what a hit holds and for how long, and `TimedHolds`,
  the list of the holds on one target.
- **Attack conditions.** `GrantConditionOnAttack` grants a condition when the armaments it
  names fire, whatever the shot does, and revokes it when they have not fired for its
  `RevokeDelay`, a number of its own. `ExternalCondition` grants one for as long as each
  caller asks.

## Behaviour

- `disk` is a hovering `^Aircraft` built by the Yuri war factory, like the Kirov
  (D-127): its laser (`Armament@primary`, with an elite one) attacks ground units and
  aircraft and never a building that can be drained (`InvalidTargets: Drainable`); its
  drain (`Armament@drain`) attacks only those (`ValidTargets: Drainable`), so an attack on
  one drains it.
- The drain's reach is less than half a cell, so the attack moves the disc over a cell of
  the footprint before it fires, as the original's hovering does (D-124). Each shot's
  `DrainWarhead` drains the building it was aimed at for twice the drain's reload, with
  the disc's reload modifiers, and only while the disc is over one of the building's
  cells, those that units drive over among them, so a disc that keeps attacking drains
  without a break.
- A drainable building (`Drainable`) keeps the discs that drain it, each until its window
  ends; a disc that dies, leaves the world or changes hands lets go at once, and a
  building that changes hands or is disabled lets every disc go.
  - **Money:** every `CashInterval` ticks of each disc's hold, the building's owner pays
    the disc's owner `CashAmount`, or what it has if less, from its cash and stored ore.
  - **Power:** each drain shot puts the building's owner out of power for the hold's
    window, unless an outage with longer left is running (D-125), so a spy's outage is
    never cut short. The outage ends a window after the last shot.
  - **The building's own power:** for as long as any disc holds it, the building has the
    condition `lowpower`, as if its base were low on power, and so stops what its rules stop
    then; its owner's other buildings keep their power. A Tesla coil that two troopers charge
    goes on working, as it does in a base that is low on power (D-154).
- While it drains, the disc shows the drain animation: each drain that takes grants the
  disc its `ExternalCondition@draining` for the hold's window, and `WithIdleOverlay@drain`
  needs it. So it shows only once a building is drained, and goes on until the window of the
  last drain ends, also where the disc has flown off in the meantime.
- The import marks the buildings the game's files call drainable, and gives each the modes
  its files give it: money for a refinery, its owner's power for one whose power isn't
  negative, and the building's own power for one that is neither.

## How it looks

- The dome is the disc's turret. `WithSpinningVoxel` draws it and turns it all the time, as the
  original turns the turret of a type with `TurretSpins`. It is drawing only: ours fires its
  laser in any direction (`FacingTolerance`), so no shot waits for the dome.
- It flies as high as upstream's Kirov. The engine hides what is behind a building, however
  high it flies, and a disc over a building's middle is behind its front walls. From higher up
  it is drawn clear above most buildings; one that rises higher still hides a part of it. M5c
  takes its height, as every jumpjet's, from the game's files (D-134).
- How fast the original turns it isn't documented. Ours takes the speed at which EA's first
  Red Alert turns a radar dish, 8 of its 256 facings a frame, which is 32 of OpenRA's 1,024.
- The original's laser draws a ring of light around the disc while it charges, and its beam
  leaves from that ring (`DiskLaser`). Ours draws the beam alone, from the disc's middle;
  M5 draws the ring, with the other beams' looks.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| A disc attacks an enemy power plant | The enemy's base goes out of power | `TriggerPowerOutage` | `drains-power` |
| A disc attacks an enemy refinery | Money moves from its owner to the disc's | The money mode | `drains-money` |
| A disc attacks a drainable building | The building takes no damage | The laser's `InvalidTargets` | `laser-spares-drainable` |
| A disc attacks a building that isn't drainable, or a unit | The laser damages it | Its `ValidTargets` | `laser-hits-others` |
| The disc's drain reaches from beside the building | Nothing is drained | `DrainWarhead` needs the disc over a cell | `beside-drains-nothing` |
| The disc comes to rest over the part of the building that units drive over | It drains all the same | `DrainWarhead` asks for a cell of the footprint, passable or not (`BuildingInfo.Tiles`) | `yard-drains` |
| Two discs drain one refinery | Each moves its own money | One hold each | `two-discs-two-drains` |
| The refinery's owner has less than the amount | It pays what it has | `TakeCash` of what is left | `poor-owner-pays-what-it-has` |
| The disc dies while draining | The money stops at once; the outage runs out within a window | The hold lets go | `disc-death-stops-drain` |
| The disc is taken by mind control | Its hold lets go | It changed hands | `controlled-disc-lets-go` |
| An engineer captures the refinery | Every hold lets go, and its next drain is its new owner's to pay | The building changed hands, and the trait reads its owner anew | `captured-building-lets-go` |
| A spy's longer outage is running | It runs its course | The drain never shortens one | `spy-outage-kept` |
| The drain stops | The outage ends within a window | Each shot holds for one window | `outage-ends-after-drain` |
| A temporal beam holds the plant | It can't be drained | Its `Targetable@drainable` drops while frozen (D-052) | `frozen-plant-not-drained` |
| A temporal beam takes hold of a refinery mid-drain | It pays nothing more | `Drainable` is disabled while frozen, which lets every hold go; the freeze lint asks it of every drainable building | `frozen-mid-drain-lets-go` |
| An ally's power plant is in reach | Not drained unless forced | The drain's `TargetRelationships` | `ally-plant-left-alone` |
| The building is sold or destroyed while drained | The drain ends with it | The trait goes with the actor | none |
| An iron curtain covers the drained building | The drain goes on | The curtain stops damage, and the drain does none; whether the original's stops its drain isn't known | none |
| A building drainable for money and power | Both | Each mode on its own | `money-and-power` |
| A disc told to move and attack meets a drainable building | It drains it, and goes no farther by itself | Such an order attacks what it meets until that is gone, and a drain never destroys a building. It is meant: the disc does what it was told, and the player sends it on | none |
| A disc attacks a defence that gives neither | It stops firing, and fires again once the disc lets go | It has `lowpower` while a disc holds it | `defence-goes-dark` |
| Tesla troopers charge the coil a disc drains | It fires on | Its attack pauses on `lowpower` only while it isn't `charged` | `charged-coil-strikes-on` |

## Alternatives

- **The original's range with hovering logic of our own** that moves the disc over the
  footprint before firing: a new attack activity, where a short reach makes the engine's
  attack do it (D-124).
- **Damage-style warheads**, money taken per shot: the money's rate would be the drain's
  reload, where the original's is its own frame delay.
- **`TriggerPowerOutage` every shot, unconditionally**: it would cut a spy's longer
  outage short (D-125).
- **An outage of the building's own for the third mode**, a low-power state kept by a trait
  of ours: the rules already say what each building stops when its power is low, by one
  condition, so the drain only has to give it.
- **`GrantConditionOnAttack`** for the drain animation: it shows the animation whenever the
  drain fires, also beside a building, and its delay would be a number of ours to keep
  longer than the import's reload.
- **A `Turreted` disc with `WithVoxelTurret`** for the dome: the engine's turret turns to a
  target or back to the front, and has no way to keep turning; it would also be state of the
  simulation, which nothing but the drawing reads.
- **A vehicle with a hover locomotor:** OpenRA's ground locomotors can't hover over a
  building; upstream's Kirov already shows how a hovering craft attacks (D-127).

## Interfaces

- **`WithSpinningVoxel`** (`OpenRA.Mods.YR/Traits/Render/WithSpinningVoxel.cs`):
  `ConditionalTrait`; draws the voxel sequence `Sequence` of the actor's `RenderVoxels`, turned
  by `TurnSpeed` for every tick of the world, so every disc's dome turns in step and a paused
  game stops them. In a preview it stands still.
- **`DrainWarhead`** (`OpenRA.Mods.YR/Warheads/DrainWarhead.cs`): `Warhead`; like
  `TemporalWarhead`, acts on the actor the weapon was aimed at, needs a firer, and needs
  the weapon's `ReloadDelay` to be at least one. Calls `Drainable.Drain(self, firer,
  window)` when the firer is over a cell of the building's footprint, passable or not, and
  then grants the firer its `FirerCondition`, if the warhead names one, for the window.
- **`Drainable`** (`OpenRA.Mods.YR/Traits/Drainable.cs`): `ConditionalTrait`, `ITick`,
  `ISync` (how many drains hold it), `INotifyOwnerChanged`; fields `CashAmount`,
  `CashInterval`, `PowerOutage`, `Condition` (granted to the building while any drain holds
  it). Its holds are the pure `DrainHolds<TFirer>` (`OpenRA.Mods.YR/DrainHolds.cs`: each
  firer's window end and ticks to its next payment), with NUnit tests.
- **Rules:** `^Drainable` (`rules/defaults.yaml`): `Drainable` and `Targetable@drainable`
  (`TargetTypes: Drainable`), both of which a frozen building drops (`rules/frozen.yaml`,
  where `CheckFrozenActors` asks for them); `disk`
  (`rules/yuri-vehicles.yaml`), its weapons `DiskLaser`, `DiskLaserE`, `DiskDrain` and
  `DiskDrainAbove` (`weapons/zaps.yaml`), its `ExternalCondition@draining` and the drain
  animation's overlay; the Tesla coil's attack (`rules/frozen.yaml`) and powered overlay
  (`rules/soviet-structures.yaml`), which go on at `lowpower` while it is `charged`; the bot's
  Yuri vehicles.
- **Importer** (`tools/import/ini_mapping.toml`, a block of M4g's): a `[[flag_inherit]]`
  row gives a building marked `Drainable` `^Drainable`, and a `[[drain]]` row after it
  writes its `CashAmount` and `CashInterval` from `[CombatDamage]` when it is a refinery,
  `PowerOutage` when its power isn't negative, and the row's `Condition` when it is neither
  (`_import_drains`). The disc's weapons
  come through the usual weapon rows; the disc fires `DiskDrainAbove`, which inherits
  `DiskDrain`'s imported reload and keeps a reach of ours (D-124). The drain animation's
  image comes through an effect row that follows `[CombatDamage] DrainAnimationType`
  (D-126). Tests in `tests/tools/`.

## Test maps

`disc-drain`, with the cases above. The map's buildings, discs and weapons have their own
numbers — the amounts, intervals, reloads, the spy's outage — so no case depends on the
import, and it reads money from the players' cash and power from their power state. Each
case is shown to fail under a break of the rules, but for those that only the game's code
decides, which M4g's report names.

## Open questions

1. Does the original's outage end the moment the disc stops? Ours runs out within a
   window, two of the drain's reloads.
2. How many Tesla troopers keep a coil working without power? ModEnc says two, and a third
   for the stronger bolt; upstream's coil does both for one. This is the coil's matter, not
   the drain's.
3. Does the original let a disc drain an ally's building when forced? Ours does, as any
   forced attack does.
