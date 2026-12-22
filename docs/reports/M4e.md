# M4e — mutation, brute and reveal: report

**Branch:** `m4e-mutation-reveal`, in three parts on top of M4d and the three parts of M5a ·
**Claude Code setting:** Opus 5.5, max · **Date:** 2026-12-19

## Summary

M4e is one of the five tracks of M4 that run side by side since 16 December (D-087): the
genetic mutation, the brute's melee and the psychic reveal, five rows of FEATURES.md (`BRUTE`,
`YAGNTC`, `GeneticConverterSpecial`, `NAPSIS`, `PsychicRevealSpecial`), designed in
`docs/design/genetic-mutation.md`, `docs/design/brute.md` and `docs/design/psychic-reveal.md`.
It gives the Yuri side its radar, which M4c's report left to M4e, and with the radar its battle
lab. M4e adds:

- **the brute,** a Yuri soldier on the conscript's body that walks up to what it attacks and
  punches it, also from an open-topped carrier; a human soldier it kills plays the brute's
  death animation (D-092);
- **genetic mutation:** every human soldier killed by the mutation's death type plays the
  mutation's animation in its killer's colours, and a brute of the killer's owner rises in its
  place when the animation ends (D-091); a new trait, `MutatesOnDeath`, does it;
- **the genetic mutator** (`yagntc`), the side's second superweapon, whose power detonates its
  weapon at the target the moment the power is used, through a new `DetonateWeaponPower`
  (D-090);
- **the psychic sensor** (`napsis`), moved from the Soviet side to the Yuri side as its radar
  (D-093), which shows its owner, as dashed lines, the attack orders of enemy units within its
  reach while it has power, through a new `RevealsAttackOrders` (D-094); and its **psychic
  reveal**, upstream's actor-spawning power with a camera that lifts the shroud for a while
  (D-095);
- **the import** of what the new types read from Wenbo's files: rows may read keys of other
  sections than `[General]`, set one actor of ours, and import a warhead's spread (D-096);
  soldiers the files call not human or not crushable are made so;
- **scripting calls** for the test maps: a unit given the order of a player's click (D-097),
  the attackers a sensor reveals, and whether a player has explored a cell;
- **three self-checking test maps,** `genetic-mutation`, `brute` and `psychic-reveal`, with a
  case for each edge case of the notes that a map can show, 41 in all, each shown to fail under
  a break of the rule or the code it guards, or named below with the reason why not.

## Acceptance

PLAN.md checks M4's acceptance at the end of M4g, as the integrating session does for the
parallel tracks, and M3c's report gives each part its rows of FEATURES.md, five for M4e. Each
criterion stands like this:

| Criterion | M4e |
|-----------|-----|
| Every Yuri row of FEATURES.md ✅ with a test map | all five are done but for what M5 adds: the brute's own voice (`BRUTE`), the bot's use of the two powers (`YAGNTC`, `GeneticConverterSpecial`, `PsychicRevealSpecial`) and the sensor's warning of an enemy nuclear missile (`NAPSIS`); each row has its test map |
| `make check` and `make test` pass | yes, as CI runs them, and the YAML checks on the real import too |
| A skirmish of Yuri against Allied and against Soviet, AIs on all sides, runs thirty minutes without exceptions | at M4g, once the side is whole (D-081) |
| Screenshots of each superweapon and of mind control at work | the genetic mutator's blast and the brutes it makes, in "Screenshots"; the dominator and mind control are M4a's |

## What was built

### Genetic mutation

- **`MutatesOnDeath`** (`OpenRA.Mods.YR/Traits/MutatesOnDeath.cs`), a conditional trait on
  every soldier through `^Infantry`: a soldier killed by one of its death types plays the
  mutation's animation where it died, in the player palette of its killer's owner, through
  `MutationEffect`, and when the animation ends a new actor of the trait's type stands there
  for that owner: on the victim's sub-cell if it is free, else on another free one of the cell,
  else on the nearest cell within the trait's search range where the new soldier may stand; a
  new lint, `CheckMutationSearchRange`, refuses a range past what the map grid lets a search
  reach: such a range loads, then throws in the middle of a game. No new soldier rises if the
  killer's owner has lost by then, if nothing killed the soldier, or if it died out of the
  world, as a passenger dies with its carrier. The trait requires the condition `human`, which
  `^Infantry` grants, and a new template, `^NotHuman`, switches the grant off; the import gives
  `^NotHuman` to each soldier whose section in the game's files sets `NotHuman` (D-091).
- **`DetonateWeaponPower`** (`Traits/SupportPowers/DetonateWeaponPower.cs`): a support power
  that detonates its weapon at the target as soon as the power is used, fired by its owner's
  player actor, as the dominator's blast is (D-059). The weapon lookup that both powers share
  moved into `PowerWeapon`.
- **The genetic mutator** (`yagntc` in `rules/yuri-structures.yaml`) shares a new template,
  `^YuriSuperweapon`, with the dominator, and carries the power, whose weapon,
  `MutateExplosion` (`weapons/psychic.yaml`), deals `MutationDeath` with a spread and falloff
  that the import gives. The original's other mode, a lethal blow to each soldier in a square
  of cells, isn't built: the import reports a set of files that selects it (D-090).

### The brute

- **`brute`** (`rules/yuri-infantry.yaml`) inherits the conscript, as the initiate does
  (D-083), and overrides its prerequisites, its weapons and its art: it trains at the Yuri
  barracks, and its fists, the weapons `Punch` and, at its highest rank, `PunchE`
  (`weapons/melee.yaml`), reach little more than its own cell, so it walks up to what it
  attacks. It punches from open-topped carriers too (`rules/open-topped.yaml`), and drops the
  conscript's garrison weapons and the cargo type with which soldiers occupy buildings.
- **On its own** it walks up to an enemy that comes near and punches it: it starts on the stance
  of upstream's dogs, where the conscript's would hold it still, and looks as far as the game's
  files say (`GuardRange`, below). It leaves alone a building that bears no weapon, unless it is
  told to move and attack (D-092).
- **Its victims:** the fists deal `BruteDeath`. A new `WithDeathAnimation@brute` on `^Infantry`
  plays `die10` for that death while `human` holds, and `WithDeathAnimation@nothuman` plays the
  first death animation otherwise, for `BruteDeath` and `MutationDeath` alike (D-092). Its
  victims cry out as any soldier does: both death types joined `^Infantry`'s death sounds.
