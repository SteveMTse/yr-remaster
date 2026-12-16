# Design: the faithfulness harness (`tools/fidelity/`)

PLAN.md's M5 asks for a harness that shows our skirmish's numbers are the original's: a rules
diff over every actor and weapon, combat checks that time duels against the original's formulas,
and a report, `docs/reports/fidelity.md`. Part of the M5 plan in [m5-skirmish.md](m5-skirmish.md):
M5a builds the rules diff and the report, M5b the combat checks.

## The trap: a report about Wenbo's numbers that states none (D-130)

The diff compares our values with the ones the importer reads from Wenbo's files, so any listing
of mismatches with values in it is a listing of his values, which CLAUDE.md §1 and the parallel
README's rule 12 keep out of git, commits, PRs and chat. So the harness writes two outputs:

- **The committed report**, `docs/reports/fidelity.md`: for each check, the actor or weapon name
  (our actor names and the type IDs FEATURES.md already lists), the field (our trait and field
  names, or a key name of the INI format), the verdict, and for an explained finding the reason
  from `tools/fidelity/explained.toml`; and the number of findings with each verdict. No value,
  no ratio, no time, and nothing that says which keys a type's section holds.
- **The private listing**, under `generated/fidelity/` (git-ignored, refused by the pre-commit
  hook): the same findings with the imported value, the effective value and the INI section and
  key each came from, and the combat checks' measured and expected times.

A finding is one object with public fields (names, verdict, reason) and private fields (values);
the committed report's renderer takes only the public view (`Finding.public()`), and a unit test
feeds it findings whose private fields hold a sentinel and checks the sentinel never appears.
`explained.toml` is written by hand and names actors, fields and verdicts with a reason; a reason
never states a value either ("the bot's YAML gives the AI its own build time", not the time).

Rejected: one report with values, kept git-ignored (the PLAN asks for a committed report, and a
reviewer needs it in the PR); rounding or banding the values (still his numbers); hashing them
(a hash of a small integer is a lookup away from the integer).

## The rules diff (M5a)

### Three views of a type

1. **The original's**, through the importer: `rules_from_ini.import_rules` run in-process on the
   extracted `rulesmd.ini` with the mapping table gives the actor and weapon trees the import
   writes, so the diff compares exactly what the mapping says each key becomes, with the
   importer's tested conversions (D-131).
2. **Ours, as the engine sees it**: `./utility.sh yr --effective-rules-json` (a new command in
   `OpenRA.Mods.YR`) loads the mod's rules the way the game does, imported values included, and
   prints every actor's traits with every field as the engine parsed it, defaults included, and
   every weapon with its warheads. A value set in YAML and then overridden, removed through an
   inheritance (D-083), or dropped because the trait key differs shows up here and nowhere else.
3. **The INI's coverage**: each listed type's section keys, set against the keys any mapping row
   or `tools/fidelity/unmapped.toml` names.

### `--effective-rules-json`

Output, one JSON object:

