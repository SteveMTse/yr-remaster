# M3b — spawned actors: missiles and air strikes

M3b covers items 10 and 11 of `docs/design/m3-yr-allied-soviet.md`: the V3 launcher and
the dreadnought, whose missiles are actors of their own, and Boris, whose designator calls
in strike planes. Both need C# in `OpenRA.Mods.YR`. This note fixes the approach, the
interfaces and the tests before any of it is written.

Facts about the engine below were each checked in its code; facts about the original come
from Wenbo's rules, read locally. The rules' numbers reach the mod only through the
importer.

## What the original does

- **The V3 launcher**, ordered to attack, stops, turns to face its target and launches its
  rocket. The rocket rests on the rail, tilts up, then flies a high arc to the target's
  position at launch and explodes there. Anti-air weapons can shoot it down on the way,
  and then it bursts in the air. The launcher rebuilds a rocket after a while and launches
  again while its attack order lasts.
- **The dreadnought** is the same, its missiles launched from its deck whatever way it
  faces.
- **Boris** fires a rifle at units. At a building, he instead points a beam at it, and a
  team of planes arrives from the map's edge, fires its missiles at the building until
  they run out, and leaves. A new team can be called only after a recharge.

## Missiles

### The missile is an actor with its own small positioning trait

`BallisticMissile` gives a missile actor its place in the world: `IPositionable` (with
`IOccupySpace`), `IFacing` and `ISync`. It occupies no cells, enters the world's maps when
added and leaves them when removed, and updates them on every move, as `Aircraft` does
(`AddToMaps`, `UpdateMaps`, `RemoveFromMaps`). Being in the actor map is what lets
warheads and anti-air units' scans find it. The radar shows it, as the original shows its
missiles, through `AppearsOnRadar` at its position, since it occupies no cell. Its
`Orientation` carries the pitch, so `WithVoxelBody` draws it tilted (its body is not
quantized).

Rejected:

- **The engine's `Aircraft`.** It brings landing, idling, repulsion, reservations and
  orders, about 1,400 lines of behaviour a missile must not have, and its `Tick` would
  act on a missile that never lands.
- **The engine's `Missile` projectile.** A projectile is not an actor: it can't have
  health, be targeted or be shot down.
- **The GPL reference mod's ballistic missile** (cookgreen's Yuri's Revenge mod). Its
  flight uses floating point for the facing, which breaks the lockstep simulation, and
  it is written for a 2020 engine. Its approach, an actor flying `WPos.LerpQuadratic`,
  is the one this note keeps.

### Its flight follows the engine's integer arc

`BallisticArc` (pure, static) gives the position at step `t` of `n` on the engine's
quadratic arc, `WPos.LerpQuadratic`, and the pitch there, the arc's slope through
`WAngle.ArcTan`. It can't call `LerpQuadratic` itself: that divides by `1024 * n * n` in
32 bits, which overflows for `n` above about 1,400, and the missile's steps are world
units. So it computes the same arc in 64-bit integers, with the curve's offset in
`decimal` as the engine does, and a test holds it equal to `LerpQuadratic` wherever that
doesn't overflow. `ArcTan` multiplies its argument by 1024 in 32 bits, so the slope's two
parts are scaled down together below 2^21 first. No floating point, so the flight is
deterministic.

`BallisticFlight`, the missile's only activity, runs three stages:

1. **Rest** on the launcher for the rocket's pause time.
2. **Tilt** from its initial to its launch pitch over its tilt time, turning at the same
   time from its launcher's facing to the target's.
3. **Fly** the arc to the target position fixed at launch, its speed growing by its
   acceleration up to its top speed. The arc's step is the horizontal distance flown so
   far, out of the whole horizontal distance, so the speed sets only how fast the missile
   moves along the same arc. The last step lands exactly on the target position. A
   target straight above or below the launcher counts as one world unit away, so the arc
   always has a length.

