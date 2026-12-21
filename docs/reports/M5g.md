# M5g — blasts and shrapnel: report

**Branch:** `m5g-uncompared-values` · **Claude Code setting:** Opus 5.5 · **Date:** 2026-12-21

## Summary

[M5](M5.md) left a list of values that nothing compares with the game's. This takes the first of it: how far a shot
reaches beside what it hits, how its harm falls off, and what lying down saves a soldier. All of it now comes from the
game's rules through the importer, where upstream had typed it. Prism beams and elite Tesla bolts throw their shrapnel.

A player meets it in three ways. Blasts reach as far as the original's, some less far than before and some further. A
shot without a blast harms only the soldier it was fired at. A prism tank no longer burns the friends beside its
target, but for the odd shard that finds no enemy and lands at random.

## What was built

| Item | What it is | Where |
| --- | --- | --- |
| Blasts | Reach, falloff and the share for lying down of every weapon with one warhead that spreads. The lightning storm's bolt takes all its numbers from the rules, its damage too | [design](../design/blasts.md), D-149; `tools/import/rules_from_ini.py` |
| Lying down | Soldiers know every tenth from nothing to twice the damage, where they knew three | `mods/yr/rules/defaults.yaml` |
| Missiles | Those with a blast fly on into their target, where they went off up to 298 units short of it. The IFV's and the Guardian GI's no longer miss at random | `mods/yr/weapons/missiles.yaml` |
| Shrapnel | A warhead of ours that throws shots at the enemies nearest to where it hits, and the rest at random cells | [design](../design/blasts.md#shrapnel), D-150; `ShrapnelWarhead.cs` |
| The demolition truck | Its bomb is one blast, where upstream's was four | `mods/yr/weapons/explosions.yaml` |

## Verification

- **The test map `blasts`:** 14 cases, each a rule of the [design](../design/blasts.md). They passed twelve times in a
  row without a window and once drawn. Planted mistakes were each caught: a missile that rides along on its target, no
  check for a building in the cell, none for the firer's allies, the farthest target first, the target counted among
  its own shrapnel's, a reach so wide that the building beside a soldier is harmed and one so narrow that a wall's end
  is missed.
- **Every test map:** the 66 maps were played without a window on these rules. All passed but `blasts`, whose two cases
  then let a stray shard land on the tank they measured. Those two cases now leave no shard to chance, and `blasts`,
  `combat` (54 duels) and `boomer` passed again, drawn as well.
- **The rules diff:** 11,120 values match and 1,159 are explained; none is unexplained ([report](fidelity.md)).
- **C#:** 1,403 tests of the mod pass; `make check` and `make test` pass, with warnings as errors.
- **Python:** 5,261 tests pass and cover 99 % of the lines of `tools/import/` and `tools/art/`, 100 % of
  `conversions.py`. `ruff`, `mypy --strict` and `luacheck` are clean.
- **Looked at:** the screen slept, so the frames come from a replay of `blasts`, whose camera stays at one corner of
  the map. They show shells bursting on the tanks there, in the game's own art; the beams and their shrapnel are out of
  view. The frames stay in the git-ignored `build/screens/m5g/`, as they show the game's art. Seeing the shrapnel is
  part of Wenbo's play-test.

## Known gaps

- The original counts half the distance for what is in the air, and shakes and wrecks the ground.
- The dolphin's sonic beam keeps upstream's numbers, since ours has two warheads for the original's one, as does what a
  crashing plane does.
- Flak keeps upstream's random miss.
- A shell flies to where its target was, so one that lands beside a vehicle on the move misses it. Upstream's wider
  blast did it some harm.
- No test pins the order in which shrapnel takes two targets that are equally near. It is by actor id.
- Whether what the beam just hit counts among its shrapnel's targets isn't documented. Ours leaves it out.
- **For Wenbo's play-test:** whether tanks still hit what drives past them often enough, and whether prism tanks feel
  right.

What nothing compares yet comes next: what promotion brings, how fast shots and jumpjets fly, the plants' other
discounts, and the sight of walls and civilian buildings.

## Delegation

None. No local model was in reach of this session, and the change is mostly the importer's core and a warhead that
runs in the simulation, which are mine to write.

## Independent review

The `code-reviewer` subagent read the change three times. The first two rounds asked for changes. What they found that
a player would have met:

- Missiles went off 298 units short of their target, and with the first remedy one would have ridden along on a tank
  that drove away until its fuel was gone.
- Shots that a wall stopped often harmed nothing, and shells missed a tank that had moved a little. That is why a shot
  without a spread is measured from the outline again.
- With that outline, the reach first chosen also harmed a building beside the soldier hit.
- Shrapnel flew off naval yards and walls, and trees soaked it up.
- A crashing plane would have lost the blast that upstream gives it.

They also found statements in the design note and the decisions that were untrue of the engine, and two cases that
failed now and then. All are corrected. The third round approved, with four sentences to correct, which are.

Two answers without a change: a shot that harms a unit just beyond the outline it hits may also send it a shard, which
the note states; and no case has a missile meet a plane head-on, since the engine's missiles climb first and the same
three of five hit at every `CloseEnough` tried.
