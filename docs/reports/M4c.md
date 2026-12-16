# M4c — the Yuri side, part c (the side itself): report

**Branches:** `m4c-1-yuri-chrome` (part 1, on `main`) and `m4c-yuri-side` (part 2, on part
1), two stacked PRs · **Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-16

## Summary

M4c is the third of M4's seven parts, as M3c's report planned them: the Yuri side itself, the
thirteen rows of FEATURES.md that need no mechanic of their own, designed in
`docs/design/yuri-side.md`. A player can now pick the Yuri country in the lobby, start with the
side's MCV and unfold it into the side's construction yard, whose sidebar shows the side's
buildings. Each of them needs power, though, directly or through the buildings it asks for, and
none gives power until M4d's bio reactor. Until then a Yuri player builds past the yard only
with another side's power plant, taken by an engineer; the test maps lend the side one. M4c
adds:

- **the country and the side:** the `yuri` country, the `player.yuri` grant, its starting units
  for each class the lobby offers, and the sidebar, radar insignia and lobby flag, of which a
  new import step, `tools/import/ui_art.py`, makes the insignia and the flag from Wenbo's art;
- **six buildings and four units of the side's own,** each inheriting its Soviet or Allied
  counterpart and overriding only what is the side's (D-083): the construction yard, barracks,
  war factory, naval yard, tech centre and wall; the MCV, the engineer, the light tank with a
  gun of its own and the hover transport on the hover locomotor;
- **Yuri and Yuri Prime** move from upstream's Soviet side to the Yuri barracks;
- **what M4a and M4b built only for test maps becomes buildable:** the psychic tower, the
  psychic dominator (one at a time, where the lobby allows superweapons), the Mastermind, the
  grinder, the slave miner and its deployed refinery, each with its icon and a description in
  our own words;
- **the AI's lists** name the side's types, so that, once the side has power, a bot that plays
  the side will build all of them but the dominator, which the bot couldn't fire yet (M5 tunes
  the bot, as D-072 and the design note say);
- **the announcer and the engineers speak to a Yuri player,** with upstream's sounds until M5
  maps the original's, and **the naval yard takes ships' repair orders** as the other two
  sides' naval yards do;
- every Yuri type's prerequisites are written by hand after upstream's pattern and checked
  privately against Wenbo's rules before commit (D-080); the committed text doesn't say what
  his rules ask for.

The code of ours:

- `CheckStartingUnits`, a rules lint that finds a faction a player may pick without starting
  units for some class: the Yuri country had none, and a skirmish with a Yuri player crashed as
  it started;
- `IsBuildingReady` and `PlaceBuilding`, two scripting calls of a player, through which a test
  map places what a queue has built with the checks a player's click makes: the engine's
  scripting can only create a building outright, past every check of where it may stand. Each
  takes the queue that the engine's handling of the order takes, so a call refuses where the
  engine would drop the order;
- `TestMap.CheckRefused`, the check that a queue refuses a type, shared by the maps that need
  it;
- an importer row by which a building whose section clears `BaseNormal` gives no build area,
  for every side's buildings;
- placeholder images for the art step's two outputs, which `make` now requires, so that a
  machine without the game's files, CI among them, still builds and loads the mod.

Three new self-checking maps play 40 cases: `yuri-base` 18, for the country, the MCV both ways,
each building as a player builds and places it, and a building that loses its prerequisite as
it waits; `yuri-units` 14, for each unit trained, the slave miner's grant, the engineer's
capture and the hover transport over water and at the naval yard; and `yuri-only` 8, for the
side's types refused to the other two sides, the captured barracks of each side and a captured
Yuri war factory and tech centre. Each case was shown to fail when what it checks is broken:
60 breaks of the rules and one of the code, all caught.

**Size.** M4c changed 5,107 lines of code and tests against `main`: 1.70 times the 3,000 or
fewer that M3c's plan gave each part of M4, calling this one small, and under the double at
which CLAUDE.md asks me to stop and ask. It also changed 527 lines of docs before this report's
commit. It goes up as two stacked PRs, each under the cap: part 1, the design note, the
importer row, the art step and the chrome, 2,384 lines of code (and 357 of docs); part 2, the
rules, the lint, the scripting calls, the AI's lists and the three maps, 2,735 (and 250 of
docs). The parts add up to more than the whole, since part 2 changes some of part 1's lines. By
kind: Python tests 1,236, YAML 1,232, Lua 1,159, Python 865, TOML 265, C# 163, C# tests 130,
Fluent 49 and the Makefile 8.

## Acceptance

PLAN.md checks M4's acceptance at the end of M4g, and M3c's report gives each part its rows of
FEATURES.md, thirteen for M4c. Each criterion stands like this:

| Criterion | M4c |
|-----------|-----|
| Every Yuri row of FEATURES.md ✅ with a test map | M4c's thirteen rows have their test maps: ten are done, and three partial: Yuri Prime's own art waits for the infantry import to read its layout, the tech centre's stolen technology for M5 and ships' repair at the naval yard for M4f. The side's other rows come with M4d to M4g |
| `make check` and `make test` pass | ✅ at the last commit, with the real import and with the placeholder import that CI uses ("Verification") |
| A skirmish of Yuri against Allied and against Soviet, AIs on all sides, runs thirty minutes without exceptions | at M4g: the side has no power plant or basic infantry until M4d and no radar until M4e, and joins Random only once it can play a whole game (D-081) |
| Screenshots of each superweapon and of mind control at work | M4c adds neither; its own frames are in "Screenshots" |

## What was built

### The side