- **Crushing:** a new `[[flag_inherit]]` row gives a template, `^Uncrushable`, to every soldier
  whose section says vehicles can't crush it; the template switches the soldier's `Crushable`
  off, as `^NotHuman` switches off the grant of `human` (D-092). The first try, a removal row,
  would stop the rules loading where a soldier and the soldier it inherits are both marked
  (D-083). The battle fortress crushes such a soldier all the same: each has a second
  `Crushable` for it, which another row, `^OmniCrushResistant`, switches off where his section
  says that nothing crushes him (added after the review of the pull request).
- **The rocketeer,** an aircraft in upstream's rules that plays none of a soldier's death
  animations, drops the brute's and the mutation's too: its image lacks the brute's, and a brute
  punching one on the ground would have crashed the game. A new lint,
  `CheckDeathAnimations`, refuses any image that lacks a death animation its actor may play,
  since the engine's own check reads the animation's name only as a prefix.
- **The animals:** run on the mod's rules, the lint found a crash of upstream's own. Upstream's
  animals keep a soldier's psychic death, `die5`, which their images lack, so a psychic wave
  that killed a cow, an alligator or a polar bear would have crashed the game; our `^Animal`
  maps that death to their first animation, as upstream maps radiation (D-098). The lint reads
  each map's own rules against the map's sequences too, which the engine's passes don't.
- **The swimmers:** upstream's SEAL and Tanya turn their land death animations off in the water
  and play a swim death there. The brute's blow and the mutator's blast reach them, so our
  rules add to upstream's `^WithSwimSuit`: a swimmer dies by its swim death to either, and no
  brute rises in its place (D-099).

### The psychic sensor and its reveal

- **`napsis`** moves from our Soviet rules to the Yuri side's (D-093): the Building queue,
  hand-written prerequisites after upstream radar's pattern, checked privately against Wenbo's
  rules (D-080), and the radar's traits: the sensor grants `radar` as long as it stands and
  shows the radar map while powered, and a spy who enters the sensor resets its owner's map. Its
  crew are initiates. Its cloak detection's reach comes from a new import row.
- **`RevealsAttackOrders`** (`Traits/RevealsAttackOrders.cs`) draws, for the sensor's owner,
  the owner's allies and observers, while the sensor has power, a dashed line from each enemy
  unit within the sensor's range to each target of that unit's attack orders, in the colour of
  the unit's owner, with a mark at the target's end (D-094), whether or not the sensor's owner
  can see the unit. An order to enter the target, to capture it or plant a charge on it, shows
  no line, though the engine draws such an order's line in an attack's colour, and neither does
  a harvester gathering ore, whose line takes that colour too. `DashedLineRenderable` and
  `Dashes` (`Graphics/`) draw the lines with the annotations, as the engine draws a selected
  unit's order lines, cutting each into dashes and gaps of a set length that stay in place as
  the line's ends move, and drawing only those on the screen. A game drawn while it is paused
  skips a unit that an order has killed since the last tick.
- **The psychic reveal** is upstream's `SpawnActorPower`, which places `camera.psychicreveal`,
  upstream's `CAMERA` with the import's radius, at the target for the time the spy plane's
  camera stays (D-095). The ring of a move order flashes where it is aimed, as at the target of
  the RA mod's sonar pulse.

### The import

- **Rows of other sections** (`tools/import/rules_from_ini.py`, D-096): `[[general]]` and
  `[[general_weapon]]` rows take an optional `section`; a `[[general]]` row an optional
  `actor`, which sets only that actor of ours; a `[[general_weapon]]` row an optional `spread`,
  which imports the named warhead's spread and falloff into the weapon's `Range` and `Falloff`,
  and an optional `requires_flag`, a `[General]` flag that must read true: where it reads
  false, is missing or isn't a boolean, the weapon keeps its hand-written values and the import
  says so, which is how it reports the mutator's cell mode and files that choose no mode.
- **M4e's rows** (`tools/import/ini_mapping.toml`, in a block of their own): `NotHuman` (a
  `[[flag_inherit]]` row giving `^NotHuman`), `Crushable` (one giving `^Uncrushable`),
  `GuardRange` (how far a type looks for an enemy, for every type whose section has it), the
  mutator's weapon, the sensor's reach for attack orders and for cloaked units (the second read
  for buildings only), and the reveal's radius; the two new powers join the support power rows.
  `art_sequences.toml` maps the brute's and the mutator's art.
- **What the files lack, the import says:** where a section or a key is missing that a row for
  `[General]`, a power or a weapon of ours reads, it names it, and the hand-written fields that
  stay. An `[[actor]]` or `[[flag_inherit]]` row says nothing where a type's section lacks its
  key, since the type then takes the game's default.

### The AI

`ai.yaml` adds the brute to the units the bot trains, the sensor to the Yuri base with a limit
of one, and the mutator to the buildings its units protect. The bot builds no genetic mutator,
for the dominator's reason in M4c's report: the bot fires none of the side's powers until M5
tunes the bot for each side.

## Verification

**Test maps.** Three new self-checking maps play themselves through `run_test_map.py` and
report a verdict per case; each case sets its own scene on cells of its own, and a case that
fails ends the run.

| Map | Cases | What it shows |
|-----|-------|---------------|
| `genetic-mutation` | 20 | the brute's moment, place and facing; the blast's spread, falloff and Versus; every owner mutates; the soldier that isn't human; passengers, garrisons and parachutists spared; a held soldier freed; a brute mutating; another place of the cell, another cell, no room at all; a swimmer dying unmutated; other deaths; a player who loses meanwhile; the charge without power, reset by a spy; the mutator changing hands |
| `brute` | 9 | punching a soldier four cells off, a tank and a building; going for an enemy near it with no order, and for a building only as it moves and attacks; punching from a battle fortress; dying with a transport; occupying no building; trained at the Yuri barracks, refused at the Soviet one |
| `psychic-reveal` | 12 | the sensor unlocks the battle lab; Soviets can't build it; it shows enemy attack orders within its reach and no others: none of a target a unit takes up itself, of a war miner harvesting or of a soldier planting a charge, but that of an attacker its owner can't see; it needs power; captured, it serves its new owner; the reveal's camera outlives the sensor and lifts the shroud; a spy resets the map |

