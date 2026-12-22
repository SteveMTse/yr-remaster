# M5i — the plant's discounts, civilian sight and speeds: report

**Branch:** `m5i-speeds` · **Claude Code setting:** Opus 5.5 · **Date:** 2026-12-21

## Summary

The last of the values that [M5](M5.md) left uncompared, but for the speeds of shots and jumpjets.

- **The industrial plant's discounts.** The importer read the plant's discount for vehicles only. Soldiers, aircraft,
  buildings and walls now take their own share from the game's rules. Buildings take the combat tab's share or the
  other one, as their `BuildCat` puts them on the original's sidebar.
- **What civilian buildings see.** A civilian building whose section gives no sight sees ModEnc's default of one cell,
  not upstream's four. It matters once a garrison makes it a player's.
- **How fast units move.** `Speed` is now read as the original reads it, a share of 256 leptons a frame, from EA's Red
  Alert source and Phobos's reading of Yuri's Revenge's code. It replaces upstream's calibrated factor of 15. **At the
  default game speed, ground units and aircraft move at about two thirds of their old pace.** That is the original's
  ratio of movement to everything timed in frames: shots, builds, countdowns. The game speeds in `mod.yaml` are
  unchanged; which one is the default is Wenbo's to pick at his skirmishes, and the lobby offers every speed.

**After this merges, M7's and M8's mission plays must be run again**, since their timed goals depend on how long units
take to travel.

## What was built

| Item | What it is | Where |
| --- | --- | --- |
| Discount of each kind | A `[[cost_bonus]]` row for soldiers, aircraft, buildings of the combat tab and the other buildings, into the one multiplier every buildable type now inherits | [design](../design/discounts.md), D-152; `ini_mapping.toml`, `rules_from_ini.py` |
| The tabs | `combat_tab = true/false` limits a row to buildings whose `BuildCat` is, or isn't, `Combat`; the import records reading it | `_on_combat_tab` |
| Who is discounted | Only types a player can build; a type two rows would discount is an error | `_import_bonus` |
| Templates | `^Infantry`, `^Aircraft`, `^Building` and `^Wall` inherit the plant's multiplier; four aircraft lose a duplicate of it; `^CivBuilding` sees one cell | `mods/yr/rules/defaults.yaml` |
| Speed | `Speed` × 256 / 100 whole leptons a frame, cut below 256, four WDist each; a missile's acceleration by the same factor | D-153; `conversions.py` |
| Two test maps | The vats map now waits until cleared units have left; the tractor beam's robot case waits until the tank stands | `yuri-vats`, `tractor-beam` |

## Verification

- **The test map `plant`:** two new cases buy a conscript before and after the plant stands, at a share of the map's
  own, beside the tank's three cases. Without the plant's template on soldiers the map fails. All five cases pass,
  without a window and drawn.
- **Every test map:** all 68 pass without a window on the tree merged with `main`; `plant`, `yuri-vats` and
  `tractor-beam`, the three whose scripts changed, also pass drawn. With the derived speeds, two maps failed at first,
  and neither for a fault of the
  game. The vats map destroyed its units and counted again a second later, while the engine removes a unit only once it
  stops: a soldier still walking out of its barracks was counted in the next case. The tractor beam's robot tank needed
  more than a second to end its step. Both now wait for what they test; with the old factor they passed as before.
- **The rules diff:** 13,481 values match and 1,157 are explained, on the tree merged with `main`. Fewer values are
  compared than the discount alone would suggest: the import no longer writes a multiplier for types nobody builds, so
  those types have none to compare. None is unexplained ([report](fidelity.md)). The four discount keys are no longer
  excused, the civilian buildings' sight now matches, and the excuses for jumpjets' and shots' speeds give D-153.
- **C#:** All 1,403 tests of the mod pass; `make check` and `make test` pass, with warnings as errors.
- **Python:** 5,408 tests pass and 1 is skipped, in four parallel parts. Line coverage: `conversions.py` 100 %,
  `rules_from_ini.py` 99 %, `tools/import` and `tools/art` together 99 %. `ruff`, `mypy --strict` and `luacheck` are
  clean. Planted mistakes were each caught: types
  nobody builds discounted, no tab filter, a tab compared by case, no error for a type two rows discount, `BuildCat`
  not recorded, no cut below 256 leptons.
- **Looked at:** frames of a replay of `plant`, in the git-ignored `build/screens/m5i/`. They show the war factory and
  its power plants, the first tank at 0:32 and, at 1:20, the industrial plant beside two bought tanks, all in the
  game's art. The barracks is off camera.

## Known gaps

- `JumpjetSpeed` and a shot's `Speed`, but for a leaping unit's: no primary source gives their unit, so they stay
  hand-written (D-153).
- A missile's `Acceleration` is assumed to be in the units of `Speed`, which keeps its time to top speed as before.
- Whether several plants' discounts add up in the original. ModEnc counts it a bug of the original that a plant
  discounts without power; ours needs power, as upstream's does. Whether to copy that bug is Wenbo's call.
- Buildings' discounts are tested by the importer's tests only: a test map can't buy a building.
- **For Wenbo's skirmishes:** the default game speed, now that units move at the original's pace for each frame.

## Delegation

None. No local model was in reach of this session, and the change reads values from Wenbo's files, which no local
model may see.

## Independent review

The `code-reviewer` subagent read the change twice. The first round asked for changes; what it found that a player
would have met:

- The first draft split buildings by our sidebar's queues, and its decision said nothing public defined the
original's tabs. ModEnc's `BuildCat` page does: `Combat` is the combat tab. The import now reads it, and D-152 says
  so.
- Walls didn't inherit the plant's multiplier, so they would have kept their full price.
- Types nobody builds were treated one way by the building rows and another by the rest. Now every row passes them over.
- A type that two rows would discount was written twice, the later row winning. It is now an error.

It also found four aircraft inheriting the multiplier twice, which only the order of their lines kept loading; a test
that couldn't fail; D-153 forgetting the leap's speed, which the import does read; and words that no longer held. All
are corrected.

The second round approved, with three changes, all made. The vats map reported a case's pass before clearing its
units, so a unit that never left would have been a second verdict, which is dropped; it now reports once they are
gone. The robot tank's case now also asks that the tank stop within a cell of where it lost its control centre. Two
comments of the template still spoke of queues. It also noted that the rules diff now compares fewer values: the
discount is no longer written for types nobody builds, so their multipliers have nothing to compare.

Of its notes, two are answered here rather than changed. A type that two rows would discount is an error even when
both rows name the same share: a type belongs to one kind, and two rows claiming it means the mapping is wrong, whatever
the values. And the order of the commits stands as it is, since each passes its own checks.

**Its final summary**, verbatim:

> Every round-1 finding is fixed properly, and the `BuildCat` split is now faithful, tested and documented
> consistently. The remaining risk is in the test maps: yuri-vats' cleanup failure can never be reported because the
> case already passed, and the tractor-beam robot case got weaker. Fix both and the two stale comments before the PR.

All three were fixed in `352dda63`, and every map then passed without a window, the three changed ones drawn too.

## Next

The rest of the values that nothing compares: how a unit aims, what a hit does beside its damage, the numbers of the
abilities, crews by the game's own count and the Tesla coil's charge levels. Then Wenbo's two skirmishes, where he picks
the default game speed.