- **The country** (`mods/yr/rules/world.yaml`): `Faction@yuri`, side `Yuri`, its name from the
  imported string table and its description in our words. It is in the lobby from M4c on, so
  that the side can be tried as it grows, but joins `Random`'s members only in M4's last part,
  once the side can play a whole game (D-081). `Player` grants `player.yuri` to it, beside the
  other sides' grants, and the base crate gives the side's MCV to a Yuri player who has no
  base.
- **Starting units:** the MCV in each of the lobby's four classes, with the light tank and the
  engineer where the other sides give their tanks and engineers, until the side's infantry
  joins the classes in M4d; the light class, in which the other sides give only infantry, has
  the MCV alone until then. A game throws when a player's faction has no group for the lobby's
  class; the lint `CheckStartingUnits` now catches that before a game does, matching groups to
  factions the way the game does, for every faction a player may pick.
- **The chrome** (`mods/yr/chrome.yaml`): each of upstream's 137 Soviet collections gets a
  `-yuri` twin that inherits it, so the Yuri sidebar is the Soviet one, but for the radar
  insignia; the suffix is the country's internal name, which the engine uses when no
  `FactionSuffix` metric names another. A test checks that the twins match upstream's Soviet
  collections one for one, and that the regions fit the images.
- **The art step** (`tools/import/ui_art.py`, listed in `ui_art.toml`): it extracts the
  original's files through the engine utility, turns the radar sprite's frame into PNG with the
  utility's `--png`, and writes into `mods/yr/uibits/imported/` upstream's flags image with the
  listed flags in a row below it, and each listed insignia cut to the radar's shape and scaled
  to its size. It reads PCX and PNG and writes PNG with code of its own, since no image library
  is installed, and stages the extracted files in a folder of its own under `generated/`, which
  it removes when it is done, so that a step cut short leaves them where git ignores them. The
  Yuri flag keeps the original's layout, which reads the other way round from upstream's flags
  (D-082, a visual choice for Wenbo below). The first time a game ran with a Yuri player, it
  crashed as the sidebar drew the insignia: both renderers, the engine's OpenGL and our Metal,
  refuse a chrome image whose sides aren't powers of two. The step pads each image it writes
  with transparency at the right and bottom, so the regions stay where they would be. The flags
  image stands in for upstream's for every country, so a checkout without it would stop the
  lobby at the first flag it draws: `make` requires both images, and
  `run_imports.py --placeholders` writes them, of their size and layout and transparent where
  the art would be, on a machine without the game's files. **After merging, run
  `make import`.**
- **Sounds:** the engine plays the announcer and the engineers' voices under a prefix for the
  player's country, and upstream's sounds name only its nine countries, so a Yuri player heard
  neither. A Yuri player now hears the Soviet announcer, and an engineer speaks for a Yuri
  player as it does for a player of any other country, until M5 maps the original's sounds; a
  test checks that every set played by country names every country.

### The buildings and units

Each inherits its counterpart (D-083), as M3's `sengineer` inherits `engineer`, and overrides
only what is the side's own: its prerequisites and grants, what its yard and MCV turn into, its
art, and its name and numbers, which the importers give. It drops what belongs to the
counterpart's side, the Soviet countries' grants and the Soviet survivors.

| Type | Inherits | What is its own |
|------|----------|-----------------|
| `yacnst` | `nacnst` | grants `structures.yuri`, packs up into `pcv`; its crane plays the generic file on every tileset, since the snow one numbers its frames otherwise |
| `pcv` | `smcv` | unfolds into `yacnst` |
| `yabrck` | `nahand` | keeps only those of the Soviet barracks' exits that lie outside any foundation, before its first row or column, since the importer gives it a foundation of its own |
| `gafwll` | `nawall` | the side's wall, placed in lines |
| `yaweap` | `naweap` | its doors, roof, bib and lights mapped from the same kinds of art as the Soviet factory's |
| `yayard` | `nayard` | an animation of its own while it builds, in place of the Soviet yard's lights; ships take orders to be repaired there, as at the other two |
| `yatech` | `natech` | the force shield as the Soviet lab's; a spy who enters it gives `yuri.tech.infiltrated`, a proxy of its own |
| `yengineer` | `engineer` | buildable by the Yuri side alone, whatever barracks its player captures; an icon of its own |
| `ltnk` | `htnk` | a gun of its own, `ATGUN` and its veteran's `ATGUNE`, and its own icon over upstream's model |
| `yhvr` | `lcrf` | the hover locomotor, so that it crushes infantry in its way as the robot tank does |

Yuri trains at the Yuri barracks and Yuri Prime is the Yuri side's, rather than the Soviet
side's prize for stolen technology. The psychic sensor now grants its own name, which the
side's types ask for; upstream's grants none. The psychic tower, the dominator, the Mastermind,
the grinder, the slave miner and its deployed refinery become buildable; the miner grants
`refinery` in both its forms, and the grinder and the factory their own names.

### The AI

Each list of `ai.yaml` repeats all of upstream's entries and adds the Yuri types: the yard
among the construction yards, the barracks, factory and naval yard among the production
buildings, the psychic tower among the defences, limits and fractions for the side's buildings,
the MCV among the MCVs and excluded from squads, and the light tank, the Mastermind and Yuri
Prime among the units to build. A test checks that each list holds upstream's whole, in order,
with no type twice. The bot builds no psychic dominator: it fires none of the side's powers
until M5 tunes it for each side, and a superweapon it never fires would only cost it money and
power. The dominator will join the bot's lists in M5, with the decision to fire it, as
upstream's bot builds of the superweapons only the nuke, which it fires.

