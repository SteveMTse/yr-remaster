# M3c — units acting on units: the terror drone and the chrono legionnaire

M3c covers items 12 and 13 of `docs/design/m3-yr-allied-soviet.md`: the Soviet terror
drone, which enters an enemy vehicle and damages it from inside, and the Allied chrono
legionnaire, whose beam freezes a target and erases it. Both need C# in `OpenRA.Mods.YR`.
This note fixes the approach, the interfaces and the tests before any of it is written.

Facts about the engine below were each checked in its code. Facts about the original come
from Wenbo's rules, read locally, and from ModEnc's pages on the `Parasite` and `Temporal`
warhead flags, where the rules don't say. The rules' numbers reach the mod only through the
importer.

## What the original does

- **The terror drone** runs at an enemy unit and jumps on it. A soldier dies at once. A
  vehicle takes the drone inside: the drone damages it from there at its weapon's rate.
  Nothing can shoot the drone while it is inside.
  If the drone's damage kills the vehicle, the drone comes out unharmed and goes on; if
  anything else kills the vehicle, the drone dies with it. A service depot that repairs the
  vehicle, or a repair IFV, removes the drone. A drone doesn't attack buildings, nor a unit
  whose rules mark it as one a parasite can't enter.
- **The chrono legionnaire** fires a beam that freezes its target: the target can't move or
  fire, can be hit only by other such beams, and is drawn see-through. Each frame the beam
  holds it adds the weapon's damage to a total, and the target is erased once the total
  reaches a fixed multiple of its maximum strength: the time grows with the target's
  strength, whatever its health. If the beam stops first, the target is released unharmed.
  Aircraft in the air can't be hit, nor a unit whose rules mark it unwarpable.

## The terror drone

### The drone leaps with the engine's leap attack

The drone attacks with the engine's `AttackLeap` (Mods.Cnc): `LeapAttack` brings it within
its armament's range, then `Leap` flies it onto its target, following the target's centre
while the target lives, lands it on the cell the target stood on when the leap began, and
ends in the drone's attack (`DoAttack`). Upstream ra2's dog and drone use it already. A
leap needs `EdibleByLeap` on the target, which keeps its leaper and refuses any other:
upstream gives it to infantry, and our `^Vehicle` adds it. Engine patch 0009 ends that
claim with the leap, so that a drone called away mid-leap leaves its vehicle open to
others (D-050), and `Infest` claims the vehicle again until the drone is inside. Engine
patch 0010 lets a leaper attack a target it stands on, which a drone held as it landed
does once let go (D-051).

The drone has two armaments, which the leap's attack picks between by target:

- **against infantry**, an instant hit whose `HealthPercentageDamage` of 1000, ten times
  the soldier's health, kills him through any armour a rank or a crate gives him, as the
  original's hard-coded rule does;
- **against a vehicle**, the infest weapon. It has no projectile, so the armament fires
  nothing itself, but still notifies `Attacking` (M3b's launchers use the same property,
  D-044). `InfestOnAttack`, a trait of ours on the drone, listens to that armament's
  `Attacking` and puts the drone in the target. The weapon's warheads are the damage the
  drone deals from inside, and its reload delay is the rate.

Rejected: a warhead of ours that puts the firer in its target, which would hide the drone's
own state change in an impact; an `Enter` activity, which drives the drone into the vehicle
instead of jumping, and which the original doesn't do; and porting Romanov's Vengeance's
infection (`InfectRV`, `InfectableRV`, `AttackInfectRV`, GPL-3.0), which we read. It enters
with `Enter`, depends on another mod's shared library and on its own teleport interface,
and neither lets the drone out of a vehicle that changes sides (case 6) nor handles a
vehicle disposed of without dying.

### The host keeps the drone out of the world