On arrival it leaves the world, fires its warheads at the target position and is
disposed, which fires no death weapon. It leaves first so its own warheads can't hit it
and anti-air can't shoot down a missile that has already hit. The warheads are those of
the weapon its launcher shot, with the launcher's firepower at the launch (below). It
builds the warheads' arguments in full, as the engine's bombs do: `WeaponInfo.Impact`'s
short form leaves the impact position at the map's origin, and spread damage works out
its angles from it. It fires them as its launcher while the launcher stands under the
same owner, so the launcher earns the experience for its kills and is the one its
victims' owners strike back at; otherwise as itself. Shot down, it is killed, and its
`FireWarheadsOnDeath` air burst goes off where it is: an explosion's look and sound that
harms nothing, since the original's rockets harm nothing when shot down. Rejected:
steering the original's way, climbing to a cruise height and turning down at the target.
Its algorithm isn't documented, and an arc through the same pitches is close enough until
M5 compares flights side by side.

### Launchers build on upstream ra2's spawner

`MissileSpawnerParent` extends upstream ra2's `BaseSpawnerParent` (GPL-3.0, in this
repository), which already creates the children, replaces lost ones on a timer, and gives
the children to whoever captures or kills the launcher. It adds:

- **launching on the armament's attack** (`INotifyAttack.Attacking` of its spawner
  armament): it takes the first loaded missile, puts it in the world at that missile's
  launch offset on the launcher's body and queues its flight to the target's position at
  that moment. Upstream's `SpawnIntoWorld` can't do it: it orders the child to move, which
  a missile can't, and it drops a child whose parent died before the end of the tick
  without disposing of it. Launch offsets per missile replace upstream's random exits,
  which would draw on the shared random numbers for nothing;
- **rebuilding each place aboard on its own timer**, started when the place empties, by
  a launch or otherwise (an owner change can kill the children). Upstream's carrier
  rebuilds one child at a time on one timer, which would rebuild a second missile only
  after the first; here the rebuild time is the time to replace any one missile;
- **a loaded condition** while at least one missile is aboard. The spawner armament has
  `PauseOnCondition: !loaded`: a paused armament keeps a player's attack order going until
  the next missile is ready, while a disabled one would end it (`Attack` drops a target
  that no enabled armament can fire at). The engine's `AttackOmni` would end it too: it
  drops its target once every armament is paused. Both launchers attack with
  `AttackFrontal` instead, the dreadnought with a firing arc of the whole circle, since it
  launches whatever way it faces, and the V3 with none, since it turns to face its target
  first. The condition stays while the trait is disabled, which leaves the missiles
  aboard: the launchers' rules draw a missile on the body under it. So rules that disable
  the trait also pause the armament on whatever disables it, or the armament fires shots
  that launch nothing;
- **a launching condition** from each launch until that missile leaves the rail, once it
  has rested and tilted, which stops the V3 from moving while a rocket stands on it, as the
  original's does, and the dreadnought while its missiles rest and tilt on its deck: a
  missile stays where it was launched, so a ship that moved on would leave it hanging over
  the water. Rejected: the engine's `GrantConditionOnAttack`, whose fixed time would be a
  second figure for the rest and tilt times the missile already has.

The spawner armament's weapon carries the missile's warheads and has no projectile, so the
armament fires nothing itself: the engine's `Armament` skips a weapon without one, its
report included, but still notifies `Attacking`, so the spawner sounds the report at each
launch, before the missile rests and tilts. Its range and reload time are the launch
cycle's. The original gives the rockets their own elite damage and warhead, so a launcher
switches to an elite armament on its rank, as other units do, and each missile fires the
weapon that launched it, with the launcher's firepower modifiers at that moment.
`Attacking` runs once per shot, after the armament's fire delay, so a burst launches one
missile per shot. Rejected: upstream's carrier's zero-damage `InstantHit` with the
warheads on the missile, which would leave the missile to find out its launcher's rank.

The missile takes upstream's `BaseSpawnerChild` as it is. A missile aboard is removed with
its launcher: the launcher's `ChildDisposalOnKill` is `DoNothing`, and upstream's parent
disposes its children when it is itself disposed, which a killed actor is. A missile
aboard is out of the world, and `FireWarheadsOnDeath` fires only for an actor in it, so
the air burst, which belongs to a missile shot down in flight, can't go off where its
launcher died, however the missile is removed. At launch a missile leaves its place among
the launcher's children, and its own link to the launcher is cleared, so the launcher's
death, capture or disposal no longer reaches it: in flight it keeps flying and keeps its
owner. Its flight keeps the launcher, only to fire its warheads as it.

## Boris's air strike

### The designator calls the team