## Verification

**The maps.** Each case checks one row's behaviour or one edge case of the design note, and
was shown to fail when what it checks is broken:

- `yuri-base` (18 cases): the country and its prerequisites; the MCV unfolding into the yard,
  which gives the side's structures, and packing up again; the yard killed as it unfolds,
  leaving neither an MCV nor a yard, and as it packs up, leaving no MCV; each building built
  and placed beside the base as a player places it, through `PlaceBuilding`: the refinery and
  barracks with their grants, the factory, the grinder, the tech centre, the naval yard refused
  on land and placed on water, the psychic tower, two walls five cells apart that join with
  four between, and the dominator; and a building of the map's rules whose prerequisite goes
  while it waits done, which `PlaceBuilding` refuses and places on the same cell once the
  prerequisite is back;
- `yuri-units` (14): each unit trained at its own building; the slave miner giving its player
  `refinery` before the miner deploys; the Yuri engineer taking an enemy's power plant; the
  hover transport driven from shore to shore over water with two engineers aboard; another
  killed on water with two aboard, who go down with it; and the first, told to unload on water
  beside the shore, keeping both aboard, then putting them out on land and taking an order to
  be repaired at the naval yard;
- `yuri-only` (8): a Soviet and an Allied player, each with every kind of production building,
  can build no type of the Yuri side, Yuri and Yuri Prime among them, the Soviet player with
  the stolen technology's prize as well and with every building that the Soviet kinds of the
  side's types ask for in upstream's rules; a captured Yuri barracks trains Yuri but no other
  type of the side; with a captured Yuri war factory and tech centre as well, the light tank,
  the Mastermind and Yuri Prime are built, while the side's buildings, MCV, hover transport and
  engineer are still refused; and a Yuri player's captured Soviet barracks trains the conscript
  and the Yuri engineer, and its captured Allied barracks the GI, but neither trains its own
  side's dog or engineer.

**Breaks.** Each break appends rules to a copy of a map for one run, and the case it names must
fail with a reason of its own, not as a case that never ran. All 60 were caught: 20 for
`yuri-base`, 15 for `yuri-units` and 25 for `yuri-only`, among them each type made unbuildable,
the MCV unfolding into the Soviet yard, a grant taken away, the naval yard allowed on land, a
Yuri type given its Soviet kind's prerequisites or none of its side's, a captured barracks
training another side's types, a captured Yuri building refusing its captor what it should
give, a transport that unloads on water and a naval yard left off the repair lists. Two games
of M4c's first run of them crashed in the OpenGL driver as the mod loaded (exit 139), the flake
of Apple's driver under load that M3 and M4 have met before; run again alone, both breaks were
caught. `lost-key` was checked against the code itself: with the library built before the fix,
it failed as the review said it would. The sounds' test failed for the three sets before the
fix. The last run of every break, on the final code, caught 58 of the 59 there were then:
engineers outlive a hover transport sunk on water only if it may put passengers out on water
and they can stand there, and the break that allowed both also had the first transport put its
engineers out on water when told to unload there, and `hover-unloads` failed before
`hover-sunk` ran. The sinking now comes before the unloading, in a commit made after the fourth
review round, which a fifth reviewed, and the hover transport's five breaks were played again
on the new order, and with them the sixtieth, Yuri Prime's: all six were caught, each by the
case it names.

**Checks.** At the last commit:

- `make check` (StyleCop and the analyzers, warnings as errors): no warnings;
- `make test` with the real import, and with the placeholder import that CI uses: both pass;
- the C# unit tests: the mod's 408 NUnit tests and the Metal renderer's 125, and its 223 Swift
  tests, all passing;
- `pytest`: 2,272 passed and 1 skipped. Line coverage is 99% on `tools/` (6,824 statements, 23
  missed) and on `tools/import/` (3,447, 8 missed); the new art step, `ui_art.py`, misses one
  of its 467 statements;
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warnings in 44 files;
- no shell script changed, so `shellcheck` had nothing new to read.

**Every commit.** Each of M4c's commits but the three that only write this report and STATUS, 8
in part 1 and 34 in part 2, was checked out in a scratch copy with CI's placeholder import,
built with warnings as errors, and passed the YAML checks of both mods and the interface
checks, the C# unit tests where that commit's C# changed, `luacheck` where its Lua changed, and
`ruff`, `mypy` and `pytest` where its Python changed. That copy had the placeholder import in
place, while CI's Python job runs `pytest` with no import at all; run that way, `pytest` passes
at every commit but the 15 from `53b7cd4`, which adds a test that read the imported rules, to
`f2bcde0`, the report's second commit ("CI"). Each was checked as it stands now, after the last
change to it or to a commit before it. Part 1's sixth was checked late: the run after its last
rebase had skipped it, which the logs showed when a proofread of this paragraph led me to look.
Each part's last commit passed CI's checks in full: `make check` with no warnings, the
packaging and script checks, and `make test` with the mod's 408 NUnit tests (398 in part 1),
the Metal renderer's 125 C# tests and 223 Swift tests.

**CI.** On both PRs, CI's Python job failed at first, on a line of `tools/import/shp.py` that
has been on `main` since M3a: CI installs the newest `ruff` and `mypy` that
`requirements-dev.txt` allows, and `mypy` 2.5.0, newer than the 2.4.1 that the checks here run,
took the frame count that the SHP reader returns for `Any`. Part 1's eighth commit declares the
SHP header's type where the reader unpacks it, as `csf.py` declares its words, and CI passed on
part 1 with it; part 2's CI checks it merged into part 1's branch, which has the fix. Part 2's
Python job then failed on a test that part 2 adds (`53b7cd4`): to find the countries a player
may take, it read every rules file of the manifest, the imported values among them, which exist
only where the import has run. Only the hand-written rules define countries, so the test now
passes over the imported ones (`bae1632`), and CI passed on part 2 with that.