All 41 cases pass with an import made from the branch's own tables, and so do the maps of the
Yuri side that M4e changes or leans on: `yuri-infantry` (10 cases), `yuri-only` (8) and `yuri-base`
(18). `brute` was played on the last commit, the others on the one before its last two (`56fa43f`),
which change only the brute's cargo type, its map and a reason in the rules diff's list. Every
self-checking map of every milestone is played once more on the whole stack, at M4g's tip, since
`GuardRange` changes how far many types look for an enemy: M4g's report has the result.

**With M4d.** Part 1 merges M5a's third part, which stands on M4d's, and parts 2 and 3 each merge
the part below, so every branch holds M4d's work and each PR shows only its own. M4d's
`yuri-infantry` map destroys every Yuri building in turn and counts the crew each leaves (D-086).
M4e adds two Yuri buildings, so part 1 adds both to that map's table: the genetic mutator, which
leaves seven initiates as the dominator does, after upstream's superweapons, and the psychic sensor,
which leaves three, after upstream's sensor; `yuri-infantry` then passes on the merged code. A crew
comes out on a random cell of its building's footprint, so a building near a map's edge can put a
soldier off the map, which stops the game (a lesson of M4d's). Two of M4e's buildings stand within
two cells of an edge, and neither can: the mutation map's power plant stands wholly inside the
bounds and its script kills it with no damage type, which leaves no crew, and the brute map's
barracks is never attacked. The mutator's size still comes from its art after the merge, since D-041
sized it so already and D-088 sizes it the same way; the sensor keeps upstream's.

**Breaks.** Each case was shown to fail under a break of the rule it guards: a copy of the map
with a few lines of rules or weapons appended, played once, where the named case must fail with
its own reason, not as one that never ran. A map runs its cases in an order that lets each break
reach its own case: the cases before it must pass under it. Where an earlier case fails under a
break too, the break's case is played alone, in a copy whose script runs only that case, after
a control run of the same copy without the break shows that the case passes alone.

All 43 were caught:

| Break | What it breaks | Case | How the case failed |
|-------|----------------|------|---------------------|
| G1 | a brute rises the moment a conscript dies | `brute-after-animation` | a brute stood on the cell the tick after the conscript died, before the animation had played |
| G2 | the blast reaches only the middle of its cell | `mutates-enemy`, played alone | 1 of the 3 brutes of Tester's that the case expected rose on the cell |
| G3 | the blast hurts only enemies | `mutates-any-owner` | 0 of the 3 brutes of Tester's that the case expected rose on the cell |
| G4 | the soldier that isn't human is human | `not-human-dies` | 2 of Tester's brutes stood on the cell, where the case expected 1 |
| G5 | the blast hurts vehicles | `versus-spares-vehicle` | the blast harmed the tank: it died |
| G6 | the blast reaches four cells | `outside-spread` | the blast reached the conscript three cells off: it died |
| G7 | the flak track is as soft and frail as a soldier | `passenger-spared` | the flak track didn't keep its rider aboard: it died |
| G8 | the blast hits what flies | `parachutist-spared` | the blast hit the falling conscript: it died |
| G9 | a controlled soldier doesn't mutate | `controlled-mutates-free` | 0 of the 1 brutes of Tester's that the case expected rose on the cell |
| G10 | the brute doesn't mutate | `brute-mutates` | 0 of the 1 brutes of Tester's that the case expected rose on the cell |
| G11 | a brute rises only on its soldier's cell | `cell-taken` | no brute of Tester's rose within two cells of the cell |
| G12 | bullets mutate too | `other-death-stays` | 2 of Enemy's brutes stood on the cell, where the case expected 1 |
| G13 | the mutator charges without power | `paused-without-power` | the mutator charged without power |
| G14 | only an Allied player has the mutator's power | `captured-power-moves` | the GeneticMutation power never charged |
| G15 | the bunker is as soft and frail as a soldier | `passenger-spared` | the bunker didn't keep its garrison aboard: it died |
| G16 | a swimmer mutates | `swimmer-unmutated`, played alone | 2 of Tester's brutes stood on the cell, where the case expected 1 |
| G17 | the brute looks for room three cells off | `no-room` | a brute rose beyond the tanks on every cell within two of its soldier's |
| G18 | a spy does nothing to the mutator | `spy-resets-charge` | the mutator's power was still ready long after the spy had set out for it |
| B1 | the brute's blow kills by bullets | `punches-soldier` | the soldier died by another death type than the brute's |
| B2 | the brute has no fists in the open | `punches-soldier` | the brute never hurt the soldier |
| B3 | the brute can't punch vehicles | `punches-vehicle` | the brute never hurt the tank |
| B4 | the brute can't punch buildings | `punches-building` | the brute never hurt the power plant |
| B5 | the brute has no fists aboard a fortress | `punches-from-fortress` | the fortress never hurt the soldier beside it |
| B6 | a killed flak track puts its passengers out | `dies-with-transport` | the brute outlived its transport |
| B7 | no barracks trains the brute | `trains-at-yuri-barracks` | no brute was trained |
| B8 | any barracks trains the brute | `trains-at-yuri-barracks` | the queue took brute, which the player can't build |
| B9 | the brute starts on the conscript's stance | `seeks-enemies` | with no order, the brute never hurt the soldier four cells off |
| B10 | the brute looks twenty cells far | `seeks-enemies` | the brute went for the soldier ten cells off |
| B11 | an idle brute goes for any building | `punches-building` | with no order, the brute went for the power plant |
| B12 | a brute told to move and attack passes buildings by | `punches-on-the-way` | told to move and attack, the brute never hurt the power plant on its way |
| P1 | the sensor gives no radar | `sensor-unlocks-lab` | the sensor never gave Tester radar |
| P2 | no one may build the sensor | `sensor-unlocks-lab` | the sensor was never ready to place |
| P3 | any side with a refinery may build the sensor | `soviet-refused` | the queue took napsis, which the player can't build |
| P4 | the sensor shows orders from beyond its reach | `reveals-orders` | the sensor showed the attack order of the enemy gunner beyond its reach |
| P5 | the sensor reaches no one | `reveals-orders` | the sensor didn't show the attack order of the enemy gunner within its reach |
| P6 | the hunter holds its fire | `ignores-own-targets` | the hunter and the ordered gunner never both fired |
| P7 | the sensor never lacks power | `needs-power` | the sensor still showed the attack order with Tester's plant gone |
| P8 | only a Yuri player has the reveal | `captured-sensor` | the PsychicReveal power never charged |
| P9 | the reveal's camera goes at once | `reveal-outlives-sensor` | no camera of the reveal stood where it was aimed |
| P10 | the reveal's camera sees nothing | `reveal-lifts-shroud` | Tester never saw the far plant after the reveal |
| P11 | the war miner gathers gems only | `ignores-harvesting` | the war miner never held a tenth of its load |
| P12 | the sensor sees as far as it reaches | `reveals-unseen`, played alone | Tester saw the enemy gunner, which the case needs unseen |
| P13 | a spy does nothing to the sensor | `spy-resets-map` | Tester kept the ground it had explored long after the spy had set out for its sensor |

Four cases guard what no rule decides, `cell-taken` among them beside what G11 breaks. For them a
copy of the code was broken instead, in five ways, and the case failed each time. The table's last
row was added after M4e, with a fifth such case:

| Break of the code | Case |
|-------------------|------|
| a player who has lost still gets the brute | `firer-lost` |
| the brute faces the other way | `rises-in-place` |
| the brute takes any place of its cell | `rises-in-place` |
| the search for room leaves out the cells next to the soldier's | `cell-taken` |
| a charge on its way shows as an attack | `ignores-charges` |
| a capture on its way shows as an attack | `ignores-captures` |

`occupies-no-building` failed on the rules before its fix. The sensor's crash in a paused game,
which no script can show, was tried by hand: the copy without the fix threw as the target died,
and the one with it went on drawing. An attacker's death is safe by the same check of the code,
which the trial didn't reach.

**Checks.** At `169a571`, the last commit before this report:

- `make check` (StyleCop and the analyzers, warnings as errors): no warnings;
- `make test` with the placeholder import that CI uses passes, and so do the YAML checks with the
  real import;
- the C# unit tests: the mod's 503 NUnit tests and the Metal renderer's 125, and its 223 Swift
  tests, all passing;
- `pytest`: 2,640 passed and 1 skipped in a checkout cleaned of every ignored file; the ten
  tests of the macOS dev app, which need a built engine and which CI's Linux skips, pass here too.
  Line coverage is 99% on `tools/` (7,728 statements, 24 missed) and on `tools/import/` (3,654, 8
  missed);
- `ruff check`, `ruff format --check` and `mypy --strict`: clean;
- `luacheck` on every map and script: no warnings;
- M5a's rules diff finds nothing unexplained: each key the import reads is either carried into our
  rules or named with the reason why not. It found one fault of M4e's on its way, fixed with a
  case of its own: the brute took the conscript's leave to occupy buildings, where it has no
  weapon (`6ce6903`);
- no committed shell script changed, so `shellcheck` had nothing new to read.

C# coverage is unmeasured, as in M4a to M4c: it needs a coverage collector, which is not
installed.

**Every commit.** 29 of M4e's 33 commits before this report were checked one by one in a clean
checkout: the build, the YAML and the interface checks on the placeholder import; the unit tests
where C# changed; `luacheck` where Lua did; `ruff`, `mypy` and `pytest` where Python did; and that
no file of the game's is among them. All pass. The other four, the last two of part 1 and of part 3,
were checked at those parts' tips. The three merges were built, tested and linted before they were
committed. CI's own targets, which take a warning as an error, ran at each part's tip.

**CI.** The steps of CI's mod job passed here first at each part's tip, on the placeholder import:
the code style, the packaging and script checks and `make test`. CI itself runs on the pull
requests, which merge only once it is green.

## Screenshots

The game's own frames, saved by `CaptureFrames` from a replay of each map played back under
Metal. They hold the original game's art, so they stay in `build/screens/m4e/` and are never
committed. Tester plays blue, Enemy red.

- `m4e/brute/tick-50.png`: the brute closing on an Enemy conscript; `tick-75.png`: the
  conscript thrown apart by the blow, the death animation of a brute's victim; `tick-100.png`:
  its body (`punches-soldier`);
- `tick-125.png`: the brute beside an Enemy tank, gone by `tick-150.png` (`punches-vehicle`);
  `tick-175.png`: the brute at an Enemy power plant, and `tick-200.png`: the plant blowing up
  (`punches-building`);
- `tick-225.png`: Tester's battle fortress with the brute aboard and an Enemy soldier beside it
  thrown by a blow from within, and `tick-250.png`: its body (`punches-from-fortress`);
- `tick-300.png`: a flak track with the brute aboard, and `tick-325.png`: nothing left of
  either (`dies-with-transport`);
- `tick-500.png`: the Yuri barracks at work, its eyes lit, and `tick-600.png`: the brute it
  trained, at its door (`trains-at-yuri-barracks`);
- `m4e/mutation/tick-250.png`: an Enemy conscript; `tick-275.png` to `tick-350.png`: the
  mutation's animation where it stood, in Tester's colours; `tick-375.png`: Tester's brute,
  risen in its place once the animation ended (`brute-after-animation`);
- `tick-1075.png`: an Enemy soldier that isn't human dying his own death beside a conscript turned
  by the mutation (`not-human-dies`);
- `tick-500.png`: three Enemy conscripts on the three places of one cell, and `tick-700.png`:
  three brutes of Tester's in their places (`mutates-enemy`);
- `tick-1300.png`: an Enemy tank with an Enemy conscript beside it; `tick-1400.png`: the blast
  over both; `tick-1500.png`: the tank whole, and a brute where the conscript stood
  (`versus-spares-vehicle`);
- `tick-1900.png`: a battle bunker and a flak track, each with a conscript aboard, in the
  blast; `tick-2000.png`: both whole, and a brute beside them from the conscript that stood in
  the open (`passenger-spared`);
- `tick-2200.png`: a conscript still under its parachute beside the blast, which leaves it be
  (`parachutist-spared`);
- `tick-3050.png`: a brute rising beside the tank of Tester's that stands on the dead
  conscript's cell (`cell-taken`);
- `m4e/mutation-swim/tick-3720.png`: tanks on every cell within two of a dying conscript's
  (`no-room`); `tick-3840.png`: an Enemy conscript on the shore with a SEAL swimming off it,
  `tick-3860.png`: the SEAL dying its swim death as the mutation's animation begins over the
  conscript, and `tick-3940.png`: the brute rising on the shore, and none in the water
  (`swimmer-unmutated`); `tick-4600.png`: the genetic mutator (`captured-power-moves`);
- `m4e/reveal-final/tick-130.png` to `tick-150.png`: the sensor beside the construction yard, and
  a dashed red line from the enemy gunner within its reach to its target, with a mark at the
  target's end, while the ally's and Tester's own gunners attack without one; `tick-160.png`:
  that gunner gone, and its line with it (`reveals-orders`);
- `tick-330.png` to `tick-370.png`: the same line over the black shroud, from a gunner that Tester
  can't see (`reveals-unseen`);
- `m4e/radar/tick-160.png`: a base with power, its psychic sensor at work and the radar's map on the
  sidebar; `tick-410.png`: the same base once its power plant is gone, the map covered
  (`psychic-reveal.md`, the sensor's row on power). A replay's observer always sees the map, so
  these two come from a live game, saved by a scratch copy of `CaptureFrames` that isn't committed.

## Independent review

The `code-reviewer` agent read the branch four times, each time with fresh context, against
CLAUDE.md's quality bar and the engine's own source, and the last reviewer twice more after its
findings were fixed.

**First review** (`a61cce8..e9f2183`, the nine commits before the test maps): changes required,
one finding blocking, nine to fix, one nit and two to confirm privately. Each was fixed, in the
commits named:

| # | Finding | Fix |
|---|---------|-----|
| 1 | **Blocking.** Upstream's rocketeer inherits `^Infantry` and so the brute's and the mutation's death animations, which the rocketeer's image lacks: a rocketeer punched to death on the ground, as it takes off, would crash the game, and a mutated rocketeer would give its brute a whole cell | the rocketeer drops both `MutatesOnDeath` and the grant of `human`; `^NotHuman` names its condition so a soldier without the grant still loads with it; a new lint, `CheckDeathAnimations`, refuses an image that lacks a death animation its actor may play, which the engine's own check, reading the name as a prefix only, let pass; a soldier filling its cell holds no sub-cell of it; `brute.md` corrected (`8405a7b`, `b1b4150`) |
| 2 | The `Crushable` removal row could remove the trait from a soldier and from the soldier it inherits, which stops the rules loading (D-083) | a `[[flag_inherit]]` row and `^Uncrushable`, which switches `Crushable` off as `^NotHuman` switches off the grant of `human`; the removal rows' `list` key, which only that row used, is gone with its tests (`0e112de`, in part 1 as `d209024`); the import was checked privately for such pairs |
| 3 | An order to plant a charge or to capture shares the attack's line colour, so the sensor showed such an order as an attack | the sensor skips the activities that derive from the engine's `Enter`, as planting a charge and capturing do (`b1b4150`, D-094) |
| 4 | The genetic mutator copied the dominator's building block | both inherit `^YuriSuperweapon` (`bd0142b`) |
| 5 | The mutation built its palette's name on each frame | built once (`b1b4150`) |
| 6 | A `SearchRange` past the map grid's `MaximumTileSearchRange` loads, then throws in the middle of a game | a new lint, `CheckMutationSearchRange`, which reads the grid's limit from the mod's manifest (`8405a7b`) |
| 7 | `MutatesOnDeath` had no guard for a soldier killed out of the world, as a passenger is | the guard `SpawnActorOnDeath` has (`b1b4150`) |
| 8 | The sensor looked up each node's attack traits each tick, and dashed a line across the map from end to end each frame | each kind of unit's attack colours are looked up once (`b1b4150`); only the dashes on the screen are drawn (`bd0142b`) |
| 9 | A Python test's check of what a missing `[CombatDamage]` reports had been loosened | it pins the one report, the camera's, and that no warhead is reported (`b4cf862`) |
| 10 | Three places where the notes and the code disagreed | the notes and a comment corrected: the orders are gathered each tick; the art's file names come from upstream's pattern, not the import; a moving soldier's cell is the one it enters (`b1b4150`) |
| 11 | Nit: the AI's units protected the dominator but not the mutator | added (`bd0142b`) |

The two to confirm were checked privately against Wenbo's files, with booleans
only: the fists' numbers are placeholders of ours, and the mutator's mode as his files set it.
Neither changed the code; the import reports a set of files that selects the mode that isn't
built (D-090).

**Second review** (`a61cce8..b1b4150`, with the rest of the first review's fixes still in the
working tree): changes required, one finding blocking, nine to fix or answer, and the size of
the PR. Each was fixed or answered, in the commits the table names:

| # | Finding | Answer |
|---|---------|--------|
| 1 | **Blocking.** The sensor tells an attack by its line's colour, and the engine draws a harvester's lines in that colour too: every enemy war miner gathering ore within the sensor's reach was shown attacking its ore, and returned by `RevealedAttackers` | the sensor leaves out `FindAndDeliverResources`, the harvester's own activity, as it leaves out `Enter`; the new case `ignores-harvesting`, an enemy war miner gathering ore beside the sensor, failed on the code before the fix and passes on it (`e050972`, D-094) |
| 2 | The death-animation lint never read a map's own rules: the engine checks a map's own sequences against the mod's rules, and a map's own rules with passes that can't see sequences | the lint is a map pass too, which reads a map's rules against its sequences; a break map that gave the rocketeer the brute's death animation in its own rules fails `--check-yaml` with the lint's error, and no committed map does (`de49f20`) |
| 3 | An image the sequences don't define stopped the whole lint, since the engine throws when asked for its sequences | such an image has no animations to lack and is passed over, with tests (`8405a7b`) |
| 4 | Upstream's swimmers, the SEAL and Tanya, keep their `Ground` target type in the water, so the brute's blow and the mutator's blast reach them: one the brute killed played the brute's animation over the water, and one the blast killed raised a brute on the nearest land | a swimmer dies by its swim death to either and doesn't mutate (D-099), and the new case `swimmer-unmutated` kills one on a patch of water flooded into the mutation map (`de49f20`) |
| 5 | Each line starts where its attacker stands, above the shroud, so it shows an attacker the sensor's owner can't see; no row said whether that was meant | it is: the sensor sees past its owner's sight. The note's row says so, and the new case `reveals-unseen` checks it, with a sensor whose sight the map pins below its reach (`e050972`) |
| 6 | The `SensorsSight` row set the reach for finding cloaked units of every actor that has it, units as well as the sensor | the row reads buildings only, and units keep their hand-written reach, since their sensors need a flag of their own that no row reads yet; a test pins the committed table (`7f47ed6`, D-093) |
| 7 | The `NotHuman` and `Crushable` rows give a soldier's template to the soldiers that inherit it in our rules, whatever their own sections say | as every key the importer writes does (D-083); the notes now say so, the import was checked privately for such pairs, and M5's rules diff finds any soldier whose own section says otherwise |
| 8 | A mode flag that was missing or not a boolean counted as the explosion mode, without a word | such files keep the hand-written blast, as files of the cell mode do, and the import says which it was, with five new tests (`7f47ed6`, D-090, D-096) |
| 9 | The brute keeps the conscript's `TakeCover`, and no row reads a flag that keeps a soldier from going prone | no row of the import reads that flag yet, for any soldier: a known gap, below, for a later milestone's rows of infantry |
| 10 | Four places where the notes or a map's header didn't match the code: the template of a soldier's numbered death animations, how `punches-soldier` checks its victim's death, `Dashes.Along`'s bounds, and the mutation map's list of cases | each corrected (`de49f20`; `bd0142b`; the notes) |
| 11 | M4e adds about 4,260 lines of code and tests, past §7a's ~3,000 | M4e goes in as three stacked PRs ("Pull requests") |

**The frames** found one more, which neither review had: the sensor's lines were never seen.
They are measured in the screen's pixels and drawn with the screen's renderer, but the trait
returned them to the world's pass, which draws in the world's pixels into the world's own
buffer. The first frames of the reveal map show the attacks under way and no line. They are now
annotations, as the engine's own order lines are, and the new frames show them (`e050972`).

The first review's fixes also went to the local Qwen as a bug hunt (2059): its one finding, a
lookup of an actor by its lowercased name, didn't hold, since the engine keys actors by their
lowercased names (`Ruleset.cs:126`), as `EjectOnDeath` looks them up.

**Third review** (`a61cce8..b4cf862` with the second review's fixes still in the working tree):
changes required, four findings blocking and eight not.

| # | Finding | Answer |
|---|---------|--------|
| 1 | **Blocking.** The sensor gathers the orders once a tick and draws them each frame. In a paused game an order still acts, so the mutator could kill a target between two frames, and asking for its place would end the game | a dead attacker and a target that is no longer valid are skipped as the lines are drawn; tried by hand with and without the fix (`e050972`) |
| 2 | **Blocking.** The swimmers' rules made `make test` fail: two commandos inherit the swim suit and take it off again, so they asked for a condition that nothing grants | they ask for `human` alone (`de49f20`, D-099) |
| 3 | **Blocking.** `reveals-unseen` couldn't pass: the gunner was told to attack a neutral one, at which its weapon may not fire | the map gives that gunner a weapon that may (`e050972`) |
| 4 | **Blocking.** The notes and the report spoke of checks that had not been made yet | each has been made since, and the text says which |
| 5–12 | Two rows and two comments that said more than was shown, two gaps in the dashes' tests, a condition in the importer that needed a name, two commit messages, and two documents behind the branch | each fixed (`7f47ed6`, `e050972`, `de49f20`) |

**Fourth review** (`a61cce8..91d31e7`, all of it committed): changes required, four findings
blocking and ten not.

| # | Finding | Answer |
|---|---------|--------|
| 1 | **Blocking.** A brute never went for an enemy by itself, though its note said that it did: the conscript's stance holds it where it stands, and its fists reach one cell | the dogs' stance and a reach to look from the game's files; the case `seeks-enemies` (`95abb0a`, D-092) |
| 2 | **Blocking.** The guard for a firer who has lost had no case, and the reason given was wrong, since a script can end a player's game | `firer-lost` (`041ad10`) |
| 3 | **Blocking.** The sensor's spy row named cases that don't exist, and the mutator's had none | `spy-resets-map` and `spy-resets-charge` (`0d9458e`, `041ad10`) |
| 4 | **Blocking.** The paused game was called tried before the trial had run | it had run when the row was committed (`cb3c3c4`) |
| 5 | Where the files lacked a key or a section, five kinds of import rows skipped it without a word | each says so (`65eea7d`) |
| 6 | No case checked the brute's place and facing, the nearest cell, or that none rises without room | `rises-in-place`, `no-room`, and a stricter `cell-taken` (`041ad10`) |
| 7 | The two new death types had no death cry, and free no crew of a building | the cries were added (`cfc28e1`); the crews wait for M5, and the brute's note says so |
| 8 | The sensor's note tied the radar prerequisite to power | corrected (`cb3c3c4`) |
| 9 | Nothing tested that a planted charge shows no line | a script can now give the order of a player's click, and `ignores-charges` uses it (`0d9458e`, D-097) |
| 10–14 | Notes naming a script that isn't in git, two older maps behind the side's new types, a tooltip that didn't mention the radar, a power without an order name of its own, and the merge with M4d | each done (`90d76b6`, `abde6d3`, and the merges) |

**The same reviewer once more** (`cb3c3c4`): everything that blocked was fixed; two things were to
be done before merging, and three small ones beside them.

| # | Finding | Answer |
|---|---------|--------|
| 1 | The `GuardRange` row changes how far every type with that key looks for an enemy, and only five maps had been played with it | every map is played on the whole stack, at M4g's tip. The three that the review and this report first named, `guardian`, `bunker` and `boris`, pass on part 3 already, but they don't test the row |
| 2 | No case checked that a brute told to move and attack goes for the buildings on its way | `punches-on-the-way` (`c899b2c`) |
| 3–5 | A wrong reason in D-097, two sentences of the brute's note, and a list of the side's types in `yuri-only` that left some out | corrected (`246bd68`, `c899b2c`) |

Its summary:

> Reviewed at `91d31e7`, and again after the eight commits up to `cb3c3c4`. M4e adds the genetic
> mutation, the brute, and the psychic sensor with its reveal. The C# is sound: I found no
> determinism problem, no state that needs syncing, and no mishandled death, capture or change of
> owner. All four blocking findings of the first review are fixed. Three of the fixes have map
> cases that fail without them. The fourth, a crash in a paused game, was reproduced without its
> fix and not with it. The importer now says which key or section it couldn't find, and the new
> method that gives a unit a player's click order picks the order as the engine does. Two things
> were still open at this review. The new `GuardRange` import row changes how far every type that
> has the key looks for an enemy, but only five maps had been played with it. And no case checked
> that a brute told to move and attack goes for buildings. What else I found is wording in notes
> and comments. I ran the Python tests (2353 passed), ruff, mypy and luacheck. The build, NUnit,
> map and break results are the author's runs, whose logs I read.

**Its last word** (`169a571`): nothing in the code blocks. It asked for two sentences of this report
to change, on what the merges wait for and on when to import again, and for some ten smaller
corrections to it, all of which have been made.

> I read what came after `cb3c3c4`, up to `169a571`, and found no defect in it or in how the
> merges were resolved. Both points I had left open are answered: a brute told to move and attack
> now has a case that fails without its rule, and the three maps I named as most at risk from the
> new `GuardRange` row pass. Nothing in the code blocks the three pull requests, on the condition
> that every self-checking map passes once on the whole stack before any of them is merged.

### The pull requests' reviews

On 18 and 19 December 2026 each of the three pull requests was read once more by a reviewer of its
own. Part 2's was approved; parts 1 and 3 needed changes. The branches were pushed by then, so the
answers go up with those to the rest of the stack, in pull requests of their own on top of it.

| Part | Finding | Answer |
|------|---------|--------|
| 1 | A soldier whom vehicles can't crush was proof against the battle fortress too, though ModEnc has that one crush all but what resists it by a flag of its own | Every soldier is in the fortress's crush class as well, and a row of the import takes out who has that flag; `crushes-any-soldier` on the fortress's map (D-092) |
| 2 | The notes said that a rocketeer never stands on the ground and that its image has no death animation | Both corrected: a hospital's landing pad takes it down, and it leaves its husk as after any other blow |
| 2 | A test of the missiles' import no longer looked at what the import says of them | It names the two lines |
| 2 | The notes cited a script that isn't in git | They point to this report's tables |
| 2 | `paused-without-power` couldn't tell a charge that waits for power from one that ran on | It also checks that the power isn't ready as soon as a new plant works |
| 3 | `GuardRange` makes a type look less far than its weapon reaches where the number is the smaller one | Kept: so it is in the original (ModEnc), whose limit of 16 cells the import now has too |
| 3 | A brute that guards a unit, or walks to a rally point, goes for buildings as one told to move and attack does, since the engine moves both by the same activity | Said in the rules, the note and D-092; `punches-on-guard` |
| 3 | This report claimed that three maps tested that row, and that no row of the import stays silent | Both corrected |

## Delegation

Eighty-nine tasks went to the local models for M4e: 2001 to 2089 (2038 unused) on the runner,
at the highest effort each model offers, and one, `m4e-1`, to Qwen3.5 122B on the three Macs
joined as a cluster:

- Qwen4 35B-A3B with a 131K context on the first MacBook Pro, this one: 12, the whole files and
  the hard reasoning;
- Gemma 4 26B with 8K on the Mac mini: 27, the mechanical drafts and proofreads;
- Qwen4 35B-A3B with 8K on the second MacBook Pro: 49. While another model was loaded there, LM
  Studio's memory guard held our prompts for a while (2032, 2033, 2037), and refused one six
  times (2054), which moved to the first MacBook Pro.

What they did:

- **Studies, 9** (2001 to 2009): the engine's code that the notes lean on: the powers that
  spawn an actor, grant a condition and strike from orbit, the power manager and the bot's use
  of powers; how a selected unit's order lines are walked and how a unit's attacks keep their
  targets; how a warhead spreads its damage; and the path a soldier's death takes to a new
  actor. Each was read against the code before a note used it.
- **Drafts, 53.** The code behind the stubs: the dashes and their renderable (2010, 2012), the
  power (2011), the scripting calls (2013), the mutation (2014), the sensor's trait (2015); the
  importer's rows of other sections (2016, 2017, 2021); the rules of the brute, the mutation,
  the mutator and the sensor (2018 to 2020, 2022). The three maps' cases, one task a case, from
  a spec that gave the head, the cells and the case's steps (2024 to 2037, 2039 to 2051, 2053),
  after a draft of the whole mutation map (2023) whose answer failed validation: its head's
  helpers and cells were kept and fixed, and its cases redone one by one. After the first
  review: the death-animation lint (2054) and its tests (2055), the search-range lint's tests
  (2056), and the dashes kept to the screen (2057) with their tests (2058). After the second
  review: the lint's tests of an image the sequences don't define (2064), the import's handling
  of a mode flag that is missing or isn't a boolean (2067), a test that the committed table
  gives the sensors' reach to buildings only (2068), and the cases `reveals-unseen` (2069) and
  `swimmer-unmutated` (2070). After the third: two more cases of the dashes' tests (`m4e-1`).
- **Checks, 27.** Reviews of the maps and of new cases (2052, 2065, 2075, 2078) and bug hunts
  in the review fixes (2059, 2076), none of whose fifteen findings held, each checked against
  the code, though one led to a clearer test name (2076); three checks, of the render fix
  against the engine's code (2072), which agreed with each point of mine, of the known gaps
  against the notes (2063), all twelve of whose verdicts were right, and of the sensor's note
  against its code (2087), which found the note silent on a few of the code's finer points and
  no contradiction; and eighteen proofreads of the commit messages, the notes, the
  decisions, the report and the PR bodies (2060 to 2062, 2066, 2071, 2073, 2074, 2077, 2079 to
  2086, 2088, 2089), most of whose points I used, in my own words where their rewordings named
  the wrong thing.

**Outcomes.** Of the 53 drafts, 48 were accepted with edits and two unedited (the mutator's
building, 2020, and the dashes' two cases, `m4e-1`); two were kept in part (the whole map's head,
2023, and the death-animation lint's tests, 2055, most of whose actors lacked sprites, so that their
cases passed with nothing checked: my spec's wording invited it); one was rejected (2050, the charge
without power, whose two rounds both passed the case the moment the power fired), and I wrote that
case myself. Each draft took one round of review but 2050's two. Each draft in a commit is named by
a `Delegated-To` trailer.

**Share of lines.** By `tools/llm/delegation_share.py`, as M4f has it, which counts a line of the
code as drafted when the commit that last changed it names a task whose draft holds the same
line: 1,128 of the 2,897 lines of code and rules (39%) and 252 of the 844 lines of unit tests
(30%) started as local-model drafts. By kind: 547 of 1,358 lines of Lua (40%), 412 of 615 of C#
(67%), 64 of 228 of Python and TOML (28%), 105 of 302 of the mod's YAML and Fluent (35%), and none
of the 394 of the test maps' YAML. That is short of the 70% target. The rest is of four kinds:

- **the core tests,** which CLAUDE.md §8 has me write: the importer's, the dashes', the
  mutation's, the sensor's and the power's rule checks;
- **the maps' heads and the fixes to their cases:** each head's cells and helpers, written
  before the cases were specified, and the edits review made to the cases;
- **rules, the maps' rules and the import rows,** whose pins, prerequisites and rows I checked
  privately against Wenbo's files, which no local model may see;
- **the fixes of the last two reviews,** eleven small commits with nine cases, each of which needed
  the whole history of its finding.

**Failure patterns,** most frequent first, counted in drafts (one draft may show several):

1. Comments that misdescribe the code: about thirty drafts, one describing another case and one
garbled. 2. Form: declaration forms, concatenation, lines past 120 columns, a braceless
`if`/`else` inside a loop, four copied blocks where one helper serves (about fifteen). 3.
Leftovers: unused locals and usings, a check that could never fire (nine). 4. The wrong actor:
a victim or a target of another type, one that doesn't exist, or another case's gunner reused
(four). 5. Checks that can't fail: a wait that held at once, a case passed the moment the power
fired, an inverted check, cases with nothing to check, a guard that couldn't trigger and would
have crashed in its own failure text (five). The breaks are there to catch these, and the
review of each draft did.

## Known gaps

- **The mutator's other mode,** a lethal blow to each soldier in a square of cells, isn't
  built; the import reports a set of files that selects it (D-090).
- **What only the screen shows:** which death animation a soldier plays (the brute's victim's,
  the not-human soldier's first one, the mutation's in the colours of the soldier's killer), the
  sensor's dashed lines and its radar map. A script can't read any of them; the screenshots show
  them.
- **What no break of the rules can show:** the sensor leaves out allies' and its owner's own
  units, drops a dead unit's line, and shows orders, not targets a unit takes up on its own
  (`ignores-own-targets`, whose break only shows that the case can't pass while the hunter holds
  its fire), nor a harvester gathering ore (`ignores-harvesting`, which failed on the code before
  the fix); and a brute takes another place of its cell when its soldier's is taken
  (`sub-cell-taken`). Each has its case, which passes; the code wasn't broken to try them, as it was
  for the four cases above.
- **A row of the sensor's note that a case covers in part:** `reveals-unseen` tries an attacker under
  the shroud but none under the fog or cloaked, over which the lines are drawn alike. A capture,
  which `ignores-charges` doesn't try, has had a case of its own since, `ignores-captures`.
- **Guards that no rules of ours reach,** which neither a map nor a unit test can show, since
  the traits need a world: a soldier killed out of the world by the mutation's death type,
  which never happens to our passengers, since a carrier's passengers die with no death type at
  all; and a victim that fills its cell, where every soldier of ours shares one. The review asked
  for each, and the code reads plainly.
- **Not in a map:** the brute crushed or taken by a controller as the game's files say (the
  import writes both, a map can't know whether it did, and the importer's tests cover the rows);
  a brute under mind control (M4b's controller cases cover every soldier); a brute that dies
  mid-punch, whose blow lands at once; a rocketeer that the blast or a brute catches on the
  ground, as it takes off or while a hospital heals it, whose rules drop both deaths and the
  mutation (the death-animation lint refuses an image that lacks one its actor may play); the mutator destroyed
  as its power fires, when nothing is in flight, since the blast lands as the power is used; the
  sensor finding a cloaked unit (upstream's trait, only its reach imported).
- **A building that a brute punches down** frees no crew, where one that an explosion or a bullet
  destroys does: upstream's buildings answer only those two. M5's work on crews looks at every
  death type.
- **The brute's voice** is the conscript's until M5 maps the soldiers' voices.
- **The sensor's warning** of an enemy nuclear missile aimed within its reach waits for M5's
  superweapon warnings.
- **Flags the import doesn't read yet:** the one that keeps a soldier from going prone, so a
  soldier of ours goes prone or not as its hand-written rules say, and the one that gives a
  unit sensors, so units keep their hand-written reach for finding cloaked units; both belong
  to a later milestone's rows of infantry and vehicles.
- **The AI** trains brutes and builds one sensor, but fires neither power until M5 tunes the AI
  for each side.

## What waits on you

Nothing for now. The PRs merge in order once three things hold: M4d and M5a are on `main`, CI is
green, and every self-checking map has passed on the whole stack, at M4g's tip. CI can't show the
last, since it has no game files; M4g's report will. After part 1 and again after part 3,
`make import` has to run.

## Pull requests

M4e goes up as three stacked PRs, since its code came to more than the 3,000 lines at which
CLAUDE.md splits a PR, and a split in two would have left the second part just past that limit.
The counts are changed lines, added plus removed, merges left out; the test maps' `map.bin` files
are left out too.

| Part | Branch → base | Commits | Code, tests, test maps and rules | Docs |
|------|---------------|---------|----------------------------------|------|
| 1 | `m4e-1-mutation-mechanics` → M5a's part 3, `m5a-3-fifth-review` | 11 | 1,975 | 682 |
| 2 | `m4e-2-test-maps` → part 1 | 6 | 2,526 | 99 |
| 3 | `m4e-mutation-reveal` → part 2 | 17 | 1,048 | 989 |

Part 1 holds the design notes with D-090 to D-097, the importer's new rows, the support power
that detonates a weapon, the mutation, the sensor's trait and its dashed lines, and the rules
of the brute, the genetic mutator and the psychic sensor, with the AI's lists; it merges M5a,
whose importer changes share files with part 1's, and adds the mutator and the sensor to M4d's
crew check. Part 2 holds the three test maps and the first independent review's fixes, with
D-098; part 3 the later reviews' fixes, with D-099, and this report. Each part builds on the one
before and merges it, so the three are meant to be merged in order. `make import` has to run after
part 1 and again after part 3, since both change the import's rows, and `make` only checks that the
imported files are there, not that they are new. Part 3 also mends what part 1's sensor draws: its
lines don't show before it.

## Next

M4f and M4g follow, each stacked on the one before. M4's acceptance is checked at the end of M4g,
once the side is whole (D-081). M4e leaves to M5 the bot's use of the genetic mutator and the
psychic reveal, with the tuning of each side's bot; the mutator's other mode waits until a set
of files that selects that mode is in use (D-090).
