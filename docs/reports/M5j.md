# M5j, part 1 — the Tesla coil's charge: report

**Branch:** `m5j-abilities`, on `m5i-speeds` · **Claude Code setting:** Opus 5.5 · **Date:** 2026-12-22

## Summary

The first part of the values that [M5](M5.md) left uncompared: how many Tesla troopers a coil needs.

- **The coil counts its chargers.** Upstream's coil took any trooper's charge as enough to work without power and to
  fire its charged bolt. The original counts the troopers that charge it. Phobos replaces that code with settings
  whose defaults keep the original's numbers. With two chargers a building stays online while its owner is short of
  power. It fires its charged weapon with three chargers, or with one while its owner's power is full. Ours now
  does the same: each trooper gives the coil one timed token, and the coil's conditions count them
  ([design](../design/tesla-charge.md), D-154).
- **A trooper charges only by aiming its charge at the coil.** Upstream also charged a coil that a trooper merely
  stood beside. That is gone.
- **Only an overpowerable building takes a charge.** A `[[removal]]` row takes the charge from a type whose
  `Overpowerable` says it has none, so the import, not a hand-written list, decides which buildings troopers may
  charge.
- **The disc's drain.** A drained coil needs two troopers to work, as one short of power does, and three to fire its
  charged bolt. D-124's coil, kept working by one, now needs two.

The rest of M5j (building crews by the game's own count, then aiming, hit effects and the abilities' numbers, each
where a primary source gives its unit) comes in later parts, each with its own PR.

## What was built

| Item | What it is | Where |
| --- | --- | --- |
| The count | `ExternalCondition@CHARGED` with `SourceCap: 1`: one token for each trooper that keeps at it | `soviet-structures.yaml` |
| Online | `tesla-online` (full power, or two charges) runs the attack and the powered overlay | `soviet-structures.yaml`, `frozen.yaml` |
| Overpowered | `overpowered` (three charges, or one at full power) picks the charged bolt | `soviet-structures.yaml` |
| No proximity charge | `shk` loses upstream's `ProximityExternalCondition` | `soviet-infantry.yaml` |
| Who may be charged | A `[[removal]]` row on `Overpowerable` | `ini_mapping.toml`, [importers](../design/importers.md) |
| Test maps | `tesla-charge` (new, 13 cases) and two cases of `disc-drain` | `mods/yr/maps/test/` |

## Verification

- **`tesla-charge`:** 13 cases read the coil's state from its conditions, and from what it does to an enemy tank
  that holds its fire. The map's own weapons give the plain and the charged bolt different damage, so each case
  tells which bolt struck, or that none did. The cases cover none, one, two and three troopers at full and at low
  power; a charge that holds while a trooper keeps at it and runs out when it stops; an ally's trooper that charges;
  one beside the coil that doesn't aim at it; an enemy's that shoots it instead; and a trooper and a coil that pass to
  a player who isn't an ally. All pass without a window and drawn.
- **`disc-drain`:** a drained coil strikes on with two troopers and not with one, and the one-trooper case asks that
  the trooper really charged it. All 21 cases pass without a window and drawn.
- **Planted mistakes, each caught by the maps:** no `SourceCap`; online at one charge; the charged bolt ignoring
  power; overpowered at two; the proximity charge kept; the two bolts swapped; the attack ignoring `tesla-online`; a
  trooper that holds its fire (the one-trooper drain case fails); an enemy trooper that never attacks (the enemy case
  fails).
- **Every test map:** all 69 scripted maps pass without a window.
- **The rules diff:** 13,482 values match and 1,159 are explained; none is unexplained ([report](fidelity.md)).
  `Overpowerable` is no longer excused as "what a type is": the import uses it.
- **Python:** 5,411 tests pass and 1 is skipped, in eight parallel parts. No Python code changed, only the mapping
  and its tests: the importer's tests check a building that sets the flag, leaves it out and clears it, and a planted
  removal of the row fails three of them. `ruff`, `ruff format`, `mypy --strict` and `luacheck` are clean.
- **C# and YAML:** `make check` and `make test` pass, with warnings as errors. No C# changed.
- **Looked at:** frames of a replay of `tesla-charge`, in the git-ignored `build/screens/m5j/`, in the game's art.
  At 0:20 one trooper charges the coil, with the enemy tank holding its fire to the left and the power plant above.
  At 1:00 three troopers stand around the coil.

## Known gaps

- **A drain and the building's own power.** The original asks for the owner's full power and for the building's own
  power (`HasPower`). No source says whether a disc's drain takes the latter. Ours reads a drain as a shortage of
  power, as D-124 does.
- **Idle troopers charge by themselves.** When a trooper's stance is to attack anything, upstream's auto-targeting
  picks an allied structure for the ally-only charge, so the trooper charges a coil in reach unasked. A bot's units
  start with that stance, and a player can pick it. No primary source says whether the original's idle troopers do, so this stays as upstream has it.
- **Other overpowerable buildings.** Ours gives only the coil a charged weapon. Any other building that the files
  let troopers charge is reported by the rules diff as an unused flag.
- **What a building's own power switch does to the charge:** ours has no switch on the coil.

## Delegation

None. LM Studio was not running on this Mac during this part (`delegate.py --list-models`: connection refused), and
the rules side reads values from Wenbo's files, which no local model may see.

## Independent review

The `code-reviewer` subagent read the change twice. The first round asked for changes:

- `luacheck` refused two lines of the new map over the length limit.
- Edge cases that the design note named had no test: an enemy's trooper, and a trooper or coil changing hands.
- The test map read the coil's conditions but never what it struck, so a swapped armament would have passed. The
  map now measures each strike.
- The original also asks for the building's own power, which the first draft didn't mention. The note and D-154 now
  say how ours reads a drain, and why.
- One trooper on a drained coil was untested; `disc-drain` has that case now.
- The import's removal was tested only for the row's presence; it now runs the import for each case of the flag.

The second round approved, with four changes, all made in `bf00fd2d`. The drained coil's one-trooper case could have
passed without any charge; it now asks that the trooper charged. The enemy's case could have passed without an
attack; it now asks that the coil was shot. The owner-change cases cover a player who isn't an ally, not mind control
itself, and the note says so. It also asked for a comment that nothing else may hurt the target tank.

**Its final summary**, verbatim:

> Round 2 answers every blocking finding. The tesla-charge map now tests what the coil actually does (which bolt
> hits, or none) instead of only its conditions. The owner-change, ally, enemy and standing-beside cases make the
> D-154 rules well covered, and the import tests now exercise the removal end to end. The two remaining risks are not
> blocking: two cases can pass without the charge or attack they describe (should-fix 1 and 2), and the
> drain-vs-`HasPower` reading is an unsourced, documented choice that a later source could overturn.

Both cases it named now fail without the charge or the attack, as the planted mistakes above show.

## Next

Part 2: building crews by the game's own count. Ares's hooks give the formula: a share of the refund divided by the
side's divisor, at least one and at most five, the divisor doubled for a captured building, with a technician or an
engineer by chance. Then aiming, hit effects and the abilities' numbers, each only where a primary source gives its
unit.