**Every map.** After the last change to `mods/` other than two later ones to test maps'
scripts, every self-checking test map of every milestone was played: 35 maps and 324 cases,
every one passing, the skirmish's bots among them, which played twenty minutes without an
exception. `chrono`'s first game crashed before its script started, with the exit 139 seen
before when the game shares this machine with heavy work, here a local model's task; played
again on its own, it passed all 30 of its cases. Those two changes touched only `yuri-only`'s
script, for the fourth review, and `yuri-units`', for the hover cases' order, and both maps
were played again after them: `yuri-units` passed its 14 cases and `yuri-only` its 8.

**Screenshots** are the game's own frames, saved by `CaptureFrames` from a replay of each map
played back under Metal. They hold the original game's art, so they stay in
`build/screens/m4c/` and are never committed. `base` and `units` look where their maps look;
`hover` is a copy of `yuri-units` whose camera looks at the water instead of the barracks:

- `m4c/base/tick-100.png`: the Yuri construction yard just unfolded from the Yuri MCV
  (`deploy`), and `tick-200.png`: a second yard in flames, killed as it unfolded
  (`killed-deploying`);
- `m4c/base/tick-400.png`: the yard with the nuclear reactor, the radar and the psychic sensor
  that the map gives Tester before it builds; `tick-900.png`: the naval yard on water at the
  right edge, partly under the sidebar, placed there once refused on land (`naval-yard-land`,
  `naval-yard-water`); and `tick-1500.png`: the base once the map has placed each of the side's
  buildings that it builds, through the call that a player's click makes, the building that
  `lost-key` placed once its key was back among them;
- `m4c/units/tick-100.png`: Enemy's power plant at the lower left in Enemy's colour, and the
  hover transport on the west shore, setting off; `tick-2000.png`: the same plant in Tester's
  colour, taken by the Yuri engineer (`engineer-captures`), with Yuri and Yuri Prime by the
  barracks and the war factory's vehicles at its door;
- `m4c/hover/tick-250.png`: the hover transport over the water with its two engineers aboard,
  its wake behind it (`hover-crosses`); `tick-350.png`: a second one on the water with two
  engineers aboard, about to be killed, and the first on the east shore, and `tick-400.png`:
  the water empty, the second gone down with its engineers (`hover-sunk`); `tick-550.png`: the
  first on the water beside the shore, both engineers still aboard, and `tick-750.png`: the
  same back on land, both engineers out beside it (`hover-unloads`); and `tick-900.png`: the
  transport, damaged, heading over the water for the naval yard (`hover-repair-order`).

## Independent review

The `code-reviewer` agent read the whole branch diff with fresh context. Its first round asked
for changes: four blocking findings and six smaller ones, each fixed as follows.

1. **Blocking: a checkout without the imported flags image stopped in the lobby,** since the
   image stands in for upstream's for every country, and `make` didn't ask for it. `make` now
   requires both images, `run_imports.py --placeholders` writes them where the game's files are
   missing, and tests keep the Makefile's list and marker in step with the writer. Checking it
   showed that part 1 on its own would have stopped the lobby too, with a flags image whose
   height wasn't a power of two; the padding and the placeholders moved into part 1, before
   anything was pushed, so that each part stands alone.
2. **Blocking: two comments said "as in the original"** of where Yuri and Yuri Prime are built,
   a relation of the game's files that D-080 keeps out of committed text. They now say only
   what our rules do.
3. **Blocking: `yuri-only` could refuse four Yuri types for the wrong reason:** its Soviet
   player lacked buildings that the types' Soviet kinds ask for, so a type given its Soviet
   kind's prerequisites would still have been refused. The Soviet base now has them all, the
   captured Yuri barracks' case checks every other type of the side, and five new breaks are
   caught.
4. **Blocking: `hover-unloads` couldn't fail on water,** since an engineer can't stand there.
   The transport is now told to unload on water beside the shore first and must keep both
   engineers aboard; a break that lets it unload on water is caught.
5. **The Yuri naval yard repaired nothing:** upstream's ships list only the other two yards.
   Our rules add it, and `hover-repair-order` checks that the hover transport takes the order.
   Running it showed that no ship is repaired at any naval yard yet (see "Known gaps").
6. **The slave miner's `refinery` grant was untested:** `smin-refinery` checks it.
7. **`PlaceBuilding` could give an order that the engine drops,** through a queue that holds
   the building done but may no longer build it; the local model's bug hunt (1045) found it
   too. Both calls now take the queue that the engine takes, and `lost-key`, which failed on
   the old code, checks it.
8. **D-083's consequence for keys a Yuri section leaves out** is now recorded in D-083 and in
   "Known gaps".
9. **A Yuri player heard no announcer,** and, as checking it found, no engineer: upstream's
   sound sets name only its nine countries. Both now play, and a test keeps every set played by
   country in step with the countries.
10. **Smaller points:** the three commits of part 2 that crash a skirmish with a Yuri player
    are answered in "Known gaps"; the padding is now described in the importers' note and the
    art step's docstring; a doubled blank line went.

The second round read the branch with those fixes and approved it, with no blocking finding,
after checking each fix of the first round. Its five smaller points were answered as follows.

