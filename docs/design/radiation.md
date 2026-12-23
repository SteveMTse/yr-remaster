# Design: radiation (`RadiationLayer`, `CreateRadiation`, `DamagedByRadiation`)

The radiation that some weapons leave on the ground, how it fades and whom it harms. Upstream's `TintedCellsLayer`
halves a cell's level over a fixed time and harms soldiers alone by numbers written by hand; M5's report left the
original's as values that nothing compares. This note is for D-157 in [DECISIONS](../DECISIONS.md).

## What the original does

From Phobos's rewrite of Yuri's Revenge's radiation sites (`src/Ext/RadSite/Body.cpp`, `Hooks.cpp`, and
`src/Ext/Bullet/Body.cpp`, `ApplyRadiationToCell`, GPL-3.0), which keeps the game's own formulas, and the field
comments of YRpp's `RadSiteClass.h`:

- A shot whose weapon has a `RadLevel` makes a site in the cell it hits, if that is on the map, reaching as many
  whole cells as its warhead's `CellSpread`. The site's level is `RadLevel`, held to `[Radiation] RadLevelMax`.
- A site lasts `level × RadDurationMultiple` frames, in `level duration ÷ RadLevelDelay` steps, one each
  `RadLevelDelay` frames.
- A cell at distance `d` from the site's own, within its reach `R`, has `(R − d) ÷ R` of the site's level, falling
  each step by an even share, so that it is `(R − d) ÷ R × level × steps left ÷ steps` and nothing at the end. A
  cell's radiation is that of all the sites that reach it.
- A shot that hits the cell of a site with the same reach adds to it: the site's level becomes what is left of it,
  `level × time left ÷ duration`, plus the shot's, held to `RadLevelMax`, and its time starts anew.
- Every `RadApplicationDelay` frames of the game, each unit on a cell with radiation takes `min(radiation,
  RadLevelMax) × RadLevelFactor` hit points through `RadSiteWarhead`, whose `Verses` say how much its armour takes.
  Nobody fired it: it harms every side's units, and nobody gains by a death. A unit whose type is
  `ImmuneToRadiation` takes nothing. Buildings take nothing; Phobos adds that, the original has none of it.
- A distance is the length between the cells' centres, in leptons, and the reach is the spread's whole cells.

## Ours

| Ours | From |
| --- | --- |
| `RadiationLayer` on the world: `DurationMultiple`, `LevelDelay`, `LevelMax`, `ApplicationDelay`, `LevelFactor` | `[Radiation]` `RadDurationMultiple`, `RadLevelDelay`, `RadLevelMax`, `RadApplicationDelay`, `RadLevelFactor` (a percentage) |
| `CreateRadiation` warhead: `Level`, `Spread` | the weapon's `RadLevel`, and its warhead's `CellSpread` in whole cells |
| the `RadSite` weapon, which `DamagedByRadiation` fires at the unit | `[Radiation] RadSiteWarhead`, its `Verses` (a `[[general_weapon]]` row) |
| no `DamagedByRadiation` | `ImmuneToRadiation=yes` (a `[[removal]]` row) |

The layer keeps the sites in a list, in the order they came, and each cell's sum in a dictionary that it reads by
cell alone. All of it is whole numbers: a cell's share is `(R − d) × level × steps left ÷ (R × steps)`, in 64 bits, and the
sum of a cell's shares is held in 64 bits too, as many sites may reach one cell. The distance `d` runs over the grid
of cells, 1024 to a cell, whatever the ground's height: a site on a hill reaches the cells below it as far as those
beside it. A site's time left falls every tick, so a shot between two steps adds to what is left of it to the tick,
and a site is gone once its time is up, even between steps.
`DamagedByRadiation` asks the layer for the radiation under its unit each `ApplicationDelay` ticks of the world,
and fires its weapon at the unit with the hit points as the damage modifier of a `TargetDamage` warhead of 100, so
that the engine applies `Versus`, the unit's own damage modifiers and the death type. The world actor fires it.

Soldiers, vehicles, ships and aircraft have `DamagedByRadiation`, as every unit that moves has in the original. The
warhead harms what is on the ground or water, so an aircraft takes radiation where it has landed.

The ground shows a site's cells tinted in the layer's colour, the more the higher their radiation, as upstream's
cells do: from `Darkest`, which still shows on grass, to `Brightest`, through which the ground still shows (D-244). A
cell under fog shows what the player last saw of it, and a change there shows once the player sees the cell again.

## Rejected

- Upstream's `TintedCellsLayer` with other numbers: its levels fall by half over a time of their own, where the
  original's fall evenly to nothing over a time that the level sets, and a shot adds to every cell, not to a site.
- Phobos's sums over several kinds of radiation, each held to its own most, and its harm to buildings: Yuri's
  Revenge has one kind, and harms no building.
- The original's light, which the engine's `TerrainLighting` could draw as it draws the lamps' imported light: a light
  for each site that fades with it is a feature of its own, not a brightness to pick, and the tint stands for it.

## Edge cases

- A level whose duration is shorter than one step makes no site, as its steps would be none.
- A site's cells are counted once, from where it was made; the map doesn't change under it.
- A unit in a transport, or one that has left the world, takes nothing. One that dies of radiation dies by
  `RadiationDeath`.
- A shot that hits off the map leaves nothing.
- The nuclear missile inherits its payload's radiation, which lands with the rest of its blast, 25 ticks after the
  missile does, as upstream's did.
- Two sites of different reach in one cell are two sites; a third shot adds to the one of its own reach.

## Gaps

- `GetRadLevel`, which caps what a shot adds to a site, isn't shown; ours takes what is left of the site, as
  Phobos's `Add` does.
- The original multiplies by `RadLevelFactor` as a floating point number and drops the fraction. Ours multiplies by
  the exact percentage, which gives one hit point more where the floating point product falls a hair short of a
  whole one.
- Whether a flying aircraft takes radiation isn't shown by the sources; ours spares it.
- The desolator's deployed weapon, which the original fires only while the radiation under it is below a third of
  its level, keeps upstream's timing.
- `RadLightDelay`, `RadLightFactor`, `RadTintFactor` and `RadColor` aren't read: they set how the original lights
  the ground.

## Tests

- NUnit, by hand: the layer's shares at the centre, the edge and between; the steps falling to nothing; a second shot
  adding to a site and holding it to the most; two reaches making two sites; a level too short for a step; the sum
  of two sites under a unit held to the most; the validators.
- pytest: the rows on small rules of ours.
- The test map `radiation`: a shot leaves radiation that harms a soldier standing in it and spares an immune one; it
  harms a vehicle; it harms as the map's own numbers say at the centre and less near the edge; it is gone after its
  time; a soldier in a transport takes nothing; two shots on a cell make one stronger site; a building, a unit
  immune to it and one a temporal beam holds take nothing. The harm comes from the world's actor, which gains no
  experience, so nobody does by a death to it.
