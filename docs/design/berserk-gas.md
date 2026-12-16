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
  actor in its range gets its `ExternalCondition@berserk` for the damage in ticks, scaled
  by falloff and `Versus` exactly as damage would be. It never touches an actor of the
  firer's player, nor one without an enabled `Berserkable`; its `ValidRelationships` and
  target types do the rest, as any warhead's do.
- A second hit while berserk sets the time left to the longer of the two
  (`ExternalCondition` without caps, D-121). A hit of no time, or less, does nothing.
- While `berserk` holds:
  - `RejectsOrders@berserk` refuses every order, from players and bots alike.
  - `Berserkable` overrides the actor's auto-targeting, and on becoming enabled cancels
    whatever the actor was doing. When idle it picks, every few ticks, the actor it would
    attack if all were enemies: one within its `AutoTarget`'s scan radius, or its
    armaments' longest range without one, that its player can see, that one of its
    enabled armaments can hit when forced, that is neither itself nor of a type in its
    `InvalidTargets` (`BerserkFriendly`), and that one of its enabled `AutoTargetPriority`
    traits takes by target type, whatever their relationships. It takes the highest
    priority, then the nearest, then the lowest actor id, and attacks it as a forced attack
    that may move.
  - `WithColoredOverlay@berserk` tints it.
- When `berserk` runs out, `Berserkable` cancels the attack, and the actor goes back to its
  owner's control and its own auto-targeting.
- An unarmed actor refuses orders and attacks nothing while berserk.

### The drone

- `caos` attacks the enemies that come within its weapon's range as any armed unit does;
  its weapon's `AreaFire` projectile detonates the gas at the drone's own cell.
- Deploying fires the same gas at once, as upstream's `yuri` fires its wave: a
  `GrantTimedConditionOnDeploy` for one tick and a `PeriodicExplosion` that needs it.
