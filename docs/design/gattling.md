# M4f — gattling spin-up: the gattling tank and the gattling cannon

M4f's first mechanic: the Yuri side's gattling tank (`ytnk`) and gattling cannon (`yaggun`), whose
weapons fire faster the longer they fire. This note fixes the approach, the interfaces and the tests
before any of it is built.

Sources: the engine's traits, read in its source; the original's gattling system as the modding
wiki ModEnc documents it (its pages on `IsGattling`, `RateUp`, `RateDown`, `WeaponStages`,
`StageX`, `EliteStageX` and `WeaponCount`); Wenbo's files, through the importer, for every number
and name. What his rules give each of the two types is checked privately before commit (D-080),
and no number, count or name from them is typed here.

## What the original does

ModEnc documents the system the original's executable runs for a type with `IsGattling=yes`:

- **A rate.** Each unit keeps a number that rises by its type's `RateUp` in every frame in which it
  fires and falls by `RateDown` in every frame in which it doesn't, never below zero.
- **Stages.** `WeaponStages` gives how many stages the type has, and `Stage1`, `Stage2` and so on
  the rate at which each stage ends: once the rate reaches `StageN`, the unit is in stage N + 1.
  The last stage's value is the most the rate reaches. An elite unit takes `EliteStageN` instead.
- **Weapons.** Stage N fires `Weapon(2N - 1)` at targets on the ground and `Weapon(2N)` at
  aircraft, an elite unit `EliteWeapon(2N - 1)` and `EliteWeapon(2N)`; `WeaponCount` counts them.
  Each stage's weapon has its own rate of fire, damage and range, so the stages, not a modifier,
  make the unit fire faster.
- The system applies to buildings as well as vehicles.
- **Quirks** that ModEnc lists and this note leaves out: a stage whose weapon can't hit the target
  falls back to the stage before it; thresholds that don't rise can skip stages; negative rates;
  sounds that follow the stage while the weapon can't fire.

ModEnc doesn't say what counts as firing: aiming at a target, or a shot. It does say that a unit
whose target dies doesn't always slow down, since it may take a new target at once, which fits a
rate that rises while the unit holds a target in its sights. "Firing" here is that: aiming at a
target in range (D-100).

## What upstream does

- **Upstream has no gattling.** Its nearest trait, the engine's `GrantConditionOnAttack`, grants a
  condition after a number of shots and takes one back after a number of ticks without one. It
  counts shots rather than ticks, so the time to spin up would follow the weapon's rate of fire,
  and it falls one level at a time on a fixed delay, while the original's rate falls by a steady
  amount, so the time to slow down depends on how high it rose.
- **Aiming.** Each attack trait keeps `IsAiming`: a following attack (`AttackFollow`, which
  `AttackTurreted` and `AttackGarrisoned` extend) sets it in every tick in which it has a target
  that is in range of one of its armaments and in its firing arc
  (`AttackFollow.cs`, `CanAimAtTarget`).
- **Veterancy** grants `rank-elite` to an elite unit (`^GainsExperience`), and every elite weapon of
  upstream's is an armament of its own that requires it.

## Behaviour

`Gattling` (`OpenRA.Mods.YR/Traits/Gattling.cs`) keeps the rate in whole numbers, as the original
does, and runs the original's rules in every tick:

- **Rising and falling.** In a tick in which any attack of the actor aims at a target, the rate
  rises by `RateUp`, to at most the last stage's end; in any other tick it falls by `RateDown`, to
  at least zero. An attack that is paused or disabled doesn't count: the engine's attack can aim
  while paused, but it doesn't fire. One frame of the original is one tick, as in every other
  time the importer converts.
- **The stage** is the number of stage ends the rate has reached, not counting the last, which is
  only the most it reaches: zero for the first stage. The trait grants its `Condition` once for each
  stage past the first, so the armaments of stage N require `<condition> == N - 1`.
- **The reload.** Each armament keeps its own delay until its next shot (`FireDelay`), and
  `Armament.Tick` returns before it counts that delay down while the armament is disabled. So a
  stage's armament that has not fired yet fires as soon as its stage begins, however short a time
  ago the last stage's weapon fired, and one that comes back goes on with the delay it had left
  when it was switched off.
- **Elite.** While `EliteCondition` holds, the elite stage ends apply. The rate stays what it was
  when the unit is promoted; it is cut to the new last stage's end if that is lower, and the stage
  is worked out again.
- **Paused** (`PauseOnCondition`), the rate and the stage stay as they are; a temporal beam's hold
  pauses it, so a held gattling neither spins up nor slows down (D-052).
