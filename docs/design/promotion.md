# Design: promotion (`rules_from_ini.py`)

What a unit has to destroy to be promoted, and what each rank brings it. Upstream has one template for every kind of
unit, `^GainsExperience`, with numbers of its own. This note is for D-151 in [DECISIONS](../DECISIONS.md).

## What the original does

From ModEnc (`Trainable`, `VeteranAbilities`, `EliteAbilities`, `VeteranRatio` and the other `Veteran*` keys,
`SelfHealing`) and YRpp's `VeterancyStruct`:

- A unit's experience is the cost of what it destroys, over its own cost times `VeteranRatio`. At one it is a veteran,
  at two elite.
- `VeteranAbilities` lists what the first rank brings, `EliteAbilities` what the second adds. An ability in both
  counts once.

| Ability | Key of `[General]` | What it does |
| --- | --- | --- |
| `FASTER` | `VeteranSpeed` | multiplies the speed |
| `STRONGER` | `VeteranArmor` | divides the damage taken |
| `FIREPOWER` | `VeteranCombat` | multiplies the damage done |
| `ROF` | `VeteranROF` | multiplies the time between shots |
| `SIGHT` | `VeteranSight` | multiplies the sight, up to ten cells |
| `SELF_HEAL` | `RepairRate` | gives back a point of health each time that many minutes have passed |

- `Trainable=no` keeps a unit from being promoted by what it destroys. A mission can place one with a rank all the
  same, and a spy's visit to a factory gives ranks to its units.

## The import

Every type of a `[[rank_bonus]]` row's trait takes what its two lists say, once for each rank:

- `<trait>@VETERAN` and `<trait>@ELITE` take the key's share as their `Modifier`, or 100 where the rank doesn't have
  the ability. An elite unit has what a veteran has.
- A share that would leave nothing, a speed, damage, pause between shots or sight of nought or less, is refused and
  reported, and both ranks' `Modifier` is 100. ModEnc calls the keys multipliers, but a veteran who stood still or saw
  nothing would be no better a unit, so the original can't mean that by them.
- Sight stops at ten cells: a type's modifier is the percentage of its own `Sight` that leads there, rounded down, if
  the key's would lead beyond.
- A rank that heals is the `RequiresCondition` of `ChangesHealth@ELITE`, `false` where neither does. It heals a
  point each `RepairRate` minutes, from `[General]`, at once after a hit.

`ExperienceModifier` is the type's cost times `VeteranRatio`, rounded up, and our template's ranks stand at 100 and 200
percent of it. The engine gives a killer a hundred times its victim's cost, so a rank comes with victims worth once
and twice that. What a unit destroys is worth whole credits, so rounding up promotes it where the original does. The
worths that upstream wrote by hand for two planes give way to the import's like any other.

A type with `Trainable=no` takes no experience from what it destroys (`GainsExperienceMultiplier@trainable` of 0) but
keeps its ranks for a mission or a spy to give.

`^GainsExperience` loses upstream's better aim for the elite, which the original doesn't have. The trait stays at 100,
since upstream's dog removes it and would fail to load without it. Our robot tank, which our own rules had left without
ranks by hand, has them again, and the import decides whether it gains experience.

`[[rank_bonus]]` rows name an ability, its key of `[General]`, our trait and the conversion; the one for sight names
the type's key for it too. The one `[[promotion]]` row names the ratio's key, the trait whose worth it sets, the
ability that heals and its trait, and the abilities left out without a word.

**Rejected**
- *Taking the trait `GainsExperience` from what isn't trainable*, as our `^UntrainableVehicle` did by hand: a mission
  could give such a unit no rank, and each trait and condition of the ranks would have to go with it.
- *One template for each set of abilities*: there are many sets, and a type's own values would still need the sight.

## Tests

`tests/tools/test_rules_from_ini_promotion.py` has the import's rules, defaults and reports. The test map `promotion`
plays the template: a rank at exactly its worth, elite at twice it, a type that isn't trained, an elite bonus that
doesn't add the veteran's, sight that grows with each rank by the template's conditions, and healing from the rank
that brings it. The map's rules set the multipliers' values and leave their conditions to the template. That a type
isn't trained is the map's own multiplier of nothing, so the case shows what the engine makes of it.

## Left out

- ModEnc says that healing no longer stops at half health in Red Alert 2, and leaves open whether it still only begins
  there. Ours heals whatever is hurt, since nothing in the original remembers that a unit has begun to heal.
- Upstream's dogs have no ranks at all, so the import gives them none.
- A type that costs nothing: its worth is nothing, so its first kill makes it elite, as under upstream's template.
  The import reports it and writes nothing for it.
- Whether a type with `SelfHealing=yes` heals as the original's does at every rank isn't compared yet.
- Whether what a carrier's or a submarine's planes destroy promotes the planes or what launched them isn't compared.
- A unit that turns into another type keeps the experience it had, and the other type's worth may give it another
  rank. This was so under upstream's template too.
- `SCATTER`, `EXPLODES`, `SENSORS`, `GUARD_AREA`, `CRUSHER`, `CLOAK` and the abilities that ModEnc calls void. A type
  that has one is reported.
