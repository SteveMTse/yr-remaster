# M4g — the floating disc's drain

The Yuri side's floating disc (`disk`) is a hovering craft with a laser for units and
aircraft. Over an enemy's power plant it drains the power, putting the enemy's base out of
power as a spy does; over an enemy's refinery it drains money into its owner's account.
This note fixes the approach, the interfaces and the tests before any of it is built.

Sources: the engine's code, read in its source; ModEnc's public pages on `DrainWeapon`,
`Drainable`, `DrainMoneyAmount`, `DrainMoneyFrameDelay`, `DrainAnimationType`,
`BalloonHover` and `Vertical`; upstream's Kirov; Wenbo's files, through the importer, for
every number and for which buildings can be drained. None of these is typed here.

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
- While it drains, the disc shows the drain animation: each drain that takes grants the
  disc its `ExternalCondition@draining` for the hold's window, and `WithIdleOverlay@drain`
  needs it, so the animation shows only over a building it drains.
- The import marks the buildings the game's files call drainable, and gives each the
  money or the power mode its files give it. A drainable building that is neither isn't
  drained, where the original puts the building itself into low power (open question 2).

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

## Alternatives

- **The original's range with hovering logic of our own** that moves the disc over the
  footprint before firing: a new attack activity, where a short reach makes the engine's
  attack do it (D-124).
- **Damage-style warheads**, money taken per shot: the money's rate would be the drain's
  reload, where the original's is its own frame delay.
- **`TriggerPowerOutage` every shot, unconditionally**: it would cut a spy's longer
  outage short (D-125).
- **Low power for the building itself** (the original's default mode): it waits for a
  building that needs it (open question 2).
- **`GrantConditionOnAttack`** for the drain animation: it shows the animation whenever the
  drain fires, also beside a building, and its delay would be a number of ours to keep
  longer than the import's reload.
- **A vehicle with a hover locomotor:** OpenRA's ground locomotors can't hover over a
  building; upstream's Kirov already shows how a hovering craft attacks (D-127).

## Interfaces

- **`DrainWarhead`** (`OpenRA.Mods.YR/Warheads/DrainWarhead.cs`): `Warhead`; like
  `TemporalWarhead`, acts on the actor the weapon was aimed at, needs a firer, and needs
  the weapon's `ReloadDelay` to be at least one. Calls `Drainable.Drain(self, firer,
  window)` when the firer's cell is one the building occupies, and then grants the firer
  its `FirerCondition`, if the warhead names one, for the window.
- **`Drainable`** (`OpenRA.Mods.YR/Traits/Drainable.cs`): `ConditionalTrait`, `ITick`,
  `INotifyOwnerChanged`; fields `CashAmount`, `CashInterval`, `PowerOutage`. Its holds are
  the pure `DrainHolds<TFirer>` (`OpenRA.Mods.YR/DrainHolds.cs`: each firer's window end
  and ticks to its next payment), with NUnit tests.
- **Rules:** `^Drainable` (`rules/defaults.yaml`): `Drainable` and `Targetable@drainable`
  (`TargetTypes: Drainable`), both of which a frozen building drops (`rules/frozen.yaml`,
  where `CheckFrozenActors` asks for them); `disk`
  (`rules/yuri-vehicles.yaml`), its weapons `DiskLaser`, `DiskLaserE`, `DiskDrain` and
  `DiskDrainAbove` (`weapons/zaps.yaml`), its `ExternalCondition@draining` and the drain
  animation's overlay; the bot's Yuri vehicles.
- **Importer** (`tools/import/ini_mapping.toml`, a block of M4g's): a `[[flag_inherit]]`
  row gives a building marked `Drainable` `^Drainable`, and a `[[drain]]` row after it
  writes its `CashAmount` and `CashInterval` from `[CombatDamage]` when it is a refinery
  and `PowerOutage` when its power isn't negative (`import_drains`). The disc's weapons
  come through the usual weapon rows; the disc fires `DiskDrainAbove`, which inherits
  `DiskDrain`'s imported reload and keeps a reach of ours (D-124). The drain animation's
  image comes through an effect row that follows `[CombatDamage] DrainAnimationType`
  (D-126). Tests in `tests/tools/`.

## Test maps

`disc-drain`, with the cases above. The map's buildings, discs and weapons have their own
numbers — the amounts, intervals, reloads, the spy's outage — each different from the
import, and it reads money from the players' cash and power from their power state. Each
case is shown to fail under a break of the rules.

## Open questions

1. Does the original's outage end the moment the disc stops? Ours runs out within a
   window, two of the drain's reloads.
2. The original puts a drainable building that is neither a refinery nor a power source
   into low power itself; ours doesn't drain it.
3. Does the original let a disc drain an ally's building when forced? Ours does, as any
   forced attack does.