1. **Part 1's middle commits would still stop the lobby:** the chrome's commit came before the
   padding and the placeholders, so a checkout there drew a flags image that was missing or of
   a size the renderers refuse. Nothing had been pushed, so part 1 was reordered: the padding
   went into the art step's commit and the placeholders before the chrome's. The two commits
   with new contents were checked again, and every commit from part 1's last on kept its
   contents exactly, as a comparison of each one's tree with its old one's showed.
2. **The bot built a dominator it never fired:** the dominator leaves the bot's building
   fractions until M5 gives the bot its decision to fire it.
3. **The docs named only OpenGL** as refusing chrome images whose sides aren't powers of two;
   they name both renderers now, our Metal one too.
4. **This report's size of part 1 was stale;** it is corrected.
5. **STATUS.md and this report were uncommitted;** they come with this report's commit.

It judged the naval yard's deferral right, since the gap is upstream's and every side's, and
pointed to the engine's `RepairableNear`, which the RA mod gives its ships: the design note now
names it for M4f. It also noted that `hover-unloads` took its cell for water, which the case
now checks.

The third round read the four commits since the second round's approval, part 1's reordered
commits one by one, the drafts of this report and STATUS.md, and the whole branch diff again,
and approved the branch with no blocking finding. Its nine smaller points were answered as
follows.

1. **The report said a Yuri player could build the side's base from the lobby:** every Yuri
   building needs power, directly or through the buildings it asks for, and no Yuri building
   gives it until M4d, so such a player builds nothing past the yard but with another side's
   power plant, taken by an engineer. The summary, the AI's bullet and "Known gaps" now say so.
2. **The report put the side's radar in M4d in two places and in M4e in another;** it comes
   with M4e, and the report now says so throughout.
3. **The delegation counts stopped at task 1051,** before the checks and proofreads that
   followed; they now run to the last task, and this report's commit names those whose points
   it used.
4. **The sizes were the second round's;** they are recounted at the last commit.
5. **The art step extracted the game's files into the system's temporary folder,** where a step
   cut short, by a kill or a power cut, would leave them outside the places git ignores. It
   stages them under `generated/` now, in a folder of its own that is removed once the images
   are made or the step fails; two new tests check where the files were staged and that nothing
   stays there, and both fail with the old staging. The step is part 1's and nothing had been
   pushed, so the fix went into part 1 as a commit of its own and part 2 was replayed on it. A
   comparison of each replayed commit's tree with its old one's showed that each differs by the
   fix alone, but for the renderers' wording of point 8, a line of the design note rewrapped to
   the note's width and the FEATURES rows of point 6; each was checked again.
6. **`yuri-only` couldn't catch the side's gate missing from the grinder, the tech centre or
   the dominator,** each of which asks for a Yuri building as well, which the Soviet player
   lacked. A new case, `captured-yuri-factory`, gives that player a captured Yuri war factory
   and tech centre: every Yuri building, the MCV, the hover transport and the engineer must
   still be refused, and the light tank and the Mastermind, which ask only for the factory and
   the tech centre, must be built, as a captured factory builds what asks for it alone. Five
   new breaks are caught by it: the three buildings without their side's gate, and the light
   tank and the Mastermind kept to the Yuri side.
7. **A removal row and D-083's inheritance can collide:** the importer writes a removal for
   each type whose own section gives the row's flag the value that removes the trait, so a Yuri
   type takes its counterpart's removal whatever its own section says, and were both sections
   to give the flag that value, the engine would refuse the rules as it loads them. D-083, the
   importers' note and "Known gaps" now say so. The fix it suggested, skipping a type's removal
   when an ancestor gets the same one, needs the inheritance, which the importer doesn't see:
   it reads each type's rules resolved. M5's rules diff needs the inheritance too and finds any
   such type, so the fix comes with it; until then a collision can't pass unseen, since the
   rules wouldn't load.
8. **Wording:** the side starts with the light tank and the engineer where the other sides
   start with their tanks and engineers, not their soldiers; upstream's psychic sensor grants
   no name of its own, which ours now does, and not every building of upstream's grants its
   own; and Metal is our renderer, not the engine's. Each is corrected where it stood.
9. **Part 1 names a few things before the commit that adds them,** in two docstrings, a
   Makefile comment and the importers' note, and its design note keeps a sentence on the crash
   that the reorder made impossible, until part 2 drops it. They stay: each text is true of its
   part as a whole. One of part 2's subjects stopped mid-phrase; it was reworded as part 2 was
   replayed. The check of every commit had covered the four commits since the second round;
   after the replay it ran again from part 1's new commit on.

The fourth round read the answers to the third, compared each replayed commit's tree with its
old one's, and read the new case and the drafts of this report and STATUS.md. It approved the
branch with no blocking finding, and its four smaller points were answered as follows.

1. **The new case left Yuri Prime untried,** though the captured barracks and tech centre give
   a captor everything that Yuri Prime asks for, so had Yuri Prime been kept to the side, no
   case would have failed; and its list of the types to refuse copied twelve names from the
   map's list of the side's types, so a type added there later would have been missed. The case
   now takes its list from the map's own, trains Yuri Prime after the Mastermind, and a
   sixtieth break, Yuri Prime asking for the Yuri side, is caught by it. The map's header and
   comments now say what the case checks.
2. **The report's drafts were stale in places:** `yuri-only`'s bullet still counted seven
   cases, the breaks' count wasn't yet marked as one still to fill, the every-commit paragraph
   gave the branch 35 commits and said that the later commits kept their contents, which the
   replay changed, and point 5 of the third round left out two changes of the replay. Each is
   corrected.