Boris gets five armaments: his rifle, its elite form for his top rank, the same two again
for firing out of an open-topped transport, and a designator whose weapon is a `LaserZap`
in his player's colour that does no damage and may target only buildings.
`AirstrikeOnAttack`, a trait of ours, listens to the designator's `Attacking`: when its
recharge is over, it sends the team and starts the recharge again, that of every one of the
unit's air strikes. A unit has one per rank, and a promotion during the recharge must not
bring a team early. Team size, plane type and recharge come from the original's rules
through the importer, with elite values where the original has them.

The team enters at the map's edge and flies at the target, as the engine's
`AirstrikePower.SendAirstrike` does. That method needs a support power's info, so its
placement arithmetic is copied into `StrikeTeam`, a pure helper the trait calls and the
tests check, with credit in `docs/CREDITS.md`. The engine's per-plane target offset isn't:
the planes attack a building, not points beside it. Rejected: giving the player a hidden
`AirstrikePower`, which the support power manager and the sidebar would have to be taught
to hide.

### The planes attack until empty, then leave

Each plane gets `FlyAttack` with the attack-move source, as a forced attack, then
`FlyOffMap` to the point where it entered, which flies it there and on past the map's
edge, then `RemoveSelf`. Without that target, `FlyOffMap` flies the plane straight on from
wherever its attack left it facing, which could take it across the whole map. The engine
ends a `FlyAttack` on empty ammunition only for an aircraft that can rearm, so the plane
has an `AmmoPool` and a `Rearmable` that names no building. With the attack-move source,
its empty `FlyAttack` ends instead of looking for a base. Without the `Rearmable`, a
strafing plane would circle its target forever. The attack is forced because the
designator fired only at what its owner may attack, a forced shot included: a plane held
to its own rules could never fire at a building that isn't an enemy's, and would circle
that forever too. A forced attack goes on whoever the target comes to belong to, though,
so `AirstrikeAttack`, an activity of ours, runs the `FlyAttack` and ends it once the
target leaves the relationships the mark was made under: those the designator attacks
without force, when the mark was one of them, or else those a forced attack may hit. An
enemy's building that the caller's side captures before the team arrives is spared, and
the planes fly off with their missiles. The planes refuse orders and can't be selected.

In the open the engine already spares such a building, which is why `boris-fog` plays
this case under fog. A plane's `FlyAttack` works its target out again every tick from the
one the designator fired at. A building marked in view is a target of that building as it
stood; a capture gives the building a new generation, which voids such a target, so the
attack ends whatever our rule says. A building marked under fog is a target of the
caller's last sight of it, which a capture leaves standing. Once the building is the
caller's own he sees it, the target becomes the building itself, and only our rule spares
it. That holds only while nothing of the caller's sees the building before it changes
hands: seen first, it would be the target as itself before the capture, which voids it as
in the open. Marking under fog needs a forced attack, since the designator otherwise walks
up until it sees the building.

## Edge cases

| Case | Behaviour | Checked by |
|------|-----------|------------|
| Launcher killed with a missile aboard | the missile is disposed with it and never enters the world, so no air burst can go off | test map: no missile appears |
| Launcher killed after launching | the missile flies on and hits | test map |
| Launcher captured or mind-controlled | its missiles aboard change owner with it; one in flight keeps its owner | test map |
| Target dies or moves before arrival | the missile still lands where the target was at launch | test map |
| Missile shot down | it bursts in the air, harming nothing, and the target is unharmed | test map |
| Attack order held while reloading | the launcher waits, then launches again | test map |
| Launcher ordered to move while a missile stands on it | it holds still until the tick after the missile has left | test map |
| Target behind the launcher | the V3 turns to face it first; the dreadnought launches without turning | test map |
| Elite launcher | its missiles fire the elite weapon | test map |
| Boris killed, or handed to another player by a script, after calling | the team keeps its owner and finishes | test map |
| A Yuri ordered to take Boris | it can't: like Tanya, Boris has no target type that mind control fires at | test map `boris`, `mind-control-immune` case |
| Boris in a battle fortress or an IFV | he fires his rifle out of the fortress, and arms the IFV with the hero's weapon, as Tanya does | test map `fortress`, `boris-fires-out` case, for the fortress; test map `boris`, `arms-ifv` case, for the IFV |
| A transport carrying Boris mind-controlled | he passes to the controller with it, as every passenger does in the engine, Tanya too; one unloaded while it is controlled stays the controller's when the control ends | no case: the engine's handling of every passenger, which M4 decides for all of them with Yuri's mind control, as PLAN.md's M4 says |
| Boris designating again before the recharge | no second team, even once he is promoted | test map |
| Boris forced to mark a building that isn't an enemy's | the team strikes it and leaves | test map |
| Plane shot down | the rest of the team goes on | test map |
| Target building destroyed before the strike | the planes leave with the missiles they have | test map |
| Target building captured by the caller's side before the strike | the planes spare it and leave with their missiles | test map `boris-fog`, under fog |
| Target near the map's edge on the side the team comes in from | the team flies in over it, strikes it and leaves | test map `boris`, `near-edge` case |