- **Disabled** (`RequiresCondition`), the rate drops to zero and the stage to the first.

The two types:

- **`ytnk`**, the gattling tank, inherits the Rhino tank (D-083), as the light tank does, and fires
  at ground and air from its turret: `AttackTurreted`, the stage armaments, and `^AutoTargetAll`'s
  targeting.
- **`yaggun`**, the gattling cannon, inherits the Soviet flak cannon, a turreted defence whose
  attack pauses while its owner's power is low, and fires at ground and air as the tank does.

`ytnk` has four stand-in armaments, ground and air, rookie and elite, that fire two stand-in weapons
of ours, `GattlingGun` and `GattlingGunAA`. They carry what the stage armaments share: the turret,
the muzzle's place and its flash. The rules import replaces them with the stage armaments (below),
so that a checkout without the import still loads, and the unit fires there. `yaggun` has two,
`Armament@primary` and `Armament@antiair`, and no elite condition on its `Gattling`.

**The import** (D-101). The number of stages, the stage ends, the rates and the weapons are his, so
a new `[[gattling]]` row of `ini_mapping.toml` writes them into the imported rules only. For each
section with `IsGattling=yes` whose actor has a `Gattling` trait, it sets the trait's `RateUp`,
`RateDown`, `Stages` and `EliteStages`, and, for each stage, a copy of each of the type's stand-ins,
each with its stage's weapon and the stand-in's condition joined with the stage's. It removes the
stand-ins. A stage weapon that our rules don't define is written into the imported weapons as a
weapon that inherits the stand-in it replaces, so that it has its projectile and warheads, and the
weapon rows then give it the original's numbers, as they give every weapon.

## Its look

The cannon's pedestal is a sprite and its turret a voxel model, as the flak cannon's, the sentry gun's,
the patriot launcher's and the grand cannon's are. The engine gives a building's whole sprite the
depth of its front walls, which suits a house but not a pedestal: the top of each of these pedestals
was drawn over the turret that stands on it. `BringsVoxelsForward` draws a building's voxels at least
as near to the viewer as a point in front of its middle: its pedestal's front corner. It adds an
empty model as far behind the building's middle, since the engine brings an actor's voxels forward by
as much as the furthest of them reaches back. The turret keeps its place, its shadow and its muzzle.

Rejected: a turret further south or higher up, which moves its muzzle and its shadow too; a pedestal
with less depth, whose feet the ground then covers; a patch of the engine, where the mod can do
without one.

A voxel is drawn as large as its bounds say, as in the original, whatever scale its sections name
(D-138). So the gun has the size that it has in the last picture of its build-up, which shows where it
stands on its pedestal, too.

The two gattlings' muzzles are set by eye, each gun's at the end of its own barrels, which fire in
turn. They stand in the stand-ins' `LocalOffset`, so a change shows only after the next import.

A muzzle flash has the depth of its muzzle. So a gun that fired away from the viewer hid half of its
flash behind the barrel, and one that fired towards the viewer all of it, upstream's tanks included.
The templates that give a type its flash now draw it nearer the viewer by more than any barrel reaches
(`sequences/defaults.yaml`).

No map's case can see any of this. The five buildings, both gattlings and the tanks' flashes were looked
at in frames, in eight facings each, and the buildings as they are built, damaged and sold. That showed the
grand cannon's pedestal gone once it was badly damaged: upstream's offset of that picture lacks its depth,
so the ground covered it. Whatever comes later with a voxel turret or a flash has to be looked at so.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| The Yuri side builds a gattling tank | It comes out of the side's war factory | Its prerequisite | `tank-trained` |
| The tank fires at a vehicle, then at an aircraft | It spins up, and fires at both | Its stages and stand-ins | `tank-spins-up`, `tank-fires-at-aircraft` |
| The cannon fires at a vehicle, then at an aircraft | It fires at both | Its stages and stand-ins | `cannon-fires-at-both` |
| A gattling fires at a target in range | Its rate rises each tick; its stage advances as the rate reaches each stage's end | The original's rules | `spins-up` |
| It reaches a later stage | It fires that stage's weapon, at that weapon's rate | The stage armaments | `fires-faster` |
| Its target dies and nothing else is in range | The rate falls each tick; the stage falls as the rate drops below each end | The original's rules | `spins-down` |
| It switches to a new target in range | The rate keeps rising | It aims in every tick | `switches-targets` |
| Its target is out of range | The rate falls while it closes in | It doesn't aim | `out-of-range` |
| An aircraft comes into range | It fires the stage's weapon against aircraft | The stage armaments | `fires-at-aircraft` |
| It is promoted to elite while firing | The rate stays; the elite ends and weapons apply | One rate, two sets of ends | `promoted-mid-fire` |
| It changes hands while firing, taken by mind control | The rate stays and falls once it stops firing | The trait ignores owners | `controlled-mid-fire` |
| A temporal beam holds it while it fires | The rate and stage stay until the hold ends | Paused on the frozen condition | `held-keeps-rate` |
| The cannon's power falls low | It stops firing, and its rate falls | Its attack pauses on low power | `cannon-low-power` |
| It fires from a tank bunker | It spins up as in the open | The bunker leaves it in the world to fire with its own attack (D-104) | `gattling-inside`, on the bunker's map |
| A transport takes it aboard while it fires | Its rate falls, though its attack goes on aiming at a target in range | Out of the world nothing fires, so it doesn't count as aiming | `spins-down-aboard` |
| It dies, or is sold | Nothing of the rate outlives it | The trait goes with the actor | none |
| Its rules give stage ends that don't rise, or no stages | The rules don't load | `Gattling` checks them | unit tests |