```json
{
  "actors": {"e1": {"Health": {"HP": "12500", ...}, "Armament@primary": {...}, ...}, ...},
  "weapons": {"m60": {"fields": {"ReloadDelay": "20", ...},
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
  apart from a dictionary, whose keys are names of the rules.
- A weapon's warheads pair, in order, the `Warhead*` keys of the weapon's merged YAML with the
  `WeaponInfo.Warheads` list the engine built from them; a count that differs is an error, not a
  guess.
- Abstract actors (`^…`) are not in the ruleset, so not in the output.

Rejected: merging the YAML in Python (the engine's inheritance, removals and defaults are the
point); `FieldSaver.Save` whole (its dictionaries are lines of text meant for documentation).

### Verdicts

For each leaf the import writes (an actor's trait field, a weapon's field, a warhead's field,
one armour of a `Versus`):

| Verdict | Meaning |
|---|---|
| `match` | the effective value is the imported one |
| `overridden` | the effective value differs: something after the import changes it |
| `lost` | the effective rules have no such trait, warhead or field |

For each listed INI type and each `[[actor]]` row of the mapping whose lists include the type:

| `unapplied` | the type's section has the row's key, but our actor lacks the row's trait, so the importer skipped it |

For each listed type, and for the whole:

| `unmatched` | an INI type with no actor of ours |
| `unconverted` | a value the importer kept (its summary's `kept`): it didn't convert |
| `unmapped` | a key of a listed type's section that no row and no `unmapped.toml` entry names; reported by key name with the number of types, never per type |

`match` is the only verdict that needs nothing. Every other finding is either fixed or matched by
an entry of `explained.toml`, which turns it into `explained` with the entry's reason. An entry
names `verdict` and any of `actor`, `path` (`Trait.Field`, dotted further for a dictionary) and
`key` (an INI key name); an omitted name matches any. An entry that explains nothing is itself
reported (`stale`), so the file can't rot. The command exits 1 while any finding is unexplained.

Values compare after normalising both texts (`normalize.py`): whitespace trimmed; `XcY` lengths
to world units; integers by value; `true`/`false` in any case; comma lists item by item, in
order; anything else as text.

### Interfaces

```
tools/fidelity/
  effective.py      load_effective(repo_root, *, mod, dotnet, run=None) -> EffectiveRules
                    effective_from_json(text) -> EffectiveRules
  normalize.py      canonical(text: str) -> Canonical; same_value(a: str, b: str) -> bool
  findings.py       Verdict (enum), Finding (dataclass: public and private fields), Finding.public()
  rules_diff.py     diff_rules(rules, mapping, actors, weapons, effective, string_keys,
                               unmapped, explained) -> list[Finding]
  explanations.py   load_explained(text) -> list[Explanation]; apply(findings, explanations)
                    -> list[Finding] (with `stale` findings appended)
  report.py         render_public(findings, combat) -> str; render_private(findings, combat) -> str
  fidelity.py       the CLI: `rules` and (M5b) `combat`; --report, --private-dir, --dry-run
  explained.toml, unmapped.toml
```

`fidelity.py rules` writes the committed report only with `--report docs/reports/fidelity.md`,
and always writes the private listing to `generated/fidelity/rules.md` through
`output_paths.check_output_path`.

## The combat checks (M5b)

PLAN.md: duels of unit against unit and building against unit, timed, compared with the time the
INI's formulas give, within ±10 %; at least forty pass.

- **One map, many arenas.** `mods/yr/maps/test/combat/` holds a grid of arenas far enough apart
  that no weapon reaches the next. Its script reads a case table (`cases.lua`, committed: case
  name, attacker type, target type, the attacker's weapon slot, the distance in cells), puts each
  case's pair in its arena owned by two enemy players, orders the attack, and logs
  `COMBAT <case> first=<tick> dead=<tick>` when the target first takes damage and when it dies,
  or `COMBAT <case> timeout`. All duels run in one game, which takes the Mac's lock once (README
  rule 3).
- **Timed from the first hit.** Measuring from the first damage to the death leaves out the
  approach, the turn and the projectile's flight, which the formula doesn't model; a target one
  shot kills measures zero, as the formula says.
- **The expectation, privately (D-132).** `combat.py` reads the INI: the target's `Strength` and
  `Armor`, the weapon's `Damage`, `ROF`, `Burst` and warhead `Verses`, and computes the shots to
  kill, `ceil(Strength / max(1, floor(Damage × Verses)))`, and the ticks between the first and the
  last, with the importer's frames-to-ticks conversion and OpenRA's burst timing. The measured
  time passes within ±10 %, or one tick when the expectation is zero. Expected and measured go to
  the private listing; the committed report gives the case, the pair and the verdict.
- **Nothing pinned.** Unlike the feature maps (README rule 14), these maps exist to measure the
  imported rules, so they pin no value. A rules break (the break runner of the feature maps) shows
  that a case catches a change of damage, of reload and of armour.
- Veterancy, prone infantry and crates stay out of a duel: the targets don't go prone (the case
  table's targets are given `TakeCover` off by the map's rules) and no crate spawns. A case where
  the original's formula and OpenRA's differ by design is an explained finding.

## Tests

- NUnit: the trait key of a named and unnamed info; a dictionary written as an object; warheads
  paired with their keys, and a count mismatch refused.
- pytest: `canonical` on each form; every verdict from small fixture trees and INI text written
  for the test (never the game's); explanations matching by each name and the stale check; the
  public renderer never printing a private field; the CLI's exit codes and output paths.
