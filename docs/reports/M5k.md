# M5k — the choices Wenbo left to Claude: report

**Branch:** `m5k-four-choices`, on `main` · **Claude Code setting:** Opus 5.5 · **Date:** 2026-12-23

## Summary

On 23 December Wenbo left four open choices to Claude ("Decide yourself"). Two change the game, one changes nothing,
and one changes only how this Mac runs its test games, outside the repository.

- **The industrial plant discounts without power, as the original's does (D-158).** ModEnc counts it a bug of the
  original; we copy it, as every other number and timing follows the original. The plant's `industrialplant`
  prerequisite no longer needs power; a shortage still stops its assembly line. The test map `plant`'s `low-power`
  case now buys a tank without power at the discounted price.
- **Radiation's tint shows at every level (D-244).** D-157's tint ran from an alpha of 4 at the least radiation to
  64 at the most, placeholders that M5j-3 left to judge: at a low level the tint couldn't be told from grass. It now
  runs from 48 to 144, the new defaults of `RadiationLayerInfo`.
- **The game keeps its default speed (D-245).** Neither the game's files nor any source found ties the original's
  speed settings to frames a second, so `default`, a tick each 40 ms, stays; the lobby offers the others. Whether the
  pace feels right is for Wenbo's own games at M11's final check.
- **Test games side by side (task 95, outside the repository).** The Mac's lock, `build/parallel/lock.sh`, now lets
  one .NET build run beside up to three games without a window; a game with a window, or anything timed, still runs
  alone. Its tests pass, and the local cluster's agent and the other sessions use it. Its first side-by-side runs
  showed that the test runner, which won't start a game beside another, refused a second game without a window: the
  shared `headless.sh` now starts its games so that the runner counts only those with a window.

## What was built

| Change | Files |
|---|---|
| The plant's prerequisite without its power condition | `mods/yr/rules/soviet-structures.yaml` |
| `low-power` expects the discounted price | `mods/yr/maps/test/plant/plant.lua` |
| The plant's power rule among the original's, and its test | `docs/design/discounts.md` |
| What else said the plant needs power: its tooltip, the discount template's comment, two design notes | `mods/yr/fluent/rules.ftl`, `mods/yr/rules/defaults.yaml`, `docs/design/m3a-rules.md`, `docs/design/grinder.md` |
| The grinder map without the power plants it built for the plant | `mods/yr/maps/test/grinder/grinder.lua`, `mods/yr/maps/test/grinder/rules.yaml` |
| The tint's new defaults | `OpenRA.Mods.YR/Traits/World/RadiationLayer.cs`, `docs/design/radiation.md` |
| The tint's range check tested with both of its ends set | `OpenRA.Mods.YR.Tests/RadiationFieldTest.cs` |
| D-158, D-244, D-245; STATUS | `docs/DECISIONS.md`, `docs/STATUS.md` |

## How it was verified

- **Build and unit tests:** the mod and its tests build with no warning, and every NUnit test passes. The tint's
  check that `Brightest` is no less than `Darkest` is tested with both ends set: one below is refused, an equal one
  is taken. The case it replaces leant on `Darkest`'s default.
- **CI's own make targets** (`make check`, `make test` and both test runs) pass on the branch's tip, on an engine
  fetched and patched as `main`'s is.
- **Test maps, without a window, on the branch's tip:**
  - `plant`: all 5 cases pass. `low-power` builds its tank with no power plant left and pays exactly the price the
    `discount` case paid, which is below the full price.
  - `grinder`: all 7 cases pass without the two power plants it once built for the plant.
  - `radiation`: all 10 cases pass.
  - `plant` and `radiation` ran side by side under the new lock, which tests task 95 too.
- **Pictures:** the radiation map at seven ticks, from fresh sites to fading ones, and a scratch copy whose cells
  reach the most radiation, for the bright end. At every level the tint shows on grass, and at its most the grass
  still shows through. The same ticks with upstream's 32 and 128 show its faintest cells weaker against the grass
  (D-244). The pictures show the game's art, so they stay outside git, in `build/solo/claude/m9/tint-look/`.
