# M4g — the chaos drone's berserk gas

The Yuri side's chaos drone (`caos`) releases a gas that sends the units it touches
berserk: for a while each one takes no orders and attacks whatever is near it, its own
side's units among them. This note fixes the approach, the interfaces and the tests before
any of it is built.

Sources: the engine's traits, read in its source; ModEnc's public pages on `Psychedelic`,
`BerserkFriendly`, `AreaFire` and `DeployFire`; the reference mods (`reference-mods.md`);
Wenbo's files, through the importer, for every number. No number from his files is typed
here, and which types his files make immune or safe from berserk units is the import's.

## What the original does (ModEnc)

- A `Psychedelic` warhead sends each unit it reaches berserk for as many frames as its
  weapon's damage, scaled by the armour's `Verses` like damage. A unit owned by the firer's
  player is never affected; an ally's is, unless the warhead's `AffectsAllies` says no. A
  unit immune to psionics is immune to it, and buildings are, as they are to psionics.
- A berserk unit ignores its orders and attacks the units near it, its friends as if they
  were enemies, but never a type marked `BerserkFriendly`. It is tinted.
- An `AreaFire` weapon detonates at the cell its firer stands in, whatever it was aimed
  at; a unit that can `DeployFire` fires its deploy weapon at the ground beneath it when
  deployed.

## What upstream does

- **Auto-targeting.** `AutoTarget` looks for a target when its actor is idle, every few
  ticks (`MinimumScanTimeInterval` to `MaximumScanTimeInterval`, by the shared random),
  within its `ScanRadius` or its armaments' longest range; it takes only the relationships
  its attack bases fire on unforced (`UnforcedAttackTargetStances`), the target types and
  order of its `AutoTargetPriority` traits, and retaliates when damaged. A trait that
  implements `IOverrideAutoTarget` and returns true stops both the scan and the
  retaliation (`AutoTarget.cs:232`, `:293`).
- **Armaments.** An armament fires unforced at `TargetRelationships` (enemies) and forced
  at `ForceTargetRelationships` (enemies, neutrals and allies, own units included);
  `AttackBase.AttackTarget(target, source, queued, allowMove, forceAttack)` starts an
  attack as an order does.
- **Refusing orders.** `RejectsOrders` refuses the orders in its `Reject` list, or every
  order when the list is empty, while its condition holds, unless one of its `Except`.
  With more than one enabled, an order passes if any enabled instance excepts it, fails if
  any rejects it by name, and otherwise passes if any enabled instance has a `Reject` list
  at all (`RejectsOrders.cs:50`): an instance that rejects some orders by name lets every
  other order through, even past one that rejects all. Upstream's deployed GI rejects
  `Move` and boarding by name; our enslaved slave rejects everything (D-076).
- **Timed conditions.** `ExternalCondition` grants its condition for a duration each
  caller names. Without caps every grant keeps its own timer and the condition holds until
  the last one runs out, so a second grant lasts as long as the longer of the two.
- **Spread warheads.** `SpreadDamageWarhead` reaches every actor within its range, scales
  its damage by falloff with distance and by `Versus` against the actor's armour, and
  inflicts it through `InflictDamage`, which a subclass may override.
- **Deploying to fire.** Upstream's Yuri (`yuri`) fires its psychic wave by deploying: a
  `GrantTimedConditionOnDeploy` grants a condition for a few ticks, and a
  `PeriodicExplosion` that needs it impacts the weapon at the actor's position.
- **Tints.** `WithColoredOverlay` tints sprites and voxels while its condition holds, as
  the iron curtain's does.
- **Reference mods.** `OpenRA.Mods.AS`'s `Berserkable`, in cookgreen/Yuris-Revenge
  (GPL-3.0), is a conditional trait that, when idle, queues an attack on a random actor in
  range and removes and re-adds its actor to the world to drop its targets.

## Behaviour

### Going berserk