`InfestOnAttack` cancels the drone's attack, so that it doesn't leap again, and queues
`Infest`, an activity of ours, after it. The leap can't be cancelled, and it ends in a
short move from where the drone landed to the centre of the cell it aimed at, so `Infest`
runs once that move has finished: the engine keeps the activities of an actor out of the
world and resumes them when it comes back, which would pull the drone to that cell wherever
it came out. `Infest` takes the drone out of the world in a frame-end task, as the engine's
`RideTransport` takes a passenger. The task first checks that the vehicle is still alive,
in the world and free to take a drone: the vehicle may have died, or boarded a transport,
since the attack, and the drone then stays where it landed. An order given to the drone
before then cancels `Infest`, as it would any activity, and the drone obeys it. So does one
given during the leap: it cancels the attack, though not the leap, which attacks as it
lands, so `InfestOnAttack` queues no `Infest` for an attack already cancelled, which would
drop the order. The drone keeps its owner throughout. `Infestable`, a trait of ours on the
vehicle, holds it:

- it grants **an infested condition** while it holds a drone. The condition disables the
  vehicle's `Targetable@infestable`, whose target type is the only one the infest weapon
  may hit, so no second drone picks it;
- it **deals the drone's damage** itself, since the drone, out of the world, runs no
  activity and so attacks nothing: every reload delay of the infest weapon, modified by the
  drone's reload modifiers, it applies the weapon's warheads to itself, with the drone as
  the source and the drone's firepower modifiers, so the drone's veterancy counts and its
  owner is credited with the kill. While the vehicle is out of the world, in a transport,
  the damage waits: the engine still ticks the traits of an actor that is out of the world,
  though not its activities, so `Infestable` checks for itself;
- it **releases or kills the drone** when the vehicle's state calls for it (next section).

Rejected: the engine's `Cargo`, which gives the vehicle unload orders, passenger pips and
weights, makes its passengers change owner with it, and would clash with vehicles that are
transports already.

### When the drone comes out

| Event at the vehicle | What happens to the drone | Why |
|---|---|---|
| Killed by the drone's damage | Released on the next tick, once the vehicle has left the world and its husk, if any, is placed, on the vehicle's cell or, if a husk or another unit holds it, the nearest free cell next to it; killed by the same attacker if there is none | The original lets it out unharmed to go on |
| Killed by anything else | Killed by that attacker; out of the world, it leaves no explosion or wreck | The original kills it with the host; the engine kills carried passengers the same way |
| Healed by another actor: a depot's repair or a repair IFV | Killed by the healer | The depot's repair is damage below zero from the depot (`Resupply`, line 316); a vehicle's own healing, such as veterancy's, comes from itself and keeps the drone |
| It or the drone changes hands, and the two are no longer enemies | Released, once the vehicle is in the world, on the nearest free cell next to it; killed by the vehicle if there is none | Its weapon may hit only enemies; the original doesn't say. `Infestable` checks on each tick rather than when either changes hands: a vehicle in a transport changes hands with it, and has no cell to let the drone out next to until it is unloaded |
| Disposed of without dying, as an MCV that deploys is | Disposed of | Nothing is left for it to come out of; whether the original lets a drone out of an MCV that deploys is unchecked |
| Enters a transport | Stays inside; no damage until the vehicle is unloaded, and the countdown to the next hit resumes where it stopped | The engine still ticks the traits of an actor that is out of the world, so `Infestable` checks that the vehicle is in the world |
| Its transport is destroyed | Killed with the vehicle, or, if the transport lets the vehicle out, stays inside it | The transport kills or ejects its passengers; the rows above follow |
| Made invulnerable, or frozen by the chrono beam | Stays inside; an invulnerable vehicle's damage modifiers block the drone's hits, and a frozen vehicle's target types turn the drone's warhead away | The damage is a warhead's, as any other |

The drone itself can die inside only by being killed outright: by a script, or with its
owner's defeat. `InfestOnAttack` then tells the vehicle, which forgets it: the infested
condition goes, and nothing comes out.

### What the drone needs from the rules

