# Design: the faithfulness harness (`tools/fidelity/`)

PLAN.md's M5 asks for a harness that shows our skirmish's numbers are the original's: a rules
diff over every actor and weapon, combat checks that time duels against the original's formulas,
and a report, `docs/reports/fidelity.md`. Part of the M5 plan in [m5-skirmish.md](m5-skirmish.md):
M5a builds the rules diff and the report, M5b the combat checks.

## The trap: a report about Wenbo's numbers that states none (D-130)

The diff compares our values with the ones the importer reads from Wenbo's files, so any listing
of mismatches with values in it is a listing of his values, which CLAUDE.md §1 keeps out of git
and D-130 out of commit messages, PRs and chat too. A listing without values still says what
his files hold: a row naming one of his types with a key says his section has the key, and a
`match` on a field our rules write by hand gives its value away. So the harness writes two outputs:

- **The committed report**, `docs/reports/fidelity.md`: the method, and tallies over the whole
  comparison, per verdict and per verdict an explanation replaced. No type, field, key or value.
- **The private output**, under `generated/fidelity/` (git-ignored, refused by the pre-commit hook): the
  listing of every finding with its names, values and the INI section and key each came from;
  the explanations that pair one of his types with a key or field (`explained.toml` there); and
  the combat checks' measured and expected times.

