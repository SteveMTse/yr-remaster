# The original's mechanics (M11i)

Wenbo's word of 25 December asks for every feature of the original. The audit for M11i found mechanics that the
engine and upstream's mod leave out or do another way. This note covers them in the order they are built: the lobby,
low power and promotion sounds first; spies and skirmish crates next; ore growth and high bridges last. Where the
original's behaviour comes from public references (ModEnc, whose pages describe the game's rules keys) rather than
from Wenbo's files, the note says so, and the numbers still come from his files through the importer.

## The lobby (D-409)

- **Random deals the Yuri side.** The original's Random picks among every country, Yuri's among them. `Faction@random`
  in `mods/yr/rules/world.yaml` lists the countries directly instead of upstream's two random sides, so each country
  is equally likely, as in the original. The lint pass `CheckRandomFactions` fails the rules when a country that the
  lobby offers is one no random choice can deal, so a country added later can't be forgotten.
- **No fog of war.** The original's skirmish has the shroud but no fog: a cell once seen stays seen. The player's
  `Shroud` has the fog checkbox off by default; a player may still turn it on.
- **Superweapons.** The original's lobby can forbid superweapons. `LobbyPrerequisiteCheckbox@SUPERWEAPONS` grants
  `global-superweapons`, which every superweapon building now also requires. It is ticked by default, as in the
  original.

The rest of the original's options (credits, starting units, tech level, short game, build off an ally, redeployable
construction yards, crates, game speed) the lobby already has.

Rejected: a weighted random that picks a side first and then a country, as upstream does; the original weighs
countries, not sides.

## Low power (D-411)

ModEnc describes the original's rule: with too little power, building slows by the shortage times
`LowPowerPenaltyModifier`, and the pace stays between `MinLowPowerProductionSpeed` and
`MaxLowPowerProductionSpeed`. With `provided` and `drained` power, in whole percentages:

    share = provided * 100 / drained              (0 when nothing is provided)
    speed = clamp(100 - (100 - share) * penalty / 100, minimum, maximum)

and the build time is multiplied by `100 * 100 / speed` percent. Enough power keeps the normal pace.

The engine's queues slow by a flat `LowPowerModifier` each, the same at any shortage. Engine patch 0139 lets a
player trait answer that modifier instead (`IProductionLowPowerModifier`); the queues, their items and the
production tooltip ask the queue's `LowPowerModifier`, which asks the trait when the player has one. The player trait
`LowPowerProduction` holds the three numbers, which the importer writes from `[General]`. Everything is integer
arithmetic, so the simulation stays deterministic.

Rejected: setting each queue's flat modifier from the rule at the import (it can't follow the shortage); a trait
that rewrites every queue's modifier as power changes (the queues' info is shared and read-only); a modifier on each
build time from the mod side (the engine reads its own modifier in three places and offers no hook).

ModEnc doesn't say which bound wins if a map gives a minimum above the maximum; the trait refuses such rules at load.

## Promotion sounds (D-410)

The original plays a sound of its own when a unit becomes a veteran and another when it becomes elite
(`UpgradeVeteranSound`, `UpgradeEliteSound` in `[AudioVisual]`), heard by the unit's owner. Upstream plays one
level-up sound for every rank. `RankSound`, a conditional trait on `^GainsExperience`, plays its sounds to the owner
when its rank's condition is granted; the importer writes each rank's sound. The engine's `LevelUpNotification` is
cleared so that a promotion isn't heard twice. A unit that is made with a rank already (a veteran factory's) stays
silent: its condition is granted before it is in the world, and nothing was promoted.

## Interfaces

- `IProductionLowPowerModifier.LowPowerModifier(ProductionQueueInfo)` (engine patch 0139), implemented by
  `LowPowerProduction`, whose static `Speed` is the rule above.
- `RankSound` (conditional trait, `Sounds`).
- `CheckRandomFactions` (lint pass, static `Check` for its unit tests).
- Lua: `Player.Sees(cell)`, beside `Player.HasExplored(cell)`, for test maps that tell fog from shroud.

## Tests

- NUnit: `LowPowerProductionTest` (the rule's shortage, penalty, bounds, rounding and no power at all) and
  `CheckRandomFactionsTest` (nested randoms, cycles, unselectable factions).
- pytest: the importer's rows for low power and the two rank sounds.
- Test map `skirmish-rules`: the fog stays off once a unit has gone, the superweapons checkbox is ticked, and three
  players short of power build at the rule's pace, at the floor and at the ceiling. A run with fog on fails its fog
  case.
- The promotion sound has no map check: a test map can't hear. The lint checks that every actor with the trait
  has the rank conditions it waits for.
