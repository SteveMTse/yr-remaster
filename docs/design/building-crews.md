# Building crews by the original's count (M5j part 2)

## What the original does

Two primary sources, read for facts only (no code copied):

- **EA's Red Alert source** (GPL-3.0, `REDALERT/BUILDING.CPP`): `BuildingClass::How_Many_Survivors` counts a
  building's crew: its cost over a rifleman's, the divisor doubled for a captured building, at least one and at
  most five. A sold building lets its whole crew out (`Mission_Deconstruction`). A destroyed one gives each cell
  of its foundation one survivor by chance while the count lasts (`Drop_Debris`): one in three, one in two if
  sabotaged, one in nine if it was captured. A building forced out of the world gives none, and neither does one
  whose owner is out of the game.
- **Ares's hooks** (read only; Ares has no license file) replace Yuri's Revenge's crew functions with their
  defaults: `BuildingClass_GetCrewCount` (0x451330) counts the type's refund for its owner over the owner's side's
  `SurvivorDivisor` (`[General]`'s `AlliedSurvivorDivisor`, `SovietSurvivorDivisor`, `ThirdSurvivorDivisor`),
  doubled if captured, clamped to 1..5; a house without a side has no divisor, so no crew. `TechnoClass_GetCrew`
  (0x707D20) makes each crew member a technician by a 15 % chance if the building is armed ("YR defaults to 15
  for armed objects"), always for a house without a side, and otherwise the side's crew (`AlliedCrew`,
  `SovietCrew`, `ThirdCrew`). `BuildingClass_GetCrew` (0x44EB10) first makes it an engineer by a 25 % chance if
  the building builds buildings (`Factory=BuildingType`) and was never captured. `BuildingClass_Mi_Selling_Crew`
  marks a sold building crewless once its crew is out, so a sale never lets them out twice. Phobos's notes say
  that survivors of a destroyed object come by chance.

Yuri's Revenge's own loop for a destroyed building is not public; RA1's is, and the count's shape is the same in
both. Ours takes RA1's chances per cell with Yuri's Revenge's count (D-155).

## Ours

- **`SideCrew`**, on the player actor, one for each side (`Allies`, `Soviets`, `Yuri`, as our factions' `Side`):
  the side's `Crew`, `Engineer` and `Technician`, and its `SurvivorDivisor`. The importer fills them from
  `[General]`: `[[general]]` rows for the divisors, `[[crew]]` rows for the types.
- **`BuildingCrew`**, on `^Building`, in place of upstream's `SpawnActorsOnSell` lists and `SpawnSurvivors` lists:
  - the count: the type's refund (its sell value times `RefundPercent`, which the importer gives it from
    `[General]`, as the original's refund) over the owner's side's divisor, doubled once captured, 1..5; no
    crew for an owner whose faction has no side or who doesn't play (`NonCombatant`), or who has lost;
  - sold (`INotifySold.Sold`): the whole crew, on random cells of the foundation, each nudged off;
  - destroyed (`INotifyKilled`): each cell of the foundation, in the footprint's order, gives one by a one in
    `SurvivalOdds` chance (3), or `CapturedSurvivalOdds` (9) once captured, until the count is spent;
  - each member: an engineer by `EngineerChance` % unless captured (the importer gives 25 to a type that builds
    buildings, else 0), else a technician by `ArmedTechnicianChance` % (15) if the building has an armament,
    else the side's crew;
  - captured (`INotifyCapture`) is remembered for the building's life; a change of owner by script is not
    a capture.
- The `Crewed` removal row takes `BuildingCrew`; the mod's per-building lists are gone.

All chances are drawn from `world.SharedRandom`, in the simulation, in a fixed order.

## Rejected

- **Upstream's lists with a share of the price** (`SpawnActorsOnSell`): it buys crew by their price, which the
  original never does, and scales by health, which its refund doesn't.
- **RA1's single engineer per sale:** no source shows Yuri's Revenge doing it.
- **Sabotage odds (one in two):** ours has no sabotage that tells itself apart from damage; left out.
- **Keeping the side's types on each building:** the side, not the building, owns them in the original; one
  player trait per side keeps the importer to one place.

## Edge cases

- Captured, then sold: half as many, and never an engineer. Captured twice: still once.
- Sold: the crew leave once; the building is gone before it could be killed.
- The owner has lost, or is a civilian or neutral player: no crew.
- A building without an armament never gives a technician but to a house without a side, which gets no crew.
- A refund below the divisor still gives one; above five times it, five.
- A cell that a survivor can't stand on: it still appears and isn't nudged, as upstream's survivors.

## Tests

- NUnit: the count (clamps, capture, no divisor) and the crew member's choice for given rolls.
- Importer: the divisor rows, the crew rows onto `SideCrew`, `EngineerChance` from `Factory`.
- Test map `building-crews`: a sale's count and type per side; a captured building's half count and no
  engineer; a civilian's building giving none; destruction giving at most the count, on its own cells.