- **Coverage:** no new logic. Measured on this branch's tip, the unit tests cover 97 % of the lines of
  `RadiationLayerInfo`, whose defaults changed, as M5j-3 found, and 35.2 % of `OpenRA.Mods.YR`'s, most of whose traits
  need a world, which the test maps cover.

## Delegation

Nothing was delegated: each change is a few lines, and what to write followed from the decision itself.

## Independent review

The `code-reviewer` subagent read the whole branch diff against `main`, with this report.

Round 1 asked for changes: the code was right and its test as strong as before, but text still described the old
rule. Each finding and its answer:

1. The plant's tooltip said that it needs power, and named kinds it discounts: it now names neither.
2. The discount template's comment, `docs/design/m3a-rules.md`, `docs/design/grinder.md` and the grinder's test map
   said the same. Each is reworded, and the grinder map no longer builds two power plants or takes the grinder's
   power drain away, which only served to power the plant.
3. D-158 likened our old rule to upstream's, but upstream's RA2 mod has no industrial plant: the likeness is gone.
4. D-244 and D-245 come from M11's block, as M5's is full: the sessions' shared notes now say so, and M11 goes on
   from D-246.
5. D-244 didn't weigh upstream's own 32 and 128: they were pictured at the same ticks, and D-244 says why not.
6. The changed test case leant on `Darkest`'s default: the new cases set both ends.
7. This report lacked its review and its coverage: both are here.

Round 2 checked each answer in the code and found one more thing to fix, in text: D-244 and
`docs/design/radiation.md` said that our maps can't show the original's light, but the engine's `TerrainLighting`
already draws the lamps' imported light in this mod. Both now give the true reason: a light for each site that fades
with it is a feature of its own, not a brightness to pick. Taken too: D-158 says that ModEnc is its only source, the
coverage above has its numbers, and the pictures' folder is named. Not checked by the reviewer, who makes no web
requests, nor by me: whether EA's published Red Alert code ties a game speed to frames a second. D-245 says so,
and leaves the speed as it was, which Wenbo's own games will judge.

Round 3 approved, with nothing blocking. Its wording points are taken: the coverage line says where it was measured, and
that only `RadiationLayerInfo`'s defaults changed; D-158 says why ModEnc stands here where D-156 set it aside for Ares's
code; D-245 says that EA's Red Alert code wasn't searched for the game's speeds; and the feature inventory's row for the
industrial plant no longer says that it lowers only vehicles' costs.

The reviewer's final summary:

> Round 3 found nothing blocking, and all four round-2 findings are answered in the files themselves. D-244 and the
> radiation design note now turn down a light for each radiation site on scope alone, and say correctly that the
> engine's `TerrainLighting` already lights this mod's lamps. D-158 names ModEnc as its only source, and the report
> gives coverage and names the git-ignored picture folder. The code change is small and sound. The industrial plant's
> prerequisite drops its power condition, and the `plant` map's `low-power` case now fails under the old rule. The
> tint's new defaults affect drawing only, and their range check is tested at both ends. Every commit is
> self-consistent, and no game data is tracked. What's left is wording: say where the assembly-wide coverage figure
> was measured, and square D-158's reliance on ModEnc with D-156. The reviewer did not re-run the builds, tests or
> test maps; those rest on the report and on CI.

## Known gaps

- The tint was judged on the test map's grass, the ground where it is hardest to see; other ground wasn't pictured.
- Whether EA's Red Alert code, which D-153 reads, ties its game speeds to frames a second wasn't searched; the default
  speed stays, and Wenbo's games at M11's final check judge the pace (D-245).

## Next

M9, Red Alert 2's Allied campaign, goes on: the storms that its triggers start, then crates, particle effects and
sounds.