- `^Vehicle`: `EdibleByLeap`, `Infestable` and `Targetable@infestable` (disabled by the
  infested condition). The importer removes `Infestable` and the target type from every
  unit whose rules mark it one a parasite can't enter. An effect over an infested vehicle
  waits for the art import.
- `dron`: `AttackLeap`, the two armaments, `InfestOnAttack` naming the infest armament.
  `DroneJump`, the weapon whose name the importer matches, is the infest weapon, so its
  damage, rate, range and verses are the original's; `DroneBite`, the kill against
  infantry, inherits its rate and range. The leap's speed comes from the same weapon. The
  infest warhead hits the vehicle's own target type, since `Infestable` applies it to a
  vehicle that has lost the infest one.

## The chrono legionnaire

### The beam holds a target, and the target counts its own erasure

The legionnaire's weapon fires at its imported rate. Its warhead, `TemporalWarhead`, a
warhead of ours, tells the target's `Erasable` that this beam holds it, with the warhead's
erase rate (the original weapon's damage, per tick) and a hold window of twice the delay
the firer's armament waits between its shots, with the firer's reload modifiers, so that a
legionnaire slowed by anything still holds its target between hits. `Erasable`, a trait of
ours on every unit that can be erased:

- keeps **the beams that hold it**, each with its rate and the tick its window ends, in the
  order they first hit, so the sum is the same on every machine. Each hit of a beam sets
  its window to end one hold window after the hit. A beam whose firer dies, leaves the
  world or changes hands lets go at once, window or not, and a hit that lands after its
  firer has died doesn't hold it; a hit the firer lands from its new hands is a new beam. A
  firer that only stops firing, as one ordered to stop or to move does, holds on until its
  window ends, up to two of its reloads later, since the target learns of a beam only from
  its hits;
- on each tick drops the beams whose window has ended and **adds the others' rates** to its
  progress: one beam that keeps firing adds its weapon's damage on every tick, as the
  original does per frame, while its hits are only as frequent as its reload. What a beam
  that has let go added stays in the progress while another beam holds the target;
- **erases** its actor once the progress reaches `ErasureFactor` times its maximum health:
  it kills it, with the firer of the beam that has held it longest as the attacker and an
  erase damage type. A kill deals the actor's whole health with damage modifiers ignored,
  so nothing that protects the actor delays it;
- **releases** it once no beam holds it any more: the progress goes back to zero, so a
  released target is unharmed, as in the original;
- lets every beam go at once when it **changes hands**, as a mission's script may hand it
  over, and its progress goes back to zero as for a release: an attack aimed at it before
  the change no longer aims at it, and one aimed at it after starts from nothing (D-052);
- grants **a frozen condition** while any beam holds it.

`ErasureFactor` is a constant of the original's engine, which its rules don't hold; ModEnc
gives it. The trait's default is that value, and a DECISIONS entry records where it comes
from. The rate is the warhead's alone: neither the target's armor nor the firer's firepower
modifiers change it. ModEnc says the original ignores the first and doesn't say whether it
counts the second; leaving both out keeps the erase time a matter of the weapon and the
target, and the same entry records the choice.

Rejected: the engine's `GrantExternalConditionWarhead` with a timed condition, which
freezes but can't count progress or know when every beam has let go; counting the progress
in the warhead's hits alone, which would tie the erase time to the reload, while the
original ties it to the time the beam holds; keeping the progress after a release, which
the original doesn't (the target comes back unharmed); and porting Romanov's Vengeance's
`AffectedByTemporal` and `TemporalDamageWarhead` (GPL-3.0), which we read. They count by
hit, scale each hit by the warhead's versus, which ModEnc says the original ignores, and
credit the last beam to hit: what would be left of them after a port is the shape this note
already has, a warhead that tells a trait on its target.

### What the frozen condition does

The units react to it:

- `Mobile`, the attack traits, the turrets and `Cloak` pause on it, as upstream's
  `^ChronoDisable` already pauses `Mobile` on its `chronodisable` condition, whose name we
  reuse; a paused `Cloak` uncloaks, so a held submarine can't dive. A frozen building's
  weapons pause the same way, and a frozen transport neither loads nor unloads: its `Cargo`
  is disabled, which keeps its passengers aboard to die with it if it is erased;
- a leaper's armaments pause too, since a leap can't be cancelled and attacks as it lands,
  whether or not the attack trait is paused: a drone or dog held in the air lands without
  biting or going in. A drone's `InfestOnAttack` pauses as well: one held in the tick
  between its landing and its entry stays out, and `Infest` gives it back its attack on the
  vehicle, which waits for the hold to end (D-051);
- deploys, transforms and a deployed desolator's eruption pause or are disabled, so a held
  unit can't change its form or harm anything, nor a held construction yard leave as a
  vehicle; Yuri's psychic wave is disabled the same way. A deploy queued before the hold
  waits for its end, as engine patch 0013 has a paused deploy wait (D-055);
- a held building can't be sold, since selling it would take it out of the beam's reach and
  refund its owner, nor captured, which would free it, as a change of hands does; and a
  held unit can't be crushed: a crush is a kill, which damage modifiers don't stop. Nor can
  it be chronoshifted, nor teleport with a chrono of its own, either of which would take it
  out of the beam's reach. Nor can a held building be charged, and a charge planted before
  the hold waits for its end, as the hold disables the charge's trait, which stops its
  delay: enabled, the trait would keep a charge whose delay ran out during the hold, as
  damage can't reach the building then, and set it off as the hold ended;
- a held chrono miner neither jumps home nor harvests. `ChronoResourceDelivery` waits
  while the miner can't move, and a jump it decided in the tick that a hold began, which
  comes up only once the hold is on, is dropped then, for the delivery to decide again
  once the miner can move; engine patch 0011 has `HarvestResource` wait while `Mobile` is
  paused (D-053);
- every `Targetable` but one requires its absence. The one, `Targetable@erasable`, has the
  target type only the temporal weapon lists, so only other legionnaires keep firing at it;
- `DamageMultiplier@frozen`, with a modifier of 0, keeps off radiation, the one harm but a
  crush that reaches a frozen unit through no weapon: the radiation layer deals it straight
  to every soldier on its cells. Every warhead, splash included, already leaves a frozen
  unit alone, since each checks each victim's target types. An erase is a kill, which
  ignores damage modifiers;
- `WithTranslucency`, a small render modifier of ours, draws the unit see-through. The
  engine has no trait that applies alpha alone: `Cloak` also hides the unit from enemies,
  and `WithColoredOverlay` draws a tinted copy over it. An effect over a frozen unit waits
  for the art import.

A held unit's orders wait and go on once the hold ends, as a move does on upstream's paused
`Mobile`: a drone held as it lands, or as it would go in, goes in, or bites, once it is let
go (D-051), and a leaper ordered at a target while held leaps at it once let go, as engine
patch 0012 keeps a paused leap's target (D-054). A teleport ordered while the unit is held
is dropped when its turn comes, as the unit can't jump, and the unit walks where it was
sent once let go, since the order queues a walk after the jump. A deploy ordered while the
unit is held is dropped, as the engine's deploy refuses orders while it is paused, but
Yuri's, from upstream's ra2 code, takes the order as other orders are taken, and he deploys
once let go; his wave stays off while he is held all the same. A held building's
production, power, support powers and repairs go on (D-052).

The engine pauses or disables each of these traits on its own condition, so the rules name
the frozen condition trait by trait, in `rules/frozen.yaml`: in a template where every
actor that inherits the trait keeps the template's condition, and in an actor's own rules
where it gives the trait itself, as an attack trait or a turret usually is, or where it
takes the template's away and adds its own, or sets the trait's condition anew, as the
Guardian GI's rules do his crush's. `CheckFrozenActors`, a lint rule of ours, fails
`make test` for any erasable actor with such a trait that doesn't name it, so a new unit
can't be left able to fire, leap, teleport, deploy, transform, erupt, cloak, be sold,
captured, crushed or chronoshifted, or be shot at while frozen. It finds `Crushable` and
`PortableChrono`, whose rules types the engine keeps to itself, by their types' names.

### Erasing

An erase takes the unit out of the world in a frame-end task and then kills it there with
the erase damage type (D-049), so the legionnaire's owner is credited and the legionnaire
gains experience. The engine kills a transport's passengers the same way, and its death
effects that spawn actors or fire warheads skip an actor out of the world, so no husk,
explosion or debris is left. The infantry's death animations and sounds play only for the
damage types they name, which the erase type isn't. A unit that has died since, in the same
tick, is left alone; one that has left the world is killed where it is. A transport's
passengers die with it, even in one that lets them out on death, since out of the world it
isn't on the ground, where `Cargo` lets them out; so does a drone inside an erased vehicle.

### What the legionnaire needs from the rules

- `^Erasable`, a template that `^Vehicle`, `^Infantry`, `^Ship` and `^Building` inherit:
  `Erasable`, `Targetable@erasable` (the temporal weapon's own target type, so the
  legionnaire picks only what it can erase), `DamageMultiplier@frozen` and
  `WithTranslucency@frozen`. The importer removes these from every unit its rules mark
  unwarpable. Aircraft don't inherit it, so none is erasable, not even landed. Nor are the
  dolphin and the giant squid, which upstream builds apart from `^Ship`; M5's faithfulness
  pass checks whether the original's beam holds them.
- Like upstream's, the beam reaches only the ground and the water's surface:
  `Targetable@erasable` requires a paratrooper's or a paradropped vehicle's parachute to be
  gone and a submarine to be surfaced, and a rocketeer, which flies as an aircraft does,
  isn't erasable at all.
- Every erasable actor: its other `Targetable` traits, attack traits, turrets, `Mobile`,
  `Cloak`, `Cargo`, a leaper's armaments, `InfestOnAttack`, deploys, transforms,
  `PeriodicExplosion`, `Sellable`, `Capturable`, `Crushable`, `Chronoshiftable` and
  `PortableChrono` react to the frozen condition, as the lint rule checks.
- `cleg`: the temporal weapon in its rookie and elite forms, with their imported rate,
  range and erase rate, and the IFV's beam, which it fires with a legionnaire aboard,
  erases in the same way. The weapon's warheads, the effect included, affect only the
  temporal target type, the one a frozen target keeps. Upstream's legionnaire has no
  `AutoTarget`, so it fires only when ordered; ours inherits the ground units' template,
  as the original's picks its own targets.

## Edge cases

Each gets a test-map case, and each case is shown to catch a break of what it tests.

The drone:

1. A soldier it leaps at dies at once, even an elite one, and the drone stands on the
   soldier's cell.
2. A vehicle it leaps at takes it in and loses health at the weapon's rate.
3. The vehicle it kills lets it out unharmed, and it attacks the next.
4. A vehicle killed by something else takes the drone with it.
5. A depot's repair kills it; veterancy's healing doesn't.
6. A vehicle that comes to the drone's side lets the drone out next to it; one that does so
   in a transport keeps the drone until it is unloaded.
7. A vehicle in a transport takes no damage until it is unloaded, and the drone's countdown
   to its next hit waits until then.
8. A second drone ordered at an infested vehicle leaves it alone, and goes into a free one.
9. A vehicle that moves during the leap still takes the drone in.
10. A vehicle that dies as the drone lands on it leaves the drone on the ground, free.
11. A vehicle whose transport is destroyed takes its drone with it.
12. A vehicle killed on a cell a husk then holds lets its drone out next to it.
13. It never attacks a building, nor a unit marked unenterable.
14. A vehicle killed with a husk on its cell and every cell next to it held kills its drone
    too.
15. A drone given another order while it leaps at a vehicle obeys it, and the vehicle stays
    uninfested and open to another drone.

The legionnaire:

16. Its target freezes: it neither moves nor fires, and nothing but another legionnaire's
    beam can aim at it.
17. Two targets of different strength take times in the ratio of their strengths.
18. Its elite beam erases faster.
19. A target no beam holds any more is released unharmed, and a new beam starts from zero.
20. Two beams on one target add up, and the legionnaire that held it first is credited.
21. An erased unit leaves no husk, and the kill is credited to the legionnaire and its
    owner.
22. An erased transport's passengers and an erased vehicle's drone die with it.
23. It never fires at an aircraft in the air, nor at a unit marked unwarpable.
24. A splash weapon that hits a frozen unit does it no harm; nor does radiation.
25. A building it holds stops firing and is erased in the time its strength gives.
26. A frozen transport can't be unloaded or loaded, and its passengers die with it when it
    is erased.
27. A legionnaire whose reload a condition slows still holds and erases its target.
28. A legionnaire killed while its beam holds a target lets go of it at once, and the
    target is released unharmed.
42. A target that changes hands while a beam holds it is released at once, unharmed.
47. A legionnaire that changes hands while its beam holds a target lets go of it at once,
    and the target is released unharmed.
48. A unit whose hold grants it no condition drives on while held, is released unharmed,
    and a beam can still erase it.

The two together:

29. A vehicle a drone is in takes no damage from the drone while a beam holds the vehicle,
    and loses health to the drone again once the beam lets it go.
30. A drone whose owner is defeated while it is inside leaves its vehicle uninfested, and
    nothing comes out.
31. A drone held in the air as it leaps at a tank lands without going in, and goes in once
    the hold ends; one held as it leaps at a soldier lands without biting him, and bites
    him once the hold ends.
43. A drone held in the tick between its landing on a tank and its entry stays out, and
    once the hold ends leaps after the tank, which has driven off meanwhile, and goes in.

What the beam can't reach:

32. It can't hold a soldier under its parachute, a submerged submarine or a rocketeer, and
    a submarine it holds can't dive.

What a hold stops besides moving and firing:

33. A held desolator gives off no radiation, even deployed.
34. A held construction yard doesn't undeploy, and a held power plant can't be sold.
35. A held soldier can't be crushed.
36. A held chrono miner on its way home stays where it is, though its dock is free, and one
    held as it harvests takes in no ore; each goes on once the hold ends.
37. The Chronosphere leaves a held unit where it is.
38. A held Guardian GI can't be crushed, though his own rules set his crush's condition,
    nor deploy when ordered to.
39. A drone held as it is ordered at a soldier leaves him alone, and bites him once the
    hold ends.
41. A held terrorist's deploy, queued before the hold, waits for the hold to end, and he
    goes off then.
44. A held power plant can't be captured until the hold ends.
45. A held legionnaire ordered to teleport stays where it is, while a free one teleports,
    and walks where it was sent once the hold ends.
46. A held power plant can't be charged, and a charge planted on one before the hold
    waits for its end and goes off after it.

What the drone can't reach:

40. A tank under its parachute: a drone ordered at it stays where it is, and goes in once
    the tank has landed.

## Importer

- The drone's weapon: its damage, rate, range and leap speed, through the existing
  conversions; its warhead's verses become the infest weapon's damage verses. The rules
  flag that keeps a parasite out marks a unit unenterable.
- The legionnaire's weapons: rate and range as usual; the damage becomes the erase rate
  per tick; the rules flag that keeps a unit unwarpable marks it so.

## Interfaces (compiling stubs first)

- `class InfestOnAttackInfo : TraitInfo` (`ArmamentNames`); `class InfestOnAttack :
  INotifyAttack, INotifyKilled, INotifyActorDisposing` (`Actor Host`, which `Infest` sets
  through `EnteredHost(Actor host)` and the host clears through `LeftHost()`).
- `class Infest : Activity`
  (`Infest(Actor host, Armament armament, AttackBase attack, InfestOnAttack infester)`).
- `class InfestableInfo : TraitInfo` (`InfestedCondition`); `class Infestable : ITick,
  ISync, INotifyKilled, INotifyActorDisposing, INotifyDamage` (`bool CanTake(Actor self,
  Actor infester)`, `void Take(Actor self, Actor infester, Armament armament)`, `void
  Lost(Actor self, Actor infester)`).
- `class TemporalWarhead : Warhead` (`ErasePerTick`).
- `class ErasableInfo : TraitInfo` (`FrozenCondition`, `ErasureFactor`,
  `EraseDamageTypes`); `class Erasable : ITick, ISync, INotifyOwnerChanged`
  (`void Hold(Actor self, Actor firer, int erasePerTick, int window)`).
- `class ErasureProgress<TFirer>`: the beams, each with its firer, rate and window, and the
  sum, with no actor in it, so its rules can be unit-tested
  (`void Hold(TFirer firer, int erasePerTick, int windowEnd, Func<TFirer, bool> canHold)`,
  `void LetGo()`).
- `class TeleportProperties : ScriptActorProperties` (`void OrderTeleport(CPos cell)`), for
  the test maps.
- `class WithTranslucencyInfo : ConditionalTraitInfo` (`Alpha`); `class WithTranslucency
  : ConditionalTrait<WithTranslucencyInfo>, IRenderModifier`.
- `static class ConditionImplication` (`bool HoldsWhile(BooleanExpression, string)`, `bool
  FailsWhile(BooleanExpression, string)`): whether a trait's condition pauses or disables
  it whenever another condition is granted, tried over every combination of the conditions
  it names; and `class CheckFrozenActors : ILintRulesPass`, which uses it.

Only `WithTranslucency` is conditional, as the frozen condition turns it on. No rules turn
the others off, and each would need a defined end for a drone or a beam it held when it was
turned off.

## Tests

- **NUnit**: `ErasureProgress` (one beam, two beams, a window that ends, a beam that
  returns, the erase tick for given strengths and rates, the order of beams, a hit from a
  firer that can no longer hold, a firer that stands for an actor in given hands, letting
  every beam go); the infest and erase traits' rules checks (`RulesetLoaded`);
  `ConditionImplication`; the importer rows in pytest.
- **Test maps**: `drone` for cases 1-15, 30, 39, 40 and 43, `chrono` for cases 16-29,
  31-35, 41, 42, 44 and 45, `chrono-hold`, which goes on from it, for cases 46-48, and the
  chrono miner's, the Chronosphere's and the Guardian GI's maps for cases 36-38, each case
  placing its own actors, as M3b's maps do. Each case is checked against a break. A case
  that must time a hold to the tick, as one between a drone's landing and its entry, holds
  the unit by granting it the frozen condition, as a beam does, and a case orders a
  teleport through `OrderTeleport`, a script function of ours, as the engine's scripting
  has none. No case times a hold that begins in the tick a chrono miner's jump is decided,
  which the jump's own check covers.

## Delegation

I write this note, the stubs, `ErasureProgress`'s tests, the test plans and the reviews.
The local models draft the traits behind the stubs, `TemporalWarhead`, the render
modifier, the importer rows, the rules and the test maps' Lua, in tasks of one to three
files.

## Risks

- From its landing until `Infest` has taken it out, a tick when the vehicle stood still
  and a few more when it moved during the leap, the drone stands on the cell the vehicle
  stood on when the leap began, where anything may hit or crush it as on any other cell.
- The Metal renderer has drawn alpha on sprites (cloak); alpha on voxel models has to be
  checked by screenshot.
- M3 is already past twice its estimate; M3c adds two features of about M3b's size each.
