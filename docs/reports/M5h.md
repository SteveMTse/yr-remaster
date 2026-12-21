# M5h — promotion: report

**Branch:** `m5h-promotion` · **Claude Code setting:** Opus 5.5 · **Date:** 2026-12-21

## Summary

The second of the values that [M5](M5.md) left uncompared: promotion. Upstream gave every unit one template: ranks at
five and ten times its cost, the same bonuses for all, an elite unit's better aim and no extra sight. Now the importer
reads all of it from the game's rules for each type. That covers what a unit has to destroy for a rank, which bonuses
each rank brings and how large they are, which rank heals and how fast, and whether the type is trained at all.

A player meets it in four ways. Units are promoted after as many kills as in the original. A veteran or elite unit
gains what its type gains there, sight among it, and not upstream's guess. Elite units aim no better than before. A
type that the original doesn't train gains no rank by fighting, but keeps one that a mission gives it.

## What was built

| Item | What it is | Where |
| --- | --- | --- |
| The ranks' worth | `Cost` × `VeteranRatio`, rounded up → `ExperienceModifier`; the ranks stand at once and twice it | [design](../design/promotion.md), D-151; `tools/import/rules_from_ini.py` |
| The ranks' bonuses | Each rank's speed, armour, firepower, reload and sight from `VeteranAbilities`, `EliteAbilities` and `[General]`, sight capped at ten cells; elite adds the veteran's | `[[rank_bonus]]` rows of `ini_mapping.toml` |
| Healing | The rank that `SELF_HEAL` names heals a point each `RepairRate` minutes | `[[promotion]]`, `[[general]]` |
| Trained or not | `Trainable=no` → no experience gained; ranks given by missions stay | `GainsExperienceMultiplier@trainable` |
| The template | Ranks at 100 and 200, sight multipliers, upstream's elite aim at nothing; the robot tank back on `^Vehicle`; the dogs keep having no ranks | `mods/yr/rules/defaults.yaml` |

## Verification

- **The test map `promotion`:** 6 cases: a rank at exactly its worth and not one short of it, elite at twice it, a type
  that isn't trained, an elite bonus that doesn't add the veteran's, sight that grows with each rank, and healing from
  the rank that brings it. Planted mistakes in the template were each caught: upstream's thresholds, a veteran bonus
  to firepower or to sight that adds to the elite's, an elite sight bonus that never comes; without the multiplier for
  training the map won't load. The map's rules set only the multipliers' values, so the conditions tested are the template's.
- **Every test map:** the 67 maps passed without a window on these rules, and `promotion` passed drawn as well. The
  last commit only writes 100 where the template already has it, which leaves every rule the maps load as it was.
- **The rules diff:** 12,968 values match and 1,195 are explained; none is unexplained ([report](fidelity.md)). The
  sight bonus that the import refuses is among the explained.
- **C#:** 1,403 tests of the mod pass; `make check` and `make test` pass, with warnings as errors.
- **Python:** 5,309 tests pass and cover 99 % of the lines of `tools/import/` and `tools/art/`, 100 % of
  `conversions.py`. `ruff`, `mypy --strict` and `luacheck` are clean. Planted mistakes in the import were each caught:
  an elite without the veteran's abilities, healing from the wrong rank, no sight cap or the wrong one, abilities left
  out that should be reported, a rank without the ability given its bonus, "none" taken for an ability, a worth
  rounded the wrong way, and a refused share that leaves upstream's bonus.
- **Looked at:** frames from a replay of `promotion`, in the git-ignored `build/screens/m5h/`. They show the riflemen
  in the game's art, and the shroud the map keeps so that sight can be measured. The replay's camera stays in one lane,
  so neither the ranks' marks nor the growing sight are in view; the case measures the sight instead.

## Known gaps

- Whether a type with `SelfHealing=yes` heals as the original's does at each rank isn't compared.
- The abilities that nothing of ours does yet (scatter, exploding, sensors and the like) are left out, and the import
  reports any it doesn't know.
- A type that costs nothing is elite after its first kill, as under upstream's template: the engine counts its worth
  as nothing. The import reports each such type and leaves it be; a player builds none of them.
- **For Wenbo's play-test:** whether promotion comes as often as he remembers.

What nothing compares yet comes next: how fast shots and jumpjets fly, the plants' other discounts, and the sight of
walls and civilian buildings.

## Delegation

None. No local model was in reach of this session, and the change is the importer's core and a template whose values
come from Wenbo's files, which no local model may see.

## Independent review

The `code-reviewer` subagent read the change twice. The first round asked for changes; what it found that a player
would have met:

- The import read the game's share of sight for a promoted unit as a multiplier of nothing, which would have blinded
  every unit whose ranks bring sight. A share that leaves nothing is now refused, and the rank brings no change by it.
  The same now holds for speed, firepower and reload.
- The worth of a rank was rounded half up, which could promote a unit a credit early. It is rounded up.

It also found untrue words in the note, the map and a comment, and a map that didn't test the template's sight at
all. All are corrected, and the map has a sight case. One finding was its own misreading, which it withdrew: upstream's
dog does remove the elite's aim, so our template keeps that trait at 100.

The second round approved, with one change: a refused share left upstream's placeholder bonus for four of the five
abilities, not the 100 that the note promised. The import now writes 100 itself, and the test asks for it.