- The gas's warhead, `BerserkWarhead`, is a spread warhead whose damage is a time: each
  actor in its range gets its `ExternalCondition@berserk` for the damage in ticks,
  scaled by falloff, `Versus` and the actor's own damage modifiers exactly as damage
  would be, so that what keeps damage off a unit, the iron curtain, keeps the gas off.
  It never touches an actor of the firer's player, nor one without an
  `ExternalCondition` for its condition that takes the firer's grant: an immune actor, a
  building. Its `ValidRelationships` and target types do the rest, as any warhead's do.
- A second hit while berserk sets the time left to the longer of the two
  (`ExternalCondition` without caps, D-121). A hit of no time, or less, does nothing.
- While `berserk` holds:
  - `RejectsOrders@berserk` refuses every order, from players and bots alike.
  - `Berserkable` overrides the actor's auto-targeting, and on becoming enabled stops
    the actor as a stop order does. When idle it picks, every few ticks, the actor it would
    attack if all were enemies: one within its `AutoTarget`'s scan radius, or its
    armaments' longest range without one, that its player can see, that one of its
    enabled armaments can hit when forced, that is neither itself nor of a type in its
    `InvalidTargets` (`BerserkFriendly`), and that one of its enabled `AutoTargetPriority`
    traits takes by target type, whatever their relationships. An actor that never picks a
    target by itself, as the demolition truck, has no such trait: it takes the types that
    `DefaultTargets` names, those that upstream's armed units take. It takes the highest
    priority, then the nearest, then the lowest actor id (so that no order of the actor map
    decides), and attacks it as a forced attack that may move.
  - `WithColoredOverlay@berserk` tints it.
- When `berserk` runs out, `Berserkable` stops the actor as a stop order does, since a
  cancelled attack leaves a turret firing on its target while it stays in range, and the
  actor goes back to its owner's control and its own auto-targeting.
- An unarmed actor refuses orders and attacks nothing while berserk.

### The drone

- `caos` attacks the enemies that come within its weapon's range as any armed unit does;
  its weapon's `AreaFire` projectile detonates the gas at the drone's own cell.
- It aims only at what the gas can send berserk. The engine fires a weapon at whatever the
  weapon's own target types take and never asks its warheads, so `ChaosAttack` is valid
  against one type alone, `Berserkable`, which `^Berserkable` gives and which goes wherever
  the rest of that template does. With the ordinary types the drone would burst its gas
  beside a sentry gun or an immune tank and stay there, since the gas never kills. The
  ground has no such type, so a player can't order the drone to fire at a bare spot; its
  deploy bursts the gas anywhere.
- Deploying fires the same gas at once, as upstream's `yuri` fires its wave: a
  `GrantTimedConditionOnDeploy` for one tick and a `PeriodicExplosion` that needs it. The
  deploy's cooldown is the gas's reload, which the importer copies, so that deploying
  bursts it no more often than attacking does. The two keep their own time, though: a
  drone that has just attacked can deploy at once, and the second burst lengthens what it
  reaches only to the longer of its two times, as a second drone's would. The deploy
  bursts at the drone's centre, the attack's `AreaFire` at the centre of its cell, on the
  ground or on the deck of a high bridge (`Surface`): the same point while the drone stands,
  as it does once it has turned to deploy.
- The gas's animation plays where it detonates (`CreateEffect`), whatever stands there
  (`ImpactActors: false`). It lies on the ground (`ZRamp: 1`), as upstream's ring of the ion
  storm does, which is the same file: standing up, as upstream's wave did, it loses its lower
  part to the terrain in front. The wave is upstream's, so Yuri's and Yuri Prime's lies on the
  ground now too.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| An enemy unit is gassed near its own side's units | It attacks them | Forced attack, all relationships | `turns-on-own-side` |
