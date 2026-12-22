# M4f — ships' repair at a naval yard

M4c left a gap that M4f closes: no ship is repaired at any naval yard. The Yuri yard takes the
order, as the other two do, but the ship never gets there (`docs/design/yuri-side.md`, M4c's
report). This note fixes the approach, the interfaces and the tests before any of it is built.

Sources: the engine's `Repairable`, `RepairableNear`, `RepairsUnits` and `Resupply`, read in its
source; the engine's RA mod, whose ships use `RepairableNear`.

## Why no ship is repaired

Upstream's ships, the dolphin and the giant squid name the naval yards in `Repairable`. A unit
ordered to be repaired that way moves onto the cell at its repair building's centre, as a vehicle
drives onto a service depot. A naval yard covers its centre cell, so the ship stops beside the yard
and waits there for good, unrepaired: upstream's ships at upstream's yards too.

## Behaviour

- **Repaired beside the yard.** Every ship (`^Ship`), the dolphin and the giant squid trade
  `Repairable` for the engine's `RepairableNear`, naming the Allied, Soviet and Yuri naval yards.
  Ordered to an allied yard while damaged, a ship moves to within four cells of the yard and waits
  there while the yard's `RepairsUnits` repairs it, step by step, at the owner's cost, until it is
  whole. Several ships can wait at one yard at once.
- **The order.** A player orders the repair as before, with the enter cursor on an allied yard. An
  undamaged ship takes no order.
- **The hover transport** is a ship (`^Ship`), so it is repaired the same way, on the water or on
  the shore within reach of the yard.
- **Scripts** order a repair through `OrderRepair(building)`, which ships keep: the property that
  gives it to `Repairable` units has a twin for `RepairableNear`.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| A damaged ship ordered to each side's yard | It waits beside the yard until whole, and its owner pays | `RepairableNear` and the yard's `RepairsUnits` | `allied-yard`, `soviet-yard`, `yuri-yard` |
| A sea creature or the hover transport | The same | Each trades `Repairable` too | `squid-repaired`, `hover-repaired` |
| Its owner can't pay | The repair waits, and goes on once the money comes | `Resupply` takes the cost of each step first | `waits-for-money` |
| The yard is destroyed, or sold, mid-repair | The repair stops; the ship stays, part repaired | The host is no longer in the world | `yard-destroyed`, `yard-sold` |
| The ship is ordered elsewhere mid-repair | The repair stops | A new order replaces the repair | `ordered-away` |
| An enemy takes the yard mid-repair | The repair stops | To the engine, a captured actor is a new target | `yard-captured` |
| The ship is whole | The order is dropped | `RepairableNear` takes only a damaged unit | `whole-ignored` |

## Alternatives

- **A dock in the yard:** make the yard's centre cell one that ships may enter, so that
  `Repairable` brings a ship into the yard, nearer to how the original draws it. Rejected for now:
  it changes three buildings' footprints, which their art and placement follow, and lets one ship at
  a time in. Whether the original docks its ships, and how many at once, is M5's to compare
  (open question 1).
- **A trait of our own:** the engine's `RepairableNear` already does what is needed.

## Interfaces

- **Rules:** `mods/yr/rules/defaults.yaml` takes `Repairable` from `^Ship`, `dlph` and `sqd` and
  gives each `RepairableNear` with the three yards.
- **`RepairableNearProperties`** (`OpenRA.Mods.YR/Scripting/RepairableNearProperties.cs`):
  `OrderRepair(building)`, sharing the player's alliance check with `RepairableProperties`.
- **Test map** `ship-repair`, with the cases above. Its rules fix every number they count on: a
  yard's repair step and its interval, a ship's strength and cost, and the money.

## Open questions

1. Does the original repair a ship in the yard's dock, one at a time, or any number beside it?