3. **D-083 and its commit placed a collision where both sections clear the flag,** which holds
   for the rows that remove their trait when the flag is cleared but not for the one that
   removes it when the flag is set. They and this report now speak of the value that removes
   the trait.
4. **FEATURES.md didn't name `yuri-only` in the rows of six types it checks:** the MCV, the
   hover transport, the slave miner, the naval yard, the psychic tower and the refinery form.
   It does now.

The fixes changed part 2's last two commits, D-083's and the case's, which were checked as
every other commit was, and `yuri-only` was played again on them and the sixtieth break was
caught, rather than another round reading them. The fourth round's summary:

> Round 4 re-checked the answers to round 3 and the replay. Every replayed commit's tree equals
> its old one plus the staging fix, apart from the intended wording, rewrap and FEATURES
> changes. The new staging under `generated/` is correct, and its two tests fail against both
> the old staging and a staging that is never removed. The `captured-yuri-factory` case closes
> the gap round 3 found: each Yuri building is now refused only for want of the side's gate,
> and each of the five new breaks should fail only this case. Deferring the removal-row
> inheritance fix to M5 is sound, and what remains are slips in the drafts plus one behaviour
> no case checks (Yuri Prime for a captor), none of which blocks the merge.

The last run of every break found one that an earlier case caught first (see "Breaks"), and the
commit that fixed it, made after the fourth round, was read by a fifth round of its own, which
approved it with nothing blocking. The round's two smaller points were both wording, and both
are fixed in the commit: its comment and its message gave the engineers' standing on water as
what tied the sinking to the unloading, where it is the transport's leave to put its passengers
out on water, which both now name. It also noted, outside the commit, a comment on the
unloading that said a transport which may not unload ends the order at once, where it ends
after its delays; the same commit corrects it. The fifth round's summary:

> APPROVE: the reorder is correct. Each hover case runs once and reports once on every path.
> The sunk transport can't affect anything: its death weapon does no damage, it ejects nobody,
> and no lookup or training callback can mistake it for the first transport. The reorder adds
> no timing dependence, because no timer runs while the first transport waits. luacheck is
> clean and the kept logs match every claim: each of the five breaks fails its own case, and
> the clean run passes all 14. Two optional wording fixes: the RunHover comment (lines 293-295)
> should name the Water entry in `UnloadTerrainTypes` as what ties sinking to unloading (N1);
> the commit message's causal "so" is imprecise (N2).

## Delegation

Forty-nine tasks went to the local models for M4c, 1029 to 1069, 1072 to 1078 and 1083, on the
runner at the highest effort each model offers:

- Qwen4 35B-A3B with a 131K context on the first MacBook Pro, this one: 13;
- Gemma 4 26B with 8K on the Mac mini: 19, and one more whose reasoning outgrew its window
  (1048), which moved to the first MacBook Pro;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 17. LM Studio's memory guard there held our
  prompts until the other model loaded there was gone, so the two tasks first sent to it (1039,
  1043) moved to the first MacBook Pro; one of the seventeen tasks there (1053) outgrew the
  model's window and ran again as two halves (1055, 1056).