## Alternatives

- **The engine's `GrantConditionOnAttack`**: counts shots and falls a level at a time, as "What
  upstream does" says, so its times would differ from the original's wherever the weapons' rates of
  fire differ from the frames the original counts.
- **One armament and a `ReloadDelayMultiplier` per stage**: the original's stages change the whole
  weapon, its damage and range with its rate of fire, and the multipliers would be a share worked
  out from two of his numbers.
- **Stage armaments and weapons written by hand**: their number would state how many stages his
  types have (as D-084 says of the bio reactor's power traits), and their names his weapons'.
- **Two `Gattling` traits, one for each rank**: a unit promoted while firing would start its rate
  again from zero.
- **Counting shots as firing**: ModEnc speaks of frames, and the rate's falling, which counts
  frames, would then run between shots.

## Interfaces

- **`GattlingRate`** (`OpenRA.Mods.YR/GattlingRate.cs`), the pure rule: the rate, the stage ends in
  use, `Tick(bool aiming)`, `UseStageEnds(int[] ends)`, `Reset()` and `Stage`. NUnit tests in
  `OpenRA.Mods.YR.Tests/GattlingRateTests.cs`.
- **`Gattling`** (`OpenRA.Mods.YR/Traits/Gattling.cs`): `PausableConditionalTrait`, with
  `Condition`, `RateUp`, `RateDown`, `Stages`, `EliteStages` and `EliteCondition`. It reads its own
  attacks' `IsAiming`, cached when it is created. Stage ends that don't rise, or none, fail the
  rules' loading. In the freeze lint's list, paused by the frozen condition (D-052).
- **`GattlingProperties`** (`OpenRA.Mods.YR/Scripting/GattlingProperties.cs`): `GattlingStage`, the
  stage counted from one, for test maps and missions.
- **`BringsVoxelsForward`** (`OpenRA.Mods.YR/Traits/Render/BringsVoxelsForward.cs`): `Distance`, how
  far in front of the building's middle its voxels are drawn at least. Drawing only.
- **`[[gattling]]`** (`tools/import/ini_mapping.toml`, `tools/import/rules_from_ini.py`): the row's
  trait, its lists, and the stand-in armaments it copies; tests in
  `tests/tools/test_gattling_import.py`.
- **Rules:** `ytnk` (`rules/yuri-vehicles.yaml`), `yaggun` (`rules/yuri-structures.yaml`), the
  stand-in weapons (`weapons/mgs.yaml`), the freeze lint's lines (`rules/frozen.yaml`), and the AI's
  lists (`rules/ai.yaml`).
- **Test map** `gattling`, with the cases above. It pins what its cases count on: its own gattling
  vehicle, built in the map's rules on the Rhino tank, with four stages, rates, elite stage ends and
  a ground and an air weapon for each stage of its own, each stage's dealing its own damage; the
  stage ends and rates of `ytnk` and `yaggun`, whose cases check only stages and hits; and the
  power that the cannon's case counts on, so that no case depends on the import.

## Open questions

1. Does the original's rate rise while the unit has a target out of range? Ours rises only while
   it aims at one in range.
2. Does a stage whose weapon can't hit the target fall back to the stage before, as ModEnc says?
   Ours has no fallback: that stage's armament can't fire, and the stage's other one may.
3. Does the original's rate fall while the unit is frozen by a temporal beam? Ours holds still.
4. Does the original carry the reload over when the stage changes, so that its first shot waits?
   Ours doesn't.
