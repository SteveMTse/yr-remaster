# M11l — the China side

A friend who play-tests the remaster asked for China, stronger than Russia. Wenbo chose a full fourth side (26 Dec):
its own buildings and units across the whole build list, each a reworked existing one, since no new art is drawn.
This note fixes the approach, the interfaces and the tests before any of it is built. The work comes in two parts:
M11l gives the side its country, its buildings and its units, as playable as the Soviet side and in the AI's hands;
M11m makes it China's own, with its units, its side's bonus and a test that it beats Russia.

Sources: the Yuri side (`yuri-side.md`), which M4c added the same way, and the mod's rules. China is no side of the
original, so his files have no type, name or number of its own: each China type inherits a Soviet type and takes its
numbers, art and sounds from his files through that type. Where China differs, it differs by a percentage of the
Soviet number (multiplier traits), never by a number typed here.

## The side and its country

- `Faction@china`: internal name `china`, side `China`, with a name and a description of ours in `rules.ftl` (English)
  and `zh/rules.ftl` (中国). It joins `Random`'s members, and no random entry of its own, as the Yuri side's one
  country does. A flag of its own, drawn by `tools/import/ui_art.py` beside the Yuri side's: the red field and five
  yellow stars of China's national flag, drawn from geometry, not copied from any file.
- `Player` grants `player.china`, and `SideCrew@china` gives China's buildings the Soviet crew (conscripts, the Soviet
  engineer, the technician) as China's own twins of them.
- The China yard grants `structures.china`, which every China building asks for, as `structures.soviets` works for
  the Soviet side.
- The sidebar, radar and every collection of chrome: the Soviet side's, by the metric `FactionSuffix-china: soviets`;
  the Yuri side needed twins only because its radar has art of its own.