## Importer

New rows read:

- for the rockets: pause and tilt times, initial and launch pitch, acceleration, top
  speed and strength, and the warheads they detonate with. The flight's keys
  aren't in the rocket's own section but in `[General]`, each named with the rocket's
  prefix (`V3RocketPauseFrames`, `DMislPitchFinal`, ...), and `<prefix>Type` names the
  rocket's section; the warheads are in `[CombatDamage]`. That is a new kind of row;
- for the launchers: missile count, rebuild time and the spawner weapon's range and
  reload;
- for Boris: team size, plane type and recharge, with elite values.

The frames convert to ticks with the existing conversions. No number is written by hand.

## Interfaces (compiling stubs first)

- `static class BallisticArc { WPos Position(...); WAngle Pitch(...); }`
- `class BallisticMissileInfo : TraitInfo, IPositionableInfo, IFacingInfo` with the
  flight's fields; `class BallisticMissile : IPositionable, IFacing, ISync,
  INotifyCreated, INotifyAddedToWorld, INotifyRemovedFromWorld`.
- `class BallisticFlight : Activity` (constructor: the missile, the target position, the
  launcher, the weapon and the damage modifiers).
- `class MissileSpawnerParentInfo : BaseSpawnerParentInfo` (launch offsets, loaded
  condition); `class MissileSpawnerParent : BaseSpawnerParent, INotifyAttack, ITick`.
- `static class StrikeTeam { WVec Heading(...); WPos Entry(...); int[] Slots(int);
  WVec EntryOffset(...); }`
- `class AirstrikeOnAttackInfo : ConditionalTraitInfo` (designator armaments, team, plane,
  recharge); `class AirstrikeOnAttack : ConditionalTrait, INotifyAttack, ITick`.
- `class AirstrikeAttack : Activity` (constructor: the target and the relationships that
  hold the strike; `HeldRelationships(...)` works them out from the mark).

## Tests

- **NUnit**: `BallisticArc`, held equal to the engine's arc where that doesn't overflow and
  checked past it, `StrikeTeam`'s placement, and the relationships that hold a strike. The
  flight, the launches and the recharge run in the world, so the test maps check them.
- **Test maps**: `v3`, `dreadnought` and `boris`, one case per row of "Edge cases" that
  applies, each checked against a break of what it tests. The dreadnought's map is
  upstream's blank map with a rectangle of open water that `tools/testmaps/flood_map.py`
  floods into it, so the test needs no map editor. A missile shot down is the dreadnought
  map's case, since both launchers' missiles share their positioning and flight.
- **The 20-minute AI skirmish**, with the new types in the AI's lists.

## Delegation

Pure pieces go to the local models from specs with made-up numbers: the arc and its tests,
the flight's stage arithmetic, the importer rows, YAML and the test maps' Lua. The
positioning trait, the spawner's launch and the airstrike's placement touch the
simulation's determinism and the engine's actor lifecycle, so I write those and the core
tests myself. In the end the positioning trait and the flight were delegated too, from a
spec that fixed their interfaces and arithmetic, and reviewed line by line.

## Risks

- **Performance.** Missiles are few and short-lived, but each updates the actor map every
  tick in flight, as aircraft do. Measure with the perf graph in the skirmish.
- **Shroud.** A unit attacks only what its owner can see, so a missile over the fog is
  safe from anti-air until it is revealed. The original behaves the same; the test map
  places its anti-air where it sees the missile.
