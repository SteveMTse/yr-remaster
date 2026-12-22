# Design: blasts (`rules_from_ini.py`, `Shrapnel`)

How far a shot reaches beside what it hits, how its harm falls off, what lying down saves a soldier, and the
shrapnel that some shots throw. M5's report left all of it as values that nothing compares; upstream wrote them by
hand. This note is for D-149 and D-150 in [DECISIONS](../DECISIONS.md).

## What the original does

From ModEnc (`CellSpread`, `PercentAtMax`, `ProneDamage`, `ShrapnelWeapon`, `ShrapnelCount`):

- A warhead's `CellSpread` is its reach in cells, from the point of impact. A shot does its whole damage at that
  point and `PercentAtMax` of it at the edge, the whole if the warhead names none, and falls off evenly between.
- Without a spread, only what is hit is harmed.
- The distance is taken to where a unit stands, and in a building to its cells, not to an outline.
- A soldier who lies down takes `ProneDamage` of a hit, the whole if the warhead names none.
- A shot whose projectile names a `ShrapnelWeapon` throws `ShrapnelCount` more shots from where it hits, unless
  that is a building: one at each thing within the shrapnel's range that isn't an ally's, nearest first, and what is
  left over at cells picked at random within two cells.

## What ours did

- Upstream's `SpreadDamage` has other reaches and steps, some with ten times the damage at the centre.
- The engine measures from the outline of a unit's hit shape, a circle of 0.42 cells for a vehicle and an eighth of a
  cell for a soldier. So a blast reached that much further than its rules said, and a vehicle anywhere near the point
  of impact was at distance nothing.
- Three kinds of prone share were known to the soldiers, and upstream's weapons named them by feel.
- Prism shots had a wide blast in the shrapnel's place, which harmed friends too, and the elite Tesla weapons nothing.

## The import

`_import_spread` fills every damage warhead of a type that `spread_warheads` lists, for the weapons with a section
of their own as for the engine's, the missiles' and those of `[[general_weapon]]` rows:

| Ours | From |
| --- | --- |
| `Range` | nothing, then `CellSpread` |
| `Falloff` | 100, then `PercentAtMax` |
| `DamageCalculationType` | `ClosestTargetablePosition`: a unit's own place, or the nearest of a building's cells |

A shot without a spread harms what it hits. For it the unit's outline says what that is (`HitShape`), and it does its
whole damage up to 96 units from there: a shell that lands on the hull of a tank that has driven on a little harms it,
and one that a wall stops harms the wall, even at its end. A soldier's outline ends 143 units or more
from the next soldier, and he stands 119 or more from a building beside his cell, so neither is harmed with him.

A spread of less than 362 units, the least distance between two soldiers who share a cell, counts as none. That gives
up a small share for a soldier in the next cell, who can stand as near as 271, for a shell that harms the tank it
lands on.

`ProneDamage` becomes the damage type `Prone<N>Percent` of the same warhead, in place of the one that the
hand-written rules give. A soldier has to know a type for it to count, so `^Infantry` lists every tenth from 0 to 200,
and the conversion refuses any other share.

A homing missile of the engine's goes off when it comes within 298 units of its target (`CloseEnough`), which would
cost it a part of its damage, or have it miss a soldier. Ours flies on into the target, as the original's does. The
engine has a missile that is less than a tick's flight away end at its target (`AllowSnapping`), but goes by the
distance before that flight to tell whether it goes off. With less than its own `Speed` for `CloseEnough`, a missile
would ride along on a target that moves until its fuel is gone. With less than half of what it and its target fly in a
tick together, it could pass one that comes towards it. So `CloseEnough` is a little more than both, which costs at
most some 40 units. Missiles that harm only what they hit go by its outline, and need no change. The IFV's and the
Guardian GI's missiles lose upstream's random miss, which would cost them a part of their damage.

## Shrapnel

The warhead `Shrapnel` throws `Count` shots of `Weapon` from the point of impact:

- None if a building or a wall stands in the cell of impact, or nothing that the original looks for: a unit on the
  ground, or a tree. A shot at the bare ground throws none. A tree is a building to the engine, so the warhead's
  `Scenery` names its target type. The engine counts the cells that a building lets units onto as free, so a unit
  there throws some, as one on a low bridge does.
- Targets are the actors within the weapon's range that it may be fired at, not of the firer's player or an ally's,
  and not hit by the shot itself, which is what has the point of impact within its outline. One just outside it, whom
  the shot still harms, may be hit by a shard as well. Trees, walls and bridges are no targets, but civilian
  buildings are. They are taken by distance, and by actor id where two are as near, so every machine of a game picks
  the same.
- What is left over goes to random cells of the five by five around the impact, by the world's shared random numbers.
- A shrapnel's damage takes the modifiers of the shot that threw it.

A `[[shrapnel]]` row names a weapon of ours that throws, and one of ours that takes the values of the weapon that the
thrower's projectile names. The row fills `Count` too.

**Rejected**
- *`FireCluster`*, the engine's: it fires at cells of a fixed pattern and never looks for targets.
- *Distances from the hit shape, with every reach cut by as much*: units have shapes of several sizes, and a reach
  below a shape's size couldn't be written.
- *Distances from the centre of an actor* (`CenterPosition`): a shot at the corner of a large building would miss it.
- *Distances from a unit's place for a shot without a spread too*: a shell would miss a tank that has moved by a
  fraction of its length, and a shot that a wall stops halfway between two of its pieces would harm neither of them.
- *Writing the shares into each soldier's rules*: the same list some sixty times.

## Tests

The test map `blasts` plays each rule above: the falloff between two tanks and to a power plant's nearest cell, two
soldiers in one cell and a building beside them, the share for lying down, a missile at a tank on the move, a shot that
a wall stops, and the shrapnel's choice of targets, off a tree, off a building and a naval yard, off what the beam
kills and off its own pieces. `boomer` has the torpedoes. The import's rules, their defaults and what it refuses are in
`tests/tools/test_rules_from_ini_blasts.py` and `test_rules_from_ini_sections.py`.

No case has a missile meet a plane head-on. Tried with five of the IFV's, the same three hit with a
`CloseEnough` of 1, 100, 230 and 298, so the others were passed before it came into play.

## Left out

- The original counts half the distance for what is in the air, and shakes and wrecks the ground.
- A dog's bite and the like (`TargetDamage`), and the dolphin's sonic beam, for which ours has two warheads, keep
  upstream's reach and damage. So does what a crashing plane does, for which the original
  fires a weapon of the plane's.
- Flak keeps upstream's random miss, by which it loses a part of its harm if it spreads.
- A shell flies to where its target was. One that lands beside a vehicle on the move misses it, where upstream's
  wider blast did it some harm.
- Whether what the shot hit counts among the shrapnel's targets isn't documented. Ours leaves it out.