| The drone's own player's units are in the gas | Unaffected | The warhead skips the firer's player | `own-units-unaffected` |
| An ally's unit is in the gas | It goes berserk | `ValidRelationships` includes allies | `ally-affected` |
| A unit immune to psionics is in the gas | Unaffected | It has no `Berserkable` (the import's removal row) | `immune-unaffected` |
| A building is in the gas | Unaffected | No `Berserkable` | `building-unaffected` |
| A drone left to itself stands by a building and an immune unit | It holds its gas until there is an enemy it can send berserk, however much farther off | `ChaosAttack` is valid against `Berserkable` alone | `spares-what-gas-spares` |
| A submarine under water, or a unit under its parachute, is near the drone | Not aimed at, and unaffected | It drops `Targetable@berserkable`, and the gas's warhead takes neither's target types | none |
| A berserk unit's owner orders it | Refused | `RejectsOrders@berserk` | none: a script can't give an order; the lint |
| A berserk GI is deployed | It refuses every order, even those its deployment allows | `RejectsOrders@deployment` needs `!berserk` | none: the lint |
| The time runs out | It stops its attack and obeys again | `Berserkable` stops it on disable | `berserk-ends` |
| A harvester's time runs out | It goes back to work, as when it is made | The gas cancelled its harvest, and `Harvester` has no idle hook to resume it, so `Berserkable` queues the search on disable | `harvester-back-to-work` |
| An enslaved slave's time runs out | It goes back to its miner's work, and comes in when the miner calls | `SlaveChild` gives an idle slave its work; with `SearchOnCreation: false` its `Harvester` gets no search of its own, which would never end | `berserk-slave`, in `slave-miner` |
| A slave's time runs out as it unloads | The same | The end cuts the engine's dock sequence short, which then queues that endless search all the same; `SlaveHarvest` drops it | `berserk-unloading`, in `slave-miner` |
| The gas gives a unit's armour no share | Unaffected, neither for no time nor for good | A time of nothing grants nothing | `no-time-no-berserk` |
| A unit under the iron curtain is in the gas | Unaffected | The curtain's damage modifier of 0 scales its time to nothing | `iron-curtain-no-berserk` |
| A second, longer hit lands | It stays berserk until the longer ends | Timed tokens, no caps | `longer-hit-extends` |
| A second, shorter hit lands | The first's time stands | Same | `shorter-hit-keeps-time` |
| A `BerserkFriendly` unit stands nearer than any other | Never attacked by a berserk unit | `InvalidTargets` | `berserk-friendly-spared` |
| Nothing it can hit is in reach | It stands, refusing orders | No target | `unarmed-stands` |
| A unit that never picks a target by itself goes berserk | It attacks the nearest unit or defence | `DefaultTargets` | `picks-without-priorities` |
| A drone gasses units on the deck of a high bridge | Whoever is on the deck beside it goes berserk, and nobody under the bridge | `AreaFire` bursts on the surface its firer stands on | `on-high-bridge` |
| An enslaved slave is berserk, or a slave miner that looks for ore | The gas stops either. The slave goes back to its miner's work as soon as it has nothing to attack, and the miner looks for ore again once it has had nothing to do for its kick's delay, berserk or not; it comes to its senses as it deploys | Both go to work without an order, and a building can't go berserk | none |
| The drone dies after gassing | The berserk lasts its time | The tokens outlive their source | `drone-death-keeps-berserk` |
| A berserk unit dies | Nothing more | The actor is gone | none |
| A berserk unit is taken by mind control | It stays berserk, now attacking its new owner's units too | The condition is the actor's | `controlled-stays-berserk` |
| A mind-controlled unit of the drone's player is in the gas | Unaffected | Its owner is the firer's player | `controlled-by-firer-unaffected` |
| A tractor beam holds a tank in the air beside the drone | Not aimed at, and unaffected | From `airborne` up it drops `Targetable@berserkable` with its other ground target types, and the gas's warhead takes none of the types it has there (D-108) | `lifted-spared` |
| A tractor beam lifts a berserk vehicle, or the gas reaches one as it rises | It fires from the air at what it reaches, and takes no order, not even those to attack and to stop that a lifted vehicle takes | `RejectsOrders@lifted` needs `!berserk` | `lifted-stays-berserk` |
| A miner that a tractor beam took from its harvest goes berserk | It goes back to its harvest once the beam lets go, berserk or not | `Tractable` queues it again | none |
| A temporal beam holds a unit in the gas | Unaffected | A held unit is targetable only by temporal weapons (D-052) | `frozen-unaffected` |
| A temporal beam holds a berserk unit | It stops attacking; its time runs on | Attacks and `Berserkable` pause while frozen | `frozen-berserk-pauses` |
| A transport with passengers is gassed | The transport goes berserk; its passengers are untouched | Passengers aren't in the world | `passengers-untouched` |
| A berserk transport | Refuses to unload | Every order refused | none: a script can't give an order |
| An aircraft or a rocketeer flies over the gas, or a helicopter stands in it | Unaffected | Vehicles, soldiers and ships inherit `^Berserkable`; an aircraft doesn't, landed or not, and the rocketeer, which flies as they do, gives it up | none |
| A dolphin or a giant squid is in the gas | Unaffected | Upstream's rules build each as an actor of its own, not as a ship, so neither inherits `^Berserkable` | none |
| The drone deploys | It releases the gas at once | `GrantTimedConditionOnDeploy` | `deploy-releases-gas`, through `OrderTimedDeploy` |

## Alternatives

- **Porting `OpenRA.Mods.AS`'s `Berserkable`:** it picks a random actor rather than by the
  unit's own priorities, leaves orders to the player, and drops its targets by taking its
  actor out of the world and back, which notifies every trait that watches the world.
- **A berserk timer of our own** in `Berserkable` (D-120): `ExternalCondition` already keeps
  timed grants, the longer one winning, and shows them to the condition-timer bars; a
  timer of our own would only add the original's negative damage, by which a hit shortens
  the time.
- **Swapping armaments** for berserk copies that fire at every relationship unforced, so
  that `AutoTarget` does the choosing: every armed unit would need a second set of
  armaments, and `AutoTargetPriority`'s relationships would still exclude allies.
- **A world `IValidateOrder`** to refuse the orders: the cursor would still offer them,
  where `RejectsOrders` shows the refusal as upstream's deployed GI does (D-120).
- **An engine patch** so that an instance of `RejectsOrders` that rejects everything
  wins over one that rejects by name: avoidable, since only the deployed GI's instance
  meets a berserk one, and the lint keeps it so (D-120).
- **`GrantExternalConditionWarhead`:** its duration is fixed; the original's is scaled
  by armour and falloff.

## Interfaces

- **`BerserkWarhead`** (`OpenRA.Mods.YR/Warheads/BerserkWarhead.cs`):
  `SpreadDamageWarhead`, with `[FieldLoader.Require] string Condition` — the
  `ExternalCondition` it grants; `Damage` is the time in ticks. `IsValidAgainst` adds:
  the victim isn't the firer's player's and has an `ExternalCondition` for `Condition`
  that can take the firer's grant (a `Berserkable` is disabled until the condition comes,
  so it can't be the test). `InflictDamage` grants the condition for the scaled time,
  which is the damage pipeline's `Util.ApplyPercentageModifiers(Damage, modifiers +
  Versus)` scaled again by the victim's and its owner's `IDamageModifier`s, as `Health`
  scales damage, and does nothing for a time of nothing, which the falloff's last steps
  and the iron curtain give and which would grant the condition for good. A `Damage`
  below one fails `CheckBerserkActors`, as does a `Condition` that no actor's
  `Berserkable` needs, which would send nothing berserk: `SpreadDamageWarhead` implements
  the weapon's rules check itself, and a subclass that did too would hide it.
- **`Berserkable`** (`OpenRA.Mods.YR/Traits/Berserkable.cs`):
  `PausableConditionalTrait`, `INotifyIdle`, `IOverrideAutoTarget`, `ISync`; its
  `RequiresCondition` is the berserk condition and must be set. Fields:
  `InvalidTargets` (target types never picked), `MinimumScanTimeInterval`,
  `MaximumScanTimeInterval`. The next look is a deadline of the world's tick, synced as
  `AutoTarget` syncs its own count, so that the trait, which every unit has, needs no tick
  of its own. The choice follows `AutoTarget.ChooseTarget` inline, with
  every relationship, forced armaments and the actor id as the last tie-break; the test
  map's cases check it, as nothing in it is worth a pure function of its own. When the
  berserk ends, a harvester's search for ore is queued again, as `Harvester` queues it
  when the harvester is made.
- **`AreaFire`** (`OpenRA.Mods.YR/Projectiles/AreaFire.cs`): an `IProjectile` that
  impacts its weapon at the centre of its firer's cell on its first tick.
- **`CheckBerserkActors`** (`OpenRA.Mods.YR/Lint/`): each actor with a `Berserkable`
  names one condition in its `RequiresCondition`, has a `RejectsOrders` with no `Reject`
  or `Except` list that holds while that condition is granted, and every other
  `RejectsOrders` with a list fails while it is (`ConditionImplication`); each
  `BerserkWarhead` grants at least one tick, of a condition some `Berserkable` needs; and
  its weapon aims at no actor without a `Berserkable`. NUnit tests.
- **`CheckFrozenActors`**: `Berserkable` must pause while frozen.
- **`TimedDeployProperties`** (`OpenRA.Mods.YR/Scripting/`): the scripting method
  `OrderTimedDeploy()`, which orders an actor's `GrantTimedConditionOnDeploy` deploys as a
  player's queued order does, so that the test map deploys the drone.
- **Rules:** `^Berserkable` (`rules/defaults.yaml`): `ExternalCondition@berserk`,
  `Berserkable` with `InvalidTargets: BerserkFriendly` and `PauseOnCondition:
  chronodisable`, `RejectsOrders@berserk`, `WithColoredOverlay@berserk` with a red of
  our own, and `Targetable@berserkable`, which a frozen unit, one under its parachute, one that
  a tractor beam holds in the air and a submerged one drop. `^Vehicle`, `^Infantry` and `^Ship`
  inherit it; the GI's and the guardian GI's `RejectsOrders@deployment` also need `!berserk`.
  `^BerserkFriendly` adds a `Targetable@BerserkFriendly` that a frozen actor drops.
- **`caos`** (`rules/yuri-vehicles.yaml`) and its weapon `ChaosAttack`, the name the
  importer matches (`weapons/psychic.yaml`): `AreaFire`, a `Berserk` warhead and the gas's
  `CreateEffect`; the deploy as above, both in `rules/frozen.yaml` where the freeze lint
  asks. Its spread and falloff come from the import too, since M5 ([blasts.md](blasts.md)).
- **Importer** (`tools/import/ini_mapping.toml`, a block of M4g's): `Berserk` joins the
  damage warheads, so that the gas takes its weapon's damage as its time and its
  warhead's Verses; a second `ImmuneToPsionics` removal takes `Berserkable`, its
  condition, refusal, tint and target type; `[[flag_inherit]]` rows give the infantry and vehicles
  marked `BerserkFriendly` `^BerserkFriendly`; an `[[actor_weapon]]` row copies the gas's
  reload into the deploy's cooldown. The warhead's relationships are ours: the importer
  reads no `AffectsAllies`. The gas's animation through the effect rows of
  `tools/import/art_sequences.toml` (D-126). Tests in `tests/tools/`.
- **AI:** the bot builds `caos` among its Yuri vehicles (`rules/ai.yaml`).

## Test maps

`berserk-gas`, with the cases above. The map gives its own drone weapon and the gassed
units its own numbers (time, reach, armour), so no case depends on the import. Each case is
shown to fail under a break of the rules, but for those that only the game's code decides,
which M4g's report names.

## Open questions

1. Does the original's second gassing add to the time left, replace it or keep the
   longer? Ours keeps the longer (D-121).
2. Do the original's berserk units chase a target out of their reach? Ours chase it, as
   an attack order does.
3. Do the units a berserk unit attacks fire back at it? Ours don't if it is their own
   player's, as upstream's units never retaliate against their own side.
4. Does the original's drone fire at enemies on its own, as well as when deployed? Ours
   does both.
5. Does the original's gas reach a helicopter that stands in it, a dolphin or a giant squid?
   Ours spares all three.
