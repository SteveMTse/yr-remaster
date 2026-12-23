# Building crews by the original's count (M5j part 2)

## What the original does

Two primary sources, read for facts only (no code copied):

- **EA's Red Alert source** (GPL-3.0, `REDALERT/BUILDING.CPP`): `BuildingClass::How_Many_Survivors` counts a
  building's crew: its cost over a rifleman's, the divisor doubled for a captured building, at least one and at
  most five. A sold building lets its whole crew out (`Mission_Deconstruction`), and a member that can't be placed
  is deleted. A destroyed one gives each cell of its foundation one survivor by chance while the count lasts
  (`Drop_Debris`): one in three, one in two if sabotaged, one in nine if it was captured. A building destroyed by
  forced damage (damage that ignores its immunity, as a demolition charge's) gives none, and neither does one
  whose owner is out of the game. A sale lets one engineer out at most, drawing again for a member that would be a
  second; destruction has no such cap.
- **Ares's hooks** (read only; Ares has no license file) replace Yuri's Revenge's crew functions with their
  defaults: `BuildingClass_GetCrewCount` (0x451330) counts the type's refund for its owner over the owner's side's
  `SurvivorDivisor` (`[General]`'s `AlliedSurvivorDivisor`, `SovietSurvivorDivisor`, `ThirdSurvivorDivisor`),
  doubled if captured, clamped to 1..5; a house without a side has no divisor, so no crew. `TechnoClass_GetCrew`
  (0x707D20) makes each crew member a technician by a 15 % chance if the building is armed, the game's own default
  by the hook's account, always for a house without a side, and otherwise the side's crew (`AlliedCrew`,
  `SovietCrew`, `ThirdCrew`). `BuildingClass_GetCrew` (0x44EB10) first makes it an engineer by a 25 % chance if
  the building builds buildings (`Factory=BuildingType`) and was never captured. `BuildingClass_Mi_Selling_Crew`
  marks a sold building crewless once its crew is out, so a sale never lets them out twice, and
  `BuildingClass_Mi_Selling_EngineerFreeze` (0x44A5F0) shows that Yuri's Revenge's sale keeps RA1's one engineer:
  it holds a flag once an engineer is out and draws again for a member that would be another, which the hook
  bounds to ten draws. Phobos's notes say that survivors of a destroyed object come by chance.

Yuri's Revenge's own loop for a destroyed building is not public; RA1's is, and the count's shape is the same in
both. Ours takes RA1's chances per cell with Yuri's Revenge's count (D-155).

## Ours

- **`SideCrew`**, on the player actor, one for each side (`Allies`, `Soviets`, `Yuri`, as our factions' `Side`):
  the side's `Crew`, `Engineer` and `Technician`, and its `SurvivorDivisor`. The importer fills them from
  `[General]`: `[[general]]` rows for the divisors, `[[crew]]` rows for the types.
- **`BuildingCrew`**, on `^Building`, in place of upstream's `SpawnActorsOnSell` lists and `SpawnSurvivors` lists.
  `^Building` keeps upstream's two sale traits switched off (`RequiresCondition: false`), as upstream's naval
  yards remove them by name, and `crews.yaml` removes upstream's `SpawnSurvivors`:
  - the count: the type's refund (its sell value times `RefundPercent`, which the importer gives it from
    `[General]`'s `RefundPercent`, the key that also gives `Sellable` the share a sale pays) over the owner's
    side's divisor, doubled once captured, 1..5; no crew for an owner whose faction's side has no `SideCrew` or
    who doesn't play (`NonCombatant`), or who has lost;
  - sold (`INotifySold.Sold`): the whole crew, each on a random cell of the foundation that it can stand on,
    nudged off; once one member is an engineer, the rest are drawn as for a captured building, which gives the
    original's odds for a member that isn't one without its loop;
  - destroyed (`INotifyKilled`): each cell of the foundation, in the footprint's order, gives one by a one in
    `SurvivalOdds` chance (3), or `CapturedSurvivalOdds` (9) once captured, until the count is spent;
  - each member: an engineer by `EngineerChance` % unless captured (the importer gives 25 to a type that builds
    buildings, else 0), else a technician by `ArmedTechnicianChance` % (15) if the building has an armament,
    else the side's crew;
  - captured (`INotifyCapture`) is remembered for the building's life; a change of owner by script is not
    a capture.
- The `Crewed` removal row takes `BuildingCrew`; the mod's own per-building lists are gone.

All chances are drawn from `world.SharedRandom`, in the simulation, in a fixed order.

## Rejected

- **Upstream's lists with a share of the price** (`SpawnActorsOnSell`): it buys crew by their price, which the
  original never does, and scales by health, which its refund doesn't.
- **Ares's bound of ten draws for a second engineer:** at the files' chances it almost never ends a draw, and the
  original's loop has none; drawing as for a captured building gives the same result without either.
- **RA1's crewless forced damage:** ours has no damage that tells itself apart as forced; a demolition charge's or
  a script's kill lets a crew out, a known gap.
- **Sabotage odds (one in two):** ours has no sabotage that tells itself apart from damage; left out.
- **Placing a sale's crew off the foundation when none can stand on it** (a naval yard's): RA1 deletes a member
  it can't place, so ours does too, sold or destroyed.
- **A lint that every faction's side has a `SideCrew`:** a side without one is allowed, and lets nobody out, as
  Ares's house without a side has no divisor.
- **Keeping the side's types on each building:** the side, not the building, owns them in the original; one
  player trait per side keeps the importer to one place.

## Edge cases

- Captured, then sold: half as many, and never an engineer. Captured twice: still halved once, and the crew is
  the last owner's side's.
- Sold and killed in one tick, in either order: a sale removes the building only at the frame's end, and a script's
  handler or a shot can kill it first or after; the crew leave once, by whichever came first.
- Garrisoned: a garrison changes the owner without a capture, so a garrisoned building that keeps its crew lets
  the garrisoner's side's out, in full. A building the import marks uncrewed loses `BuildingCrew` by the `Crewed`
  removal; a building of ours with no section in the files keeps it, as `^Building` gives it to all.
- Mind-controlled (Yuri Prime's hold on a building): not a capture, so the crew is the controller's side's and
  counted in full; what Yuri's Revenge does there is unverified.
- Erased by a chrono legionnaire: killed out of the world (D-049), so nobody comes out.
- The owner has lost, or is a civilian or neutral player, or of a side without a `SideCrew`: no crew.
- A building without an armament never gives a technician but to a house without a side, which gets no crew.
  Whether it is armed is its type's, not whether its weapon can fire now, as Yuri's Revenge asks the object.
- The refund is the type's own, whatever cost multiplier a country or the industrial plant gives its owner; Ares
  passes the owner to the count, so Yuri's Revenge may scale it.
- A refund below the divisor still gives one; above five times it, five. A building without a value, or with a
  share of none, still gives one, as the original's bound does.
- A cell that a survivor can't stand on: that survivor is lost, sold or destroyed, as RA1 deletes one it can't
  place; a naval yard on the water lets nobody out.
- A building replaced by another (`Transforms`, a yard packed up and set down again) starts uncaptured, so a
  taken yard set down again counts its crew in full: a known gap.

## Tests

- NUnit (`BuildingCrewTest`, `SideCrewInfoTest`): the count (clamps, capture, no divisor); the crew member's
  choice for given rolls, with how many it draws; each field the rules refuse; two crews for one side.
- Importer: the divisor rows, a map's own divisor, the crew rows onto `SideCrew`, `EngineerChance` from
  `Factory`, and one refund share for `Sellable` and `BuildingCrew`.
- Test map `building-crews`: a sale's count and type per side; a captured building's half count and no engineer,
  captured once or twice; one engineer at most from a sale; a building killed just before or just after its sale
  in the same tick; a building given by script; a civilian's, a lost owner's and a crewless side's building
  giving none; a crew that can't stand on the cells; destruction by each odds, on its own cells, with engineers
  uncapped and an armed building's technician; an erased building giving none. Planted mistakes in the trait
  show that each case can fail.
