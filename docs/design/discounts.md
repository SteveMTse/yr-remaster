# Design: the factory plant's other discounts, and what walls and civilian buildings see

Two of the values that [M5](../reports/M5.md) left uncompared. This note is for D-152 in
[DECISIONS](../DECISIONS.md).

## What the original does

From ModEnc (`UnitsCostBonus`, `InfantryCostBonus`, `AircraftCostBonus`, `BuildingsCostBonus`, `DefensesCostBonus`,
`BuildCat`, `Sight`, `Wall`), for Yuri's Revenge:

- A building with `FactoryPlant=yes` multiplies the cost of what its owner builds, a key for each kind: vehicles,
  infantry, aircraft, the buildings of the sidebar's combat tab (`DefensesCostBonus`) and the other buildings
  (`BuildingsCostBonus`). Each is 1.0, no discount, where it is missing.
- A building's `BuildCat=Combat` puts it on the combat tab; any other value, or none, leaves it on the main one.
- A plant goes on discounting while its owner's power is low, which ModEnc counts a bug of the original. Ours copies
  it (D-158).
- A type sees `Sight` cells into the shroud; a missing key is one cell.
- A building with `Wall=yes` turns into an overlay as it is placed, and an overlay has no sight.

## The import

- One `[[cost_bonus]]` row for each kind, into the one `ProductionCostMultiplier@industrialplant` that
  `^IndustrialPlantDiscount` gives, which every soldier, vehicle, ship, aircraft, building and wall of ours now
  inherits.
- Only types that a player can build (`Buildable`) take a discount; others are passed over and not reported.
- A row may say `combat_tab = true` or `false`: it then discounts only the buildings whose section's `BuildCat` is, or
  isn't, `Combat`, in any case. The import records that it read the key.
- A type that two rows would discount is an error, since they would write one multiplier twice.
- As before, a plant that names no discount for a kind writes nothing, every plant must name the same, and a buildable
  type of the list without the multiplier is reported.

## Sight

- `^CivBuilding` sees one cell, ModEnc's default, where upstream gave four. It matters only once a garrison makes such
  a building a player's; one whose section gives a sight takes it from the import.
- Walls keep seeing nothing, as the original's overlays do.

**Rejected**
- *Our sidebar's queues*, which the first draft used: `BuildCat` is the game's own answer, and a building that our
  sidebar puts on another tab still takes the original's discount.
- *A multiplier trait for each kind*: one prerequisite gives them all, and an actor is of one kind.
- *Writing the default sight for every section that leaves the key out*: the import writes nothing for a missing key
  anywhere (D-135); the template's default reaches every civilian building but one whose sight upstream sets by hand.

## Tests

`tests/tools/test_rules_from_ini_discounts.py` has the tabs, the kinds, types nobody builds and a type two rows would
discount. The test map `plant` buys a conscript before and after the plant is built, at a share of the map's own, and
its `low-power` case a tank once the power is gone, at the discounted price.

## Left out

- Whether several plants' discounts add up in the original; ours give one, as before.
- Buildings can't be bought by a test map's script, so their discount is tested only by the import's tests and its
  report of a discounted type without the multiplier.