- Sounds: the announcer and the engineers speak as the Soviet side's, by `china` entries in the prefix lists.
- Every list of Soviet countries in the rules (the crews that a sold building lets out, the crates' base builder, the
  starting units, the tech buildings' spawns) gains `china` where the Soviet side's countries stand, in yr's own files
  where upstream's ra2 files have the lists.

## Buildings and units: twins

Each Soviet building and unit that the Soviet side builds gets a China twin: an actor that `Inherits` it, shows its
art (`RenderSprites: Image:` the Soviet type's), keeps its name, and asks for China's buildings where the Soviet
type asks for Soviet ones. The twins are named `cn` and the Soviet type's name, a building's without its `na`
(`nacnst` → `cncnst`, `tesla` → `cntesla`, `htnk` → `cnhtnk`), so a reader finds the pair at once. Each China
building grants its own name and every generic name its Soviet type grants (`barracks`, `refinery`, `power`,
`radar`, `repairpad`, and the barracks' `barracks.soviet-kind`), so that neutral and tech types work for China as
for any side; it never grants a Soviet building's own name, so the Soviet units stay out of China's sidebar and
China's out of the Soviet side's.

- A captured China building builds what asks for nothing more than it, as captured Soviet ones do (D-219); China's
  infantry that ask for `~player.china` stay China's.
- The MCV and the yard turn into each other by the Soviet pair's `Transforms`, retargeted to the twins.
- The naval yard, the defences and the superweapons are twins as well, with the Soviet powers' own timers and
  announcements.
- The twins live in `rules/china-structures.yaml`, `rules/china-infantry.yaml`, `rules/china-vehicles.yaml` and
  `rules/china-naval.yaml`, each beside its Soviet file.

## China's own (M11m)

Five of China's twins are units of its own, with names of ours in both languages, and one bonus covers the side.
Each is a multiplier on the Soviet number it twins, or a mechanic of the original's, never a number typed here:

| China's | Twin of | What differs | How |
| --- | --- | --- | --- |
| Qilin tank (麒麟坦克) | the Soviet heavy tank | its shots do 115 % | `FirepowerMultiplier@qilin` |
| Fortress tank (堡垒坦克) | the Soviet super-heavy tank | mends itself as an elite unit does, from the day it is built | `ChangesHealth@fortress`, whose pace the importer reads from the elite mending's key; the tank drops the elite mending itself, so promotion adds no second one |
| Militia (民兵) | the conscript | costs 80 % | `ProductionCostMultiplier@militia` |
| Thunder launcher (雷霆火箭车) | the Soviet rocket launcher | reaches 120 % as far | `RangeMultiplier@thunder` |
| Great Wall (长城) | the Soviet wall | takes half the damage | `DamageMultiplier@greatwall` |
| The side's bonus (铜墙铁壁) | every China building and unit | takes 90 % of the damage | `DamageMultiplier@china` in the template `^ChinaSide`, which every twin inherits beside its Soviet type |

The bonus goes with China's types, not with a China player: a captured China building keeps it and a China player's
captured Allied units don't get it, as a unit's armour goes with the unit. A sale's refund and a crew still count the
militia's full price, as the industrial plant's discount leaves them.

The test map `china-units` sets each of China's types against its Soviet type, in the same place and tick, and
compares what the multiplier changes: the cash a militia costs, the first hit of each tank, what each power plant
and wall takes, what each super-heavy tank mends in a minute (a new Fortress tank as much as an elite Soviet one,
an elite Fortress tank no more than a new one), and how far each launcher reaches (a Lua property of ours,
`MaxRange`, since the engine's scripting has none). The balance test `china-vs-russia` has a China bot and a
Russian bot play to the end on the map `china-bot` uses, five times, each from a corner drawn from the run's seed;
China must win at least four (`run_test_map.py --runs 5 --min-passed 4 --timeout 3900`; the full suite leaves it
out). A control with China's differences taken away won three of five, which a bar of "most" would have passed.
Five runs measure only roughly: the bar fails a China no stronger than Russia most of the time, not always, and can
fail a stronger one on bad luck, so a doubtful verdict means playing it again. The numbers above are where it
starts; the test decides whether they stand.

## The AI

The bot modules' lists gain each twin beside its Soviet type, with the same share, so that an AI plays China as it
plays the Soviet side.

## Rejected

- **China as a Soviet country** (a country bonus on the Soviet side): Wenbo chose a side of its own.
- **Numbers of our own** for China's types: the hard rule keeps every number from his files; multipliers keep it.
- **Copying another game's China**: its units, names and look stay out; ours are reworked Soviet types with names of
  our own.
- **Twins written by a generator**: the mod's rules are hand-written YAML; a pytest checks the twins instead.

## Tests

- pytest `test_china_twins.py`: every buildable Soviet type has its twin, which inherits it, shows its art, asks for
  no Soviet building and the China yard's `structures.china` where its type asks for `structures.soviets`; every list
  of the Soviet countries names `china` (or China has a trait of its own beside it); every list that names a Soviet
  type names its twin (repairers, the IFV's passengers, the AI's lists); a twin creates China's types; the test maps'
  tables of twins are the rules' own.
- pytest of the importer: China's crew follows the Soviet crew settings and divisor, and China's paradrop is the
  Soviet one in China's twins.
- Test map `china-base`: a China player deploys its MCV; its yard offers China's power plant; its whole base offers
  every China twin and no Soviet type; a sold building lets out China's soldiers; a Soviet player handed China's
  barracks and war factory builds what they alone allow and nothing of China's country.
- Test map `china-bot`: an AI playing China against a Soviet AI builds a base and an army of China's types alone.
- Test map `yuri-infantry`, case `dog-from-china-barracks`: a Yuri player who takes China's barracks trains the
  Soviet kind of dog, which the Yuri barracks alone never trains.
- M11m: `china-units` (each of China's own differs from its Soviet type as the table says) and `china-vs-russia`.

## Known limits

- China speaks, looks and sounds like the Soviet side, apart from its flag and the names of its own units.
- No campaign has China; it plays skirmish and multiplayer.
- A build limit counts by name: a player who holds a captured Soviet building of a limited kind and China's twin of it
  may have one of each, as the engine counts each type by itself.
- A mission's map that names another Soviet crew gives China that Soviet type, not a twin of it; no campaign has
  China.
- An install made before China needs the import run again (`make import`) for China's flag in the lobby.