The research for M4c that ran during M4b (the country's, the yard's and the barracks' rows, and
the sidebar's entries) is counted in M4b's report, and six tasks for M4d that ran during M4c's
last checks, five studies (1070, 1071, 1079 to 1081) and a first draft of its design note's
account of upstream (1082), will be counted in M4d's.

What they did:

- **Test design, 2.** From the note's bullets, the cases of the side's maps, for the buildings
  (1029) and the units (1030): 22 cases with their breaks; I found two of the breaks wrong and
  three too weak, and fixed them in the note before the maps were specified.
- **The design, 2.** The note's first draft from my bullets (1031), which I rewrote around its
  sections, correcting its facts against upstream's rules and the engine, and its proofread
  (1032), ten of whose eleven points I used.
- **Drafts, 16.** The importer row's tests (1033); the art step (1034) and its tests, of the
  formats (1035), the images (1036) and the command (1038); the chrome's test (1037); the
  starting-units lint (1039) and its tests (1040); the AI lists' test (1041); the three maps'
  scripts (1042 to 1044), each from a spec that gave its header, cells and cases; and, after
  the independent review, the placeholder images (1047) and their tests, written apart from
  them (1048); and, after its third round, the art step's staging under `generated/` with its
  tests (1064) and the captured factory's case of `yuri-only` (1065).
- **Checks, 14.** A bug hunt in the two scripting calls (1045), whose one finding, a queue
  chosen without the check that the engine makes, was real; the independent review found it
  too, and a test map case now shows it. Checks of this report against the commit messages:
  "What was built" (1046), whose six points were each a plan, or a fact of upstream's rules or
  of a commit that the section describes in other words, so the section stands; and
  "Verification", the review and "Known gaps" (1049), three of whose eight points made the
  wording clearer: the barracks' exits, the damaged frames and the walls; the other five took
  one name for another or asked a commit message for a fact of the maps' code, which the code
  holds. A check of part 1's description against its commits (1050), whose one point was about
  part 2, outside its context. And a bug hunt in three of the units map's cases (1051), none of
  whose seven findings was real: its main one, that the wait after an order to unload on water
  could end before the order ran, is refuted by the break that lets the transport unload there,
  which the case catches. After the second review round: a recheck of part 1's description
  (1052), two of whose three points I used, that D-083 is part 2's and which commit comes
  first; a check of the whole report against the branch's commits as they then stood (1054),
  two of whose seven points I used, the count of test files and the order of the failure
  patterns, while one was fixed already and four took a fact for another; and a check of the
  late fixes against the report (1053), which outgrew the model's window and ran again as two
  halves, on the bot (1055), one of whose four points I used, and on the art step and the
  review (1056), none of whose three held. After the fourth round: a bug hunt in the captured
  factory's case (1072), none of whose three findings held, since each took the tilde that
  hides a prerequisite from the tooltip for a negation; and a check of this report's account of
  the maps against the maps' own case lists (1074), whose context lacked the report's bullets,
  a slip of mine, so that only one of its eight points held, that the captured Soviet barracks
  trains the Yuri engineer too, and which ran again with them (1075), one of whose four points
  I used. After the last run of the breaks: a bug hunt in the hover cases' new order (1077),
  which found nothing.
- **Proofreads, 15.** This report in eleven parts (1057 to 1061, 1066 to 1068, 1073, 1078,
  1083), 49 of whose 78 points I used; part 1's description, three times (1062, 1069, 1076), 14
  of 15; and STATUS.md (1063), five of seven.

**In commits: 35 tasks**, each named by a `Delegated-To` trailer: 33 edited, 1 rewritten (the
note's first draft) and 1 rejected (the format tests, whose helpers packed the wrong fields and
looped on the row padding; I wrote those tests). Each took one round of review. By machine: the
first MacBook Pro's 12, all edited but the note, among them the report checks (1049, 1054)
whose points this report uses; the Mac mini's 10, all edited but the format tests; the second
MacBook Pro's 13, all edited. The checks and proofreads whose points this report, STATUS.md and
the design note use are named by this report's commit; part 1's description, which no commit
holds, names none.

**Share of lines.** About 2,640 of the 5,107 changed lines of code and tests (52%) started as
local-model drafts: the art step and its placeholder images, seven test files, the lint and the
three maps' scripts, less the headers that the specs gave word for word and the parts I added
after review. That is short of the 70% target. Most of the rest is YAML and TOML, about 1,460
lines, which I wrote myself: each prerequisite in it follows a private check against Wenbo's
rules, and each sequence a look at his art, and neither the check nor the look can go to a
local model with his files kept out of its context; the chrome's 137 twins came from a script.

**Failure patterns**, most frequent first:

1. **Data-model slips:** index entries as plain dicts where the index wants nodes (1033); a
   dict method called on a list (1041); a twin check comparing each twin with itself, which
   could never fail (1037); one test reading the wrong pixels (1036) and another comparing four
   pixels with one (1038); and, in a bug hunt, the tilde that hides a prerequisite taken for a
   negation (1072).
2. **Points that take a fact outside the context for an unsupported one:** most of the rejected
   points of the checks and proofreads (1049, 1050, 1054 to 1056, 1073, 1075) asked a commit
   message or an excerpt for a fact that another commit, the code or upstream's rules holds, or
   read a paraphrase of it as a contradiction.
3. **Answers in a form the spec didn't ask for:** code fences against its "No code fence",
   twice (1035, 1041), separators between the parts (1047), and one code block where the spec
   asked for three (1065), which the runner's answer check then rejects; the drafts inside were
   still usable.
4. **Lint limits ignored:** line lengths and a missing licence header in the lint and its tests
   (1039, 1040), a structure past ruff's complexity limits in the art step, which I split
   (1034), and a fixture named against ruff's rule for fixtures that a test takes as a
   parameter, with a docstring one character too long (1064).
5. **Broken structure in long outputs:** four stray `else` lines in the base map's script,
   which kept it from loading; the units map's last four functions written twice, the setup its
   spec asked for left out; a misspelt helper name in the third map's.
6. **The 8K window:** Gemma's reasoning on a spec of twelve tests outgrew its window (1048),
   and the first MacBook Pro took the task; Qwen's answer to a check, which it wrote out as
   reasoning, outgrew its own (1053), and the check ran again as two halves with a limit on
   words.

## Known gaps

- **No power plant or basic infantry** for the side until M4d, and no radar until M4e: a Yuri
  player builds nothing past the yard but with another side's power plant, taken by an
  engineer, so the maps lend the side one; a bot that plays the side stalls after its yard; and
  the country stays out of Random (D-081).
- **No crews:** a Yuri building gives up no infantry when it is sold or destroyed. The
  survivors of a destroyed dominator, which M4a left, come with the crews in M4d, which writes
  each crew list once.
- **Placeholder numbers and art:** each type keeps its counterpart's name, cost, health, armor,
  sight and size until the importer gives its own, as M3's did; the barracks has only those of
  the Soviet barracks' exits that no foundation covers, rather than exits of its own; the
  yard's snow crane plays the generic file; the side's buildings have damaged frames but none
  for critical damage, which upstream's Soviet barracks and tech centre have; Yuri Prime keeps
  upstream's art and icon, since the original's image for him has a layout with water
  animations that the infantry import doesn't read yet.
- **Voices and sounds** are upstream's or the counterpart's until M5 maps the original's: a
  Yuri player hears the Soviet announcer.
- **No ship is repaired at a naval yard,** of any side: the engine moves a unit to be repaired
  onto the cell at its repair building's centre, which upstream's naval yards cover, so a ship
  stops beside the yard and waits there, as a probe of an upstream ship at the Soviet yard
  showed. The Yuri yard now takes ships' repair orders, which `hover-repair-order` checks; the
  repair itself belongs with M4f's ships, which will have to choose between a dock in the yard
  and repair beside it, as the engine's `RepairableNear` gives the RA mod's ships.
- **A key a Yuri type's section leaves out** keeps its counterpart's imported value, where the
  original would take the key's default (D-083). A removal row's flag reaches further: a
  removal written for the counterpart reaches the Yuri type whatever the type's own section
  says, and were both sections to give the flag the value that removes the trait, the engine
  would refuse the rules as it loads them. M5's rules diff compares every type's effective
  values with the original's, defaults included, and finds any such key or flag; making the
  removals follow the inheritance comes with it.
- **Stolen technology:** `yuri.tech.infiltrated` is granted but no type asks for it, and the
  Soviet side's prize gives nothing now that Yuri Prime has left it, until M5 compares every
  side's prerequisites with Wenbo's rules.
- **The bot's lists** leave out the dominator, and the bot doesn't count its slave miners,
  until M5 tunes it for each side.
- **One break is caught by its premise:** `killed-packing` checks first that the yard is
  packing when it is killed; with the packing animation removed, the yard packs up at once and
  the case fails on that premise rather than on its own check, since nothing is left to kill.
- **A transport whose passengers can't be put out** can only be broken through the
  passengers' locomotor: the engine kills a passenger it can't eject, so `hover-sunk`'s break
  gives the engineers a locomotor that may stand on water.
- **C# coverage is unmeasured**, as in M4a and M4b: it needs a coverage collector, which is
  not installed.
- **Three commits of part 2 crash a skirmish with a Yuri player,** from the country's commit to
  the one before the starting units': a game throws when the lobby's class has no starting
  units for a player's faction. Each commit builds and passes its checks, no test map plays a
  skirmish there, and the commit that ends it says so; I kept that history rather than split
  the country's commit, since the starting units need types that later commits add.
- **Fifteen commits of part 2 fail CI's Python job,** from `53b7cd4`, which adds the test of
  the sound sets' countries, to `f2bcde0`: the test read the imported rules, which CI's Python
  job doesn't have ("CI"). Each of them builds and passes the mod's checks; `bae1632` fixes the
  test, and the history that is pushed stays as it is.
- **CI's Python tools aren't pinned:** `requirements-dev.txt` gives only the lowest versions,
  so CI takes each new release of `ruff` and `mypy` as it comes and can fail a PR on code the
  PR didn't change, as `mypy` 2.5.0 did here ("Verification"). Pinning the versions and raising
  them on purpose would stop that; it is left for a change of its own.

## What waits on you

- **D-082, the Yuri flag** (a visual choice): the original's flag icon keeps its layout, the
  emblem on the left and the flag on the right, so in the lobby's list it reads the other way
  round from upstream's nine. The alternative is to take every country's flag from your files,
  which makes the list agree but replaces upstream's art for the other nine. Say which you
  prefer when you look at the lobby; either is a small change. A game as Yuri shows the side's
  sidebar, but builds nothing past the yard until M4d's power plant, unless the engineer that
  the medium and heavy classes give takes another side's power plant.

## Pull requests

M4c goes up as two stacked PRs, since its code came to more than the 3,000 lines at which
CLAUDE.md splits a PR. The counts are changed lines, added plus removed, from `git diff
--numstat`; the test maps' generated `map.bin` files are left out.

| PR | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|----|---------------|---------|----------------------------------|------|
| #37, part 1 | `m4c-1-yuri-chrome` → `main` | 8, `b059b22` to `6c3f4ec` | 2,384: Python tests 1,074, Python 856, YAML 426, TOML 20, Makefile 8 | 357 |
| #38, part 2 | `m4c-yuri-side` → `m4c-1-yuri-chrome` | 37, `e42429d` to this report's last | 2,735: Lua 1,159, YAML 806, TOML 245, C# 163, Python tests 164, C# tests 130, Fluent 49, Python 19 | 250, and this report |

Part 1 holds the design note with D-080 to D-082, the importer's build-area row, the art step
that makes the side's radar insignia and lobby flag from Wenbo's files, the placeholders that
CI and a checkout without the import use, the side's chrome, the art step's staging under
`generated/`, and the SHP reader's typing that a newer `mypy` asked for ("Verification"). Part
2 holds the side's country, buildings, units and AI lists with D-083, the starting-units lint,
the scripting calls through which the test maps place buildings, the three test maps, the
reviews' fixes and this report. Part 2's rules use part 1's chrome and art, so the two are
meant to be merged together, in order, with `make import` run after part 1, since the lobby's
flags image needs it. Part 1 is merged (#37, on 16 December, with CI green), and part 2's PR
now targets `main`.

## Next: M4d plan

M4d is the side's infantry, the medium part that M3c's report planned: the bio reactor
(`YAPOWR`), the cloning vats (`NACLON`), the dogs that a captured Soviet or Allied barracks
gives a Yuri player (`YDOG`, `YADOG`) and the initiate's two weapons (`INIT`), five rows in
four groups, all waiting on M4c's barracks. With them comes what M4c left for the side's
infantry:

- **The bio reactor** is the side's power plant, which takes infantry in for extra power, so
  that the maps stop borrowing another side's; the side's radar, the psychic sensor
  (`NAPSIS`), comes with M4e's reveal group, whose row it is.
- **The initiate** is the side's basic soldier: it fires its psychic weapon in the open and its
  garrison weapon from inside a building, and joins the starting units' classes.
- **The cloning vats** copy what the barracks trains, so they are designed beside it.
- **Crews:** each Yuri building's sale and survivor lists, written once and checked in a map,
  with the dominator's survivors that M4a left.

Each mechanic gets its design note first, then the interfaces, the core tests and the
implementation delegated in tasks of one to three files; each row gets a test map whose cases
are checked against breaks, as M4c's were.

M4d keeps `/effort max` on Opus 5.5, PLAN.md's setting for M4.
