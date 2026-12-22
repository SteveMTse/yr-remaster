# M5c — weapons chosen by armor

The original never aims a weapon at an armor that its warhead can't harm. A unit with a second weapon takes that one
instead, and a unit without one refuses the target. Ours fires at whatever its weapon's target types allow, and may do
no harm at all. This brings the rule over for every unit at once, and gives the brute his second blow.

Sources: ModEnc's pages `Verses`, `Secondary` and `FireInTransport`, read on 2026-12-20; the engine's `WeaponInfo`,
`Actor`, `Target`, `AutoTarget` and `SquadManagerBotModule`, read in its source.

## What the original does

- A weapon whose warhead's `Verses` gives an armor 0 % isn't used against it: not on an order, not by force, not in
  answer to an attack and not on a unit's own accord.
- The second weapon is for what the first can't be aimed at.
- At 1 % a unit doesn't pick the target by itself, but obeys an order to attack it.
- A weapon that clears `FireInTransport` isn't fired from inside an open-topped carrier.

## Approach

- **`TargetableByArmor`**, on everything that has armor, adds a target type to those the actor has: `Armor.` and the
  name of its armor. It lets nobody aim at the actor, by itself or by force. While nothing else about the actor can be
  aimed at, it adds none: the engine's bots take an actor without a target type for one they can't attack. A lint,
  `CheckArmorTargets`, reports an actor with armor that lacks the trait.
- **The import** adds to the `InvalidTargets` of every weapon that takes its `Versus` from a warhead the armors at 0 %.
  A weapon that harms them all gets a type that no actor bears, since it may inherit a weapon that refuses some, and the
  engine reads an empty value as a missing one.
- **The engine does the rest**: it leaves out an armament whose weapon is invalid for the target when it shows the
  cursor, takes an order, looks for a target, walks into reach and fires.
- **The brute** gets `Smash` and `SmashE` beside `Punch` and `PunchE`, and fires nothing from inside a carrier.

## Alternatives

- **Checking the `Versus` when a weapon is aimed.** The engine asks `WeaponInfo.IsValidAgainst`, which knows target
  types only; asking the warheads there means an engine patch on the busiest path of the game. Rejected.
- **Target types written by hand on each unit and weapon.** They would copy the game's files into the rules, and go
  stale. Rejected.

## Edge cases

| Edge | What happens | Case |
|------|--------------|------|
| Two weapons, one of which harms the target | That one is used, and the unit walks as near as it needs | `smashes-vehicle` on the map `brute` |
| No weapon harms the target | The cursor and an order refuse it, and the unit ignores it | `refuses-armor` on the map `brute` |
| A warhead harms by its blast what the weapon isn't aimed at | It takes the blast's share, as before | none: warheads don't read this |
| An actor that nothing can aim at (aboard, lifted, under water) | It has no target type, as before | unit tests |
| An actor known only from under the fog | Its armor is remembered with its other types | the engine's `FrozenActor` |
| An actor without `Armor`, or whose armor has no type | No type is added; no weapon refuses it | unit tests |
| A map gives a unit another armor | The type follows it | the map `brute` |
| A map changes a weapon's `Versus` | It must change `InvalidTargets` too | none |

## What it leaves

- The 1 % rule: a unit's own choice of a target. The engine's priorities belong to the unit, not to its weapon; M5c's
  comparison of weapons looks at it.
- Which second and elite weapons our other types lack, and what each fires from inside a carrier: the same comparison.

## Tests

- NUnit: the trait, its types with and without armor, and beside other target types that are off; the lint.
- pytest: what the import writes, for a warhead with and without zeros, and beside refusals written by hand.
- The map `brute`; every other test map runs again, since any weapon may refuse a target now.