- The gas's animation plays where it detonates (`CreateEffect`).

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| An enemy unit is gassed near its own side's units | It attacks them | Forced attack, all relationships | `turns-on-own-side` |
| The drone's own player's units are in the gas | Unaffected | The warhead skips the firer's player | `own-units-unaffected` |
| An ally's unit is in the gas | It goes berserk | `ValidRelationships` includes allies | `ally-affected` |
| A unit immune to psionics is in the gas | Unaffected | It has no `Berserkable` (the import's removal row) | `immune-unaffected` |
| A building is in the gas | Unaffected | No `Berserkable` | `building-unaffected` |
| A berserk unit's owner orders it | Refused | `RejectsOrders@berserk` | none: a script can't give an order; the lint |
| A berserk GI is deployed | It refuses every order, even those its deployment allows | `RejectsOrders@deployment` needs `!berserk` | none: the lint |
| The time runs out | It stops its attack and obeys again | `Berserkable` cancels on disable | `berserk-ends` |
| A second, longer hit lands | It stays berserk until the longer ends | Timed tokens, no caps | `longer-hit-extends` |
| A second, shorter hit lands | The first's time stands | Same | `shorter-hit-keeps-time` |
| A `BerserkFriendly` unit stands nearer than any other | Never attacked by a berserk unit | `InvalidTargets` | `berserk-friendly-spared` |
| Nothing it can hit is in reach | It stands, refusing orders | No target | `unarmed-stands` |
| The drone dies after gassing | The berserk lasts its time | The tokens outlive their source | `drone-death-keeps-berserk` |
| A berserk unit dies | Nothing more | The actor is gone | none |
| A berserk unit is taken by mind control | It stays berserk, now attacking its new owner's units too | The condition is the actor's | `controlled-stays-berserk` |
| A mind-controlled unit of the drone's player is in the gas | Unaffected | Its owner is the firer's player | `controlled-by-firer-unaffected` |
| A temporal beam holds a unit in the gas | Unaffected | A held unit is targetable only by temporal weapons (D-052) | `frozen-unaffected` |
| A temporal beam holds a berserk unit | It stops attacking; its time runs on | Attacks and `Berserkable` pause while frozen | `frozen-berserk-pauses` |
| A transport with passengers is gassed | The transport goes berserk; its passengers are untouched | Passengers aren't in the world | `passengers-untouched` |
| A berserk transport | Refuses to unload | Every order refused | none: a script can't give an order |
| An aircraft flies over the gas | Unaffected | `^Berserkable` is for ground units and ships | none |
| The drone deploys | It releases the gas at once | `GrantTimedConditionOnDeploy` | none: a script can't deploy it; the test map's own trigger |

## Alternatives

- **Porting `OpenRA.Mods.AS`'s `Berserkable`:** it picks a random actor rather than by the
  unit's own priorities, leaves orders to the player, and drops its targets by taking its
  actor out of the world and back, which notifies every trait that watches the world.
- **A berserk timer of our own** in `Berserkable` (D-120): `ExternalCondition` already keeps
  timed grants, the longer one winning, and shows them to the condition-timer bars; a
  timer of our own would only add the original's negative damage, which shortens the
  time, and no weapon of the original's has it.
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
  the victim isn't the firer's player's and has an enabled `Berserkable`.
  `InflictDamage` grants the condition for the scaled time, which is the damage
  pipeline's `Util.ApplyPercentageModifiers(Damage, modifiers + Versus)`. A `Damage`
  below one fails the rules (`IRulesetLoaded`).
- **`Berserkable`** (`OpenRA.Mods.YR/Traits/Berserkable.cs`):
  `PausableConditionalTrait`, `INotifyIdle`, `ITick`, `IOverrideAutoTarget`; its
  `RequiresCondition` is the berserk condition and must be set. Fields:
  `InvalidTargets` (target types never picked), `MinimumScanTimeInterval`,
  `MaximumScanTimeInterval`. The choice is a pure function,
  `BerserkTargeting.Choose<T>(candidates)`, over each candidate's priority, distance and
  id, with NUnit tests.
- **`AreaFire`** (`OpenRA.Mods.YR/Projectiles/AreaFire.cs`): an `IProjectile` that
  impacts its weapon at the centre of its firer's cell on its first tick.
- **`CheckBerserkActors`** (`OpenRA.Mods.YR/Lint/`): each actor with a `Berserkable`
  names one condition in its `RequiresCondition`, has a `RejectsOrders` with no `Reject`
  or `Except` list that holds while that condition is granted, and every other
  `RejectsOrders` with a list fails while it is (`ConditionImplication`). NUnit tests.
- **`CheckFrozenActors`**: `Berserkable` must pause while frozen.
- **Rules:** `^Berserkable` (`rules/defaults.yaml`): `ExternalCondition@berserk`,
  `Berserkable` with `InvalidTargets: BerserkFriendly` and `PauseOnCondition:
  chronodisable`, `RejectsOrders@berserk` and `WithColoredOverlay@berserk` with a red of
  our own. `^Vehicle`, `^Infantry` and `^Ship` inherit it; the GI's and the guardian GI's
  `RejectsOrders@deployment` also need `!berserk`. `^BerserkFriendly` adds a
  `Targetable@BerserkFriendly` that a frozen actor drops.
- **`caos`** (`rules/yuri-vehicles.yaml`) and its weapon `ChaosGas`
  (`weapons/psychic.yaml`): `AreaFire`, a `Berserk` warhead and the gas's
  `CreateEffect`; the deploy as above, both in `rules/frozen.yaml` where the freeze lint
  asks.
- **Importer** (`tools/import/ini_mapping.toml`, a block of M4g's): a `[[warhead_field]]`
  for the berserk warhead's time; `ImmuneToPsionics` also removes `Berserkable`, its
  condition, rejection and tint; a `[[flag_inherit]]` gives types marked `BerserkFriendly`
  `^BerserkFriendly`; `AffectsAllies=no` takes allies from the warhead's
  `ValidRelationships`. The gas's animation through the effect rows of
  `tools/import/art_sequences.toml` (D-126). Tests in `tests/tools/`.
- **AI:** the bot builds `caos` among its Yuri vehicles (`rules/ai.yaml`).

## Test maps

`berserk-gas`, with the cases above. The map gives its own drone weapon and the gassed
units its own numbers (time, reach, armour), each different from the import, so no case
depends on it; each case is shown to fail under a break of the rules.

## Open questions

1. Does the original's second gassing add to the time left, replace it or keep the
   longer? Ours keeps the longer (D-121).
2. Do the original's berserk units chase a target out of their reach? Ours chase it, as
   an attack order does.
3. Do the units a berserk unit attacks fire back at it? Ours don't if it is their own
   player's, as upstream's units never retaliate against their own side.
4. Does the original's drone fire at enemies on its own, as well as when deployed? Ours
   does both.