A finding is one object whose public view is its verdicts alone (`Finding.public()`); the
committed report's renderer takes only that view, and a unit test feeds it findings whose names and
values are sentinels and checks none appears. The committed `tools/fidelity/explained.toml` holds
only families of the format's keys, as names and patterns written from its public documentation,
never a list of what his files hold; a reason never states a value either ("the bot's YAML gives
the AI its own build time", not the time).

Rejected: a committed per-type listing without values (it says which keys his sections hold); one
report with values, kept git-ignored (the PLAN asks for a committed report, and a reviewer needs
it in the PR); rounding or banding the values (still his numbers); hashing them (a hash of a small
integer is a lookup away from the integer).

## The rules diff (M5a)

### Three views of a type

1. **The original's**, through the importer: `rules_from_ini.import_with_art`, which the importer's own
   command runs too, gives the actor and weapon trees the import writes from the extracted
   `rulesmd.ini` and `artmd.ini` with the mapping table. So the diff compares exactly what the mapping
   says each key becomes, with the importer's tested conversions, and no step of the import can be
   left out of the comparison (D-131).
2. **Ours, as the engine sees it**: `./utility.sh yr --effective-rules-json` (a new command in
   `OpenRA.Mods.YR`) loads the mod's rules the way the game does, imported values included, and
   prints every actor's traits with every field as the engine parsed it, defaults included, and
   every weapon with its warheads. A value set in YAML and then overridden, removed through an
   inheritance (D-083), or dropped because the trait key differs shows up here and nowhere else.
3. **The game's sections, key by key**: every key of the sections the diff answers for ("What it
   covers"), set against the importer's own record of the keys it used ("Unused keys"), and every key
   of the import's rows that those sections leave out ("Left out").

### `--effective-rules-json`

Output, one JSON object:

```json
{
  "actors": {"tsoldier": {"Health": {"HP": "1234", ...}, "Armament@primary": {...}, ...}, ...},
  "weapons": {"tgun": {"fields": {"ReloadDelay": "37", ...},
                      "warheads": {"Warhead@1Dam": {"$type": "SpreadDamage", "$fields": {...}}}}}
}
```

- An actor's trait key is its trait's name (the info class's name without `Info`) and, for a
  named instance, `@` and the instance name: the key the YAML gave it.
- A field is every field `FieldLoader` loads for that info (`FieldLoader.GetTypeLoadInfo`), named
  as in YAML. A value is `FieldSaver.FormatValue`'s text, except that a dictionary is a JSON
  object of formatted keys and values, so `Versus` compares armour by armour; and an object the
  engine loads from a node of its own, a hit shape or a projectile, is written as a warhead is,
  `{"$type": …, "$fields": {…}}`, so its fields compare one by one. The `$` keeps such an object
  apart from a dictionary, whose keys are names of the rules. A set (`BitSet<>`, `HashSet<>`) is
  a JSON array of its members sorted ordinally, compared as a set: the engine prints a bit set in
  the order its members were first allocated anywhere in the rules, which says nothing about the
  field.
- A trait that can have a condition (`ConditionalTraitInfo`) also has `$enabled`: `True` if it is on
  while nothing grants one. The command asks the condition itself: the engine's own answer,
  `EnabledByDefault`, stays false in a trait that hides the engine's check of the rules by one of its
  own. The combat checks ask `$enabled` which armaments a unit has when it is made.
- A weapon's warheads pair, in order, the `Warhead*` keys of the weapon's merged YAML with the
  `WeaponInfo.Warheads` list the engine built from them; a count that differs is an error, not a
  guess.
- Abstract actors (`^…`) are not in the ruleset, so not in the output.

Rejected: merging the YAML in Python (the engine's inheritance, removals and defaults are the
point); `FieldSaver.Save` whole (its dictionaries are lines of text meant for documentation).

### Verdicts

| Verdict | Meaning |
|---|---|
| `match` | our value is the original's: the one the import writes, or the one the original reads where a section leaves the key out |
| `overridden` | our value isn't the one the import writes: something after the import changes it; or other countries may build a type by ours than by the game's rules |
| `lost` | our rules have no such trait, warhead or field for a value the import writes, or for an ability that a flag leaves the type |
| `left-out` | a section leaves a key out, and our rules say something else there than the original reads |
| `unapplied` | a section has a key that a row of the mapping reads, but the import didn't use it: our actor or weapon lacks the place it goes to, or the row isn't for types of that section's list. A row for some actors alone leaves its key `unmapped` in every other section |
| `unmapped` | a section has a key that no row reads in a section of its kind; one finding for each kind and key, with the number of sections |
| `unmatched` | a type of the game's lists with no actor of ours, or a weapon section (one with a `Warhead` key) that fills no weapon of ours |
| `unconverted` | a value the importer kept (its summary's `kept`): it didn't convert, or has no place |

The first three come from each leaf the import writes: an actor's trait field, a weapon's field, a
warhead's field, one armour of a `Versus`. A weapon's `-Warhead…` key is a `match` when the warhead is
gone and `overridden` when it remains; a removed field can't be seen, since it loads at its default.

### Unused keys

The importer records a key (`ImportSummary.use`) where it takes it into account: it wrote what the key
says, found that our rules say it already, or reported why it couldn't. Each other key of a section the
diff answers for is a finding: `unapplied` where a row of the mapping reads it in that kind of section,
since our rules then lack the trait or the warhead it goes to, or the row isn't for that section's list,
and `unmapped` where none does. A row for some actors alone reads its key in their sections only, so the
key is `unmapped` in every other, where a family of explanations can answer for it. A key that a row
names by its start, a gattling's `Stage1` and so on, is one that the row reads.

Rejected: a list of the keys the importer reads, kept beside its code, which was tried first. It called
a key read whatever became of it, so a type's power, a removal's flag or a weapon's whole warhead could
go unread without a finding.

### Left out

A key that a section leaves out is read by what the mapping says of it, for the `[[actor]]`,
`[[removal]]`, `[[weapon]]` and `[[damage_warhead]]` rows. The import writes nothing for it, so our
rules keep what a template, a hand-written block or a counterpart of another side gave them, whether by
hand or by the import of the counterpart's own section (D-083).

- A row with a `default`, what the original reads for a missing key by the format's public
  documentation, compares our value with it: a `match`, or `left-out`.
- A row without one, whose documentation gives none or whose default depends on other keys, is
  `left-out` wherever our rules, and not only the engine's default, set the field. The rules asked are
  those with the import merged in (`--rules-json --with-imported`), since the hand-written ones alone
  don't show a value that a type keeps from an imported counterpart.
- Neither kind asks about a field that the import wrote from another key of the same section, as two rows
  may fill one field: the comparison of what the import writes answers for it.
- A removal row names the `lists` whose types have its ability where their sections leave the flag out;
  one with a `default` instead takes the ability away there, as the original gives it to nobody without the
  flag. Where a section has the flag, its word counts for a type of any list. Ours has the ability too
  (`match`), or it is `left-out` or `lost`. A flag alone doesn't settle it, because a removal that the
  import writes for a counterpart reaches the types that inherit it, whatever their own sections say.

### Who builds a type

No row of the mapping reads what lets a country build a type: ours say it with prerequisites, and the
game's rules with a level and the countries that a type's section names (D-219). `builders.py` compares
the two by what comes of them, for each type of the lists with an actor of ours. By the game's rules, the
countries that may build it are those that `mission_rules.Builder` lets, at the highest level that a
skirmish has (`[MultiplayerDialogSettings]`; where the rules name none, no level is too high). By ours,
they are the countries that can have each prerequisite that our player gives by the country
(`ProvidesPrerequisite` with `Factions`), and that have none that the type must lack. Whatever else it
needs, a building or a level, a player of any country can have. A type that ours never let anybody build,
being `~disabled` or without `Buildable`, is built by nobody. The same countries are a `match`, and others
`overridden`, which only a private entry, naming the type and `Buildable.Prerequisites`, can explain.

Rejected: comparing the names that each side asks for. Ours name buildings where the game's rules name
levels and countries, so no two would agree, and among an entry for every type a wrong country would go
unseen.

### Explanations

`match` is the only verdict that needs nothing. Every other finding is either fixed or matched by an
entry of the explanations, committed or private, which turns it into `explained` with the entry's
reason. An entry names its `verdict` and at least one of `subject` (an actor, weapon or type; for
`unmapped`, the kind of section), `path` (`Trait.Field`, dotted further for a dictionary; a trailing
`.*` takes every path below it) and `key` (an INI key name); `subjects` and `keys` list several names
one reason covers. An entry that names only its verdict is refused, since it would also cover findings
nobody has looked at. So is one that names only what all its verdict's findings share: the kind of
section for `unmapped`, which must name a key, and the `Warhead` key for `unmatched`, which must name a
subject. A key may be a pattern, `*` standing for any text, and matches ignoring case, as the diff
counts keys. A key of `*` or a path of `.*` alone is refused too, as it names every one. The
committed families take no key that a row of the mapping reads, nor two of them the same one, which
tests check: were the row to go, the family would hide it. The keys that the import reads for a few
types only (`Image`, a weapon's `Speed` and the keys that name a unit's weapons, for a gattling's stages
and a few others) have a family for the rest, whose reason says what it reads them for.

A committed reason says what in our rules stands for a family's keys, not that the two agree: nothing
compares a key that no row reads. Where they are to be compared or imported, it names the part of M5
that does it.

An entry that explains nothing is itself reported (`stale`), and so is each name of an entry's lists
that matches nothing. Only the `keys` of an `unmapped` entry may go unmatched, since such a list is a
family written from the format's documentation (D-130): it goes stale as a whole. So the files can't
rot. The command exits 1 while any finding is unexplained, and 2 when an input can't be read, the
engine fails, an explanations file given doesn't exist, or a write fails.

Values compare after normalising both texts (`normalize.py`): whitespace trimmed; `XcY` lengths
to world units (`-1c512` is -1536: the sign covers the whole length); integers by value;
`true`/`false` in any case; comma lists item by item, in order, except against a set's members;
anything else as text.

### What it covers

The diff answers for four kinds of section of the game's rules:

- the section of each type in `InfantryTypes`, `VehicleTypes`, `AircraftTypes` and `BuildingTypes`
  that has an actor of ours;
- the section of each support power such a building names;
- the section of each weapon of ours, the ones that the import makes for a gattling's stages included;
- the section of the warhead such a weapon names. A warhead may share its section with a country or a type
  of the same name; that one's keys then count with the warhead's.

### What it doesn't cover

- **the other sections**: projectiles, countries and sides, `[General]`, `[CombatDamage]`,
  `[AudioVisual]` and the rest, and the art rules, but for what the import itself reads of them (a
  missile's flight, a controller's overload, a building's size). M5c compares the countries and the
  projectiles' speeds; `[General]`'s and `[CombatDamage]`'s values land with the mechanic each belongs to;
- **what no row of the mapping reads**, whose reasons are the families of `explained.toml`. What a type is
  and can do (can it be crushed, bombed, promoted) is most of it, and which weapon a unit fires and
  what builds what. M5c compares both, the second as relations between names (D-080). Who may build a
  type is compared by "Who builds a type", above;
- **an actor or a weapon of ours that no section describes**: a name of upstream's or a helper of the
  engine's. Nothing lists them; M5c does, with the armaments;
- **a key left out of the rows that "Left out" doesn't name**: a spawner's, a support power's, a factory
  plant's, the reactor's, a leap's and the `[[flag_inherit]]` flags. The import keeps our value there without
  a word. It says so of a controller's weapon, of a warhead's `Verses`, and of each key that a row reads in
  `[General]` or `[CombatDamage]`, a missile's and a blast's among them. M5c gives each row its default;
- **an inheritance the import adds** (`[[flag_inherit]]`): its key counts as used, but the engine's
  output has no inheritance to compare (D-131). No pass reads those flags yet.

### Interfaces

```
tools/fidelity/
  effective.py      load_effective(repo_root, *, mod, dotnet, run=None) -> EffectiveRules
                    effective_from_json(text) -> EffectiveRules
  normalize.py      canonical(text) -> Canonical; same_value(a, b) -> bool;
                    same_members(members, text) -> bool
  findings.py       Verdict (enum), Finding (dataclass: public and private fields), Finding.public()
  rules_diff.py     diff_rules(rules, art, mapping, *, actors, weapons, loaded_actors, loaded_weapons,
                    effective, string_keys, drawn_from_art, own) -> list[Finding]
  compare.py        diff_actor_tree(tree, effective), diff_weapon_tree(tree, effective) -> list[Finding]
  builders.py       builder_findings(rules, lists, actors, effective) -> list[Finding]
  unused.py         unused_keys(rules, mapping, *, actors, weapons, unit_weapons, used)
                    -> list[Finding]; weapon_sections(rules, weapons, unit_weapons)
  left_out.py       left_out_keys(rules, mapping, *, actors, weapons, unit_weapons, imported_actors,
                    imported_weapons, loaded_actors, loaded_weapons, effective) -> list[Finding]
  explanations.py   load_explained(text) -> list[Explanation]; apply(findings, explanations)
                    -> list[Finding] (with `stale` findings appended)
  combat.py         parse_cases(text) -> list[Case]; parse_log(text) -> dict[str, Measured];
                    weapon_of(rules, case) -> str; check_fired(effective, case, weapon);
                    burst_delays(effective, weapon) -> list[int];
                    expected(rules, case, delays) -> Expected;
                    judge(case, expectation, measured) -> Duel; TIMED_DUELS, PLAN.md's bar
  report.py         render_public(findings) -> str; render_private(findings) -> str;
                    render_combat_public(outcomes, *, timed, log) -> str;
                    render_combat_private(duels) -> str
  fidelity.py       the CLI: `rules` and `combat`, each with --report, --private-dir and
                    --dry-run; --explained for `rules`, --cases and --log for `combat`
  combat_breaks.py  the combat map with one rule broken: `damage`, `reload` or `armour`; --dry-run
  explained.toml
```

`fidelity.py rules` writes the committed report only with `--report docs/reports/fidelity.md`,
and always writes the private listing to `generated/fidelity/rules.md` through
`output_paths.check_output_path`.

## The combat checks (M5b)

PLAN.md: duels of unit against unit and building against unit, timed, compared with the time the
INI's formulas give, within ±10 %; at least forty pass.

- **One map, many arenas.** `mods/yr/maps/test/combat/` holds a grid of arenas far enough apart
  that no weapon reaches the next. Its script reads a case table (`cases.lua`, committed: case
  name, attacker type, target type, the distance in cells), puts each case's pair in its arena
  owned by two enemy players, orders the attack, and logs how often the target took harm and the
  ticks of its first hit and of its death, or a timeout (below). All duels run in one game, since
  this Mac plays one game at a time.
- **Timed from the first hit.** Measuring from the first damage to the death leaves out the
  approach, the turn and the projectile's flight, which the formula doesn't model; a target one
  shot kills measures zero, as the formula says, since its first hit and its death come in the
  same call.
- **The expectation, privately (D-132).** `combat.py` reads the INI: the target's `Strength` and
  `Armor`, the weapon's `Damage`, `ROF`, `Burst` and warhead `Verses`, and computes the shots to
  kill, `ceil(Strength / max(1, floor(Damage × Verses)))`, or one where a `Parasite` warhead hits a
  soldier, which the original kills at once (ModEnc). Then it computes the ticks between the first and
  the last, with the importer's frames-to-ticks conversion and the pauses of OpenRA's `Armament`: the
  shots of a burst are our weapon's `BurstDelays` apart, and the next burst comes the reload after
  the last shot of one. A gap as long as the reload loads the whole burst again, so a weapon with
  such a gap never gets to its reload. The measured time passes within ±10 %, and never needs to be
  closer than a tick. Known gaps: the game's files don't give the gaps within a burst, so the
  expectation takes our own and nothing checks them; and whether the original counts its reload
  from a burst's last shot, as OpenRA does, is not checked. Expected and measured go to the private
  listing; the committed report gives the outcomes over all the duels (D-130).
- **Nothing pinned.** A feature map pins every value its cases count on, so that none depends on the
  import; this map exists to measure the imported rules, so it pins no value.
- **Wrong rules are caught.** `combat_breaks.py` plays a copy of the map with one rule broken and
  shows that a change of damage, of reload or of armour fails a duel it touches and no other, and
  fails it as such a change does: damage by the number of shots, armour by that or by a target that
  outlives the duel, a reload by the time. It asks first for a game of the map itself in which every
  duel passed, because one that fails without the break would count as caught.
- **Coarse by design.** A duel counts whole shots and passes within a tenth of its time, so a small
  error of damage may leave it as it was, and a target that falls within the attacker's first burst
  says nothing of the reload. PLAN.md's forty duels are therefore those that pass and take at least
  one reload: with fewer, `combat` exits 1 even if every duel passes. The committed report says
  whether there are that many, not how many there are, which follows from the game's numbers alone.
  Exact values are the rules diff's job. The expectation converts armour, versus and frames with the
  importer's own functions, so an error in one of those is on both sides, where no duel can show it.
- Veterancy, prone damage and crates stay out of a duel: infantry still go prone, but the map's
  rules make `TakeCover` cost them no damage, since the formula leaves prone damage out (removing
  the trait would break the infantry that remove it themselves), and no crate spawns. A case where
  the original's formula and OpenRA's differ by design has no place in the table: a duel has no
  explanations, so it would fail for good.
- **Its own report.** `fidelity.py combat` reads the case table, the newest kept log and the game's
  files, writes the private listing `generated/fidelity/combat.md` and, with `--report`, the public
  `docs/reports/fidelity-combat.md` beside the rules diff's report. It refuses to judge what would
  mislead: another map's log, and one that was cut short or has a duel the table lacks; a game that
  started before one of the files it read last changed or was copied in; and an attacker that, as it
  is made, fires another weapon than the one the game gives it.

### The combat map in detail

- **Players.** `Attackers` and `Targets`, enemies, neither with a bot; every unit of both on
  `HoldFire`, those that join them during the game too (a wreck's crew, a miner's slaves), which
  a sweep every second catches: a target never shoots back and an attacker, its target dead, never
  turns on the next arena. An explicit attack order fires through `HoldFire`.
- **Arenas.** The map's grid is isometric, so the arenas are laid out in map positions and turned
  into cells as the engine's `MPos.ToCPos` does. Case *i* (from 1) has its origin at map column `6 +
  13 × ((i - 1) % 9)` and row `8 + 24 × ((i - 1) // 9)`, so the blank map of 128 by 144 holds 54
  arenas, and the script fails its case when the table has more. An arena's units are about 15
  cells or more from any other arena's, past every case's weapon range. The target stands at the
  origin facing west, the attacker the case's distance away in cells (`CVec(-d, 0)`) facing east;
  either turns as it needs to.
  The script creates both, buildings too, and orders the attacks five seconds later, once every
  building's build-up has played: placing buildings through `map.yaml` would tie the map's actors to
  the order of the case table.
- **The log.** For each case, one line once its target dies or its time runs out:
  `COMBAT <case> hits=<n> first=<tick> dead=<tick>` or `COMBAT <case> timeout hits=<n>`, and
  `COMBAT done` after the last. `hits` counts the damage events that did harm, which the harness
  compares with the shots the formula needs. The ticks are `DateTime.GameTime`. An attacker that
  dies first makes its case a timeout at once. The map reports one test case, `duels`, through
  `TestMap`, passing when every target died, so the test-map runner plays it like any other map and
  keeps its log in `build/logs/`, where `combat.py` reads it.
- **The case table** (`cases.lua`, committed): `{ Name, Attacker, Target, Distance }`. The attack
  order fires every armament that can hit the target, and the harness reads the attacker's
  `Primary` alone, so a case pairs an attacker with a target that its other weapons can't hit;
  the hits of another would fail it as `hits`. The harness
  parses the table with a small reader of that one form, not a Lua interpreter. It names pairs of
  our actors and nothing else, and cases join or leave it without a reason that concerns one of
  the game's types (D-130).
- **Which pairs.** Weapons whose damage lands on the target alone: rifles, machine guns, cannons, the
  bolts of tesla troopers and tanks, radiation and psychic attacks, a fist, a bite, and the defences
  that fire such weapons, against infantry, vehicles and buildings of each side. Those whose damage
  spreads, bounces, charges up or depends on the path (the prism's chain, the tesla coil, artillery,
  missiles with splash, aircraft) wait for a second set, since the formula above doesn't model them.
  Five more kinds have no duel although their damage does land on the target alone: the robot tank,
  which does nothing without its control centre; the gattlings, whose rate rises as they fire; what
  flies; a parasite, whose bite goes on from inside its victim; and the types whose weapons M5c still
  compares with the game's (`m5-skirmish.md`).

## Tests

- NUnit: the trait key of a named and unnamed info; a dictionary written as an object; warheads
  paired with their keys, and a count mismatch refused; whether a trait is on as its actor is made
  (`$enabled`); and a refusal that names its actor or weapon.
- pytest: `canonical` on each form; every verdict, and every check `diff_rules` runs, from small
  fixture trees and INI text written for the test (never the game's); the keys the importer records as
  used, for each kind of row; explanations matching by each name and the stale check; the committed
  families overlapping neither each other nor the mapping; the public renderer never printing a private
  field; the CLI's exit codes and output paths. For the combat checks: the case table's one form and the
  log's lines; shots, armour and burst timing, bursts cut short and their delays in order, by hand-worked
  numbers for made-up weapons; the verdicts; the newest kept log; and that the committed report names no
  duel.
