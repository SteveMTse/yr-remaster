# M5a — the rules diff: report

**Branch:** `m5-skirmish-fidelity`, against `m4d-yuri-infantry` · **Claude Code setting:** Opus 5.5,
high · **Date:** 2026-12-16

## Summary

M5a is the first of M5's six parts ([part plan](../design/m5-skirmish.md)): the faithfulness
harness's rules diff, PLAN.md's item 5 without the combat checks. It runs beside M4e to M4g as one
of the parallel tracks (D-087).

`tools/fidelity/fidelity.py rules` runs the importer in memory on the game's rules, compares every
value it writes with the rules as the engine loads them, and sets every key of the game's
sections against what the import reads. Every finding comes out as a match, or as explained by a
reason. The committed [faithfulness report](fidelity.md) tallies the verdicts over the whole
comparison and names no type, field, key or value (D-130). The listing with names and values,
and the reasons that pair a type with a key, stay in git-ignored `generated/fidelity/` on this Mac.

What the diff found and M5a fixed:

- **in the importer:** aircraft now take their turn rate from the game's rules (D-134); a
  carrier takes the aircraft it carries, how many, and how fast it replaces one; an actor that
  can disguise shows its own name on its disguise's tooltip; the shape yaw is written as the
  engine stores it.
- **in the harness itself:** footprints, conditions, sets and negative lengths compare as the
  engine reads them; a mapped key counts as unapplied only when the actor has the trait of none
  of the key's rows; keys the importer reads by name count as mapped.

What it leaves to the parts that own the types goes into the part plan for M5c: civilian
garrisons and FEATURES.md's `check` rows, values our actors lack the trait for, weapons our
armaments fire under upstream's names, and keys a trait of ours could take but no row reads yet
(jumpjet flight, the numbers our abilities take by hand).

## Acceptance

PLAN.md's M5 acceptance, as far as M5a reaches:

| Criterion | State |
| --- | --- |
| The rules diff has no unexplained mismatches; explained ones are documented | Met. The report, as the tool writes it: 0 findings needing a fix or an explanation. Each explanation is documented: the committed key families in `tools/fidelity/explained.toml`, the per-type reasons privately (D-130) |
| `docs/reports/fidelity.md` is generated | Met for the rules diff; M5b adds the combat checks |
| At least 40 combat checks pass within ±10 % | M5b |
| A 4-player FFA with mixed sides runs to completion | M5f |
| Wenbo plays two skirmishes | M5f |

## What was built

- **`--effective-rules-json`** (`OpenRA.Mods.YR/UtilityCommands/`): the rules as the game loads
  them, imported values included. Every actor's traits are listed under their YAML keys, with
  every field the engine loaded, defaults included, and every weapon with its warheads under
  their YAML keys. Dictionaries are written as objects, and hit shapes, projectiles and warheads
  carry their type. A condition is written as its expression, a footprint as its rows, and a set
  as its members sorted, because a bit set prints in allocation order.
- **`tools/fidelity/`:**
  - `normalize` puts values in one canonical form;
  - `findings` holds the verdicts, with a public view that is the verdicts alone;
  - `effective` reads the JSON;
  - `rules_diff` sorts findings into match, overridden, lost, unapplied, unmatched (types and
    weapons), unconverted and unmapped;
  - `explanations` matches findings by subjects, paths, keys and key patterns, and reports a
    stale name;
  - `report` renders the committed tallies and the private listing;
  - `fidelity` is the CLI. It exits 0 when everything is a match or explained, 1 while a
    finding is unexplained, and 2 on an input, engine or write error.
- **Explanations, in two files:**
  - committed, `tools/fidelity/explained.toml`: 11 families of the INI format's keys, written as
    patterns from its public documentation, with reasons;
  - private, `generated/fidelity/explained.toml`: the reasons that name the game's types.
- **One utility runner** in `extract_game_files.py`, which extraction, the importer's index and
  the harness now share.

## Verification

- **Python:** 2,432 tests pass in the full suite. `ruff check`, `ruff format --check` and
  `mypy --strict` are clean on `tools/` and `tests/`. Line coverage:

  | Module | Coverage |
  | --- | --- |
  | `effective` | 93 % |
  | `explanations` | 96 % |
  | `fidelity` | 99 % |
  | `findings` | 100 % |
  | `normalize` | 100 % |
  | `report` | 100 % |
  | `rules_diff` | 98 % |
  | `extract_game_files` | 99 % |
  | `rules_from_ini` | 86 % |
- **C#:** 422 NUnit tests pass, among them the command's 14, and the build has 0 warnings.
- **Privacy:** a test feeds the public renderer findings whose names and values are sentinels,
  and checks none appears. A private check over every line this branch adds found no type of the
  game's rules named beside a key; the only hits were English words and kinds of unit. The
  earlier unpushed commits that held such pairs were replaced before any push (see "History"
  below).
- **The run:** `fidelity.py rules --report docs/reports/fidelity.md` exits 0. It writes the
  committed tallies and the private listing.
- **Test maps:** the four maps with aircraft (spy plane, paradrop, chrono, countries) pass with
  the new turn rates, one run each under the lock.
- **Every commit:** CI's checks were run at each of the branch's twelve commits, the merge
  included. All pass:
  - the build, YAML and interface checks, and NUnit where C# changed (`everycommit.sh`);
  - ruff, mypy and pytest where Python changed, plus the data check;
  - pytest in a checkout cleaned of every ignored file, as CI runs it (`cleanpytest.sh`): 2404
    passed and 1 skipped at the tip.

## Independent review

The first review found two blocking issues and ten others, and all were fixed:

- **Blocking: negative lengths.** A negative `XcY` length came out wrong, so two different
  values could count as a match.
- **Blocking: committed names.** The committed report and `explained.toml` named the game's
  types beside keys.
- **The others:**
  - sets were compared in order;
  - weapon removals always came out overridden;
  - keys the importer reads by name were reported as unmapped;
  - key-only explanations were too broad, and a stale list couldn't be traced to its name;
  - the design note had drifted from the code;
  - three helpers were duplicated;
  - tests were missing (`diff_rules` end to end, two diff branches, NUnit for projectiles,
    shapes and removed warheads);
  - the CLI's write errors and a missing explicit `--explained` file were unhandled;
  - prose in a kept entry was taken as a key.

The blocking privacy finding went to the integrating session, which settled rule 12's reach:
no committed text names one of the game's types with a key or field, and the report gives
whole-comparison tallies.

The second review confirmed those fixes and found one more blocking issue: the committed report
had been written before the report header changed, so it wasn't the committed tool's output. It
was regenerated with the committed code and committed as written. The second review's other
findings and what was done:

- **Spawner keys:** a type's spawner keys can now be unapplied, like actor rows' keys. Rows that
  select actors by a trait of ours can't be skipped that way, and an inheritance the import adds
  isn't compared. D-131 now says both.
- **The committed explanations:** a test holds the committed `explained.toml` to key families.
- **Keys:** keys match ignoring case, as the diff counts them. A list of key patterns goes stale
  only as a whole, so the committed families need not mirror the game's files.
- **Weapons:** a weapon's field removal is not compared, and weapon sections need a `Warhead`
  key.
- **The private listing:** it counts the sections that hold an unmapped key.
- **The C# command:** a misplaced summary is moved back, and the warhead-count error names its
  weapon.
- **Tests and docs:** tests for a lost weapon and a weapon's inheritance; doc wording.
- **Left as is:** the test of the keys the importer reads by name checks both sets together. The
  importer reads `Warhead` through the same variable name as a type's keys, so the source can't
  tell the sets apart.

The third review approved with nothing blocking. It rebuilt the committed report from
`REPORT_HEADER` and the tallies and found it matches byte for byte. Its four small points were
fixed:

- each key of a private entry's list goes stale on its own;
- the header states the aim, not a result;
- the weapon slots' family no longer takes every `Elite` key;
- the design note says how keys match and go stale.

Two points it judged acceptable as documented:

- **The flag-inherit gap:** an inheritance the import adds isn't compared, and M5c's immunity
  pass covers those flags (D-131).
- **The by-name keys test:** it checks both sets together.

It also noted two errors that don't name what they concern: the duplicate-trait error, which
doesn't name its actor, and the new weapon-name rethrow, which has no test. Both are left for
M5b, which touches the command again.

## Delegation

| Task | What | Model | Rounds | Outcome |
| --- | --- | --- | --- | --- |
| 5001 | `normalize.py` | qwen 35B (uncensored) | 1 | accepted; fixed: bools apart from ints, negative lengths |
| 5002 | normalize tests | Gemma 4 26B | 1 | accepted; cases added |
| 5003 | `explanations.py` | qwen 35B (uncensored) | 2 | accepted; added: name lists, key patterns, stale per name |
| 5004 | `report.py` | qwen 35B (uncensored) | 1 | public part rewritten as tallies (D-130) |
| 5005 | explanations tests | Gemma 4 26B | 1 | accepted; tests added |
| 5006 | `EffectiveRulesJsonCommand.cs` | qwen 35B (uncensored) | 1 | accepted; added: typed nested objects, footprints, conditions, sets, `Game.ModData` |
| 5007 | report tests | Gemma 4 26B | 1 | public tests rewritten |
| 5008 | `rules_diff.py` | qwen 35B (uncensored) | 1 | accepted; reworked: trait level, unapplied by key, sets, removals, shared helpers |
| 5009 | `effective.py` | qwen 35B (uncensored) | 2 | accepted; sets and the shared runner added |
| 5010 | `fidelity.py` | qwen 35B (uncensored) | 1 | accepted; added: two explanations files, write errors |
| 5011 | effective tests | qwen 35B | 1 | accepted; made-up names |
| 5012 | CLI tests | qwen 35B | 1 | accepted; tests added |

**Share of lines.** About two thirds of the branch's new code and test lines started as local
drafts, counted by file, below the 70 % target. Three things were mine:

- the importer's changes;
- `findings.py` and `explained.toml`;
- the fixes from the two reviews, including the privacy rework, which changes what may be
  committed and which I wrote myself rather than delegate.

**Top failure patterns:**
- drafts compared representations instead of values (footprints, conditions);
- per-row logic where the rule is per key;
- message wording that tests then pinned.

## History

Seven unpushed commits held pairs of the game's types and keys: an `explained.toml` with them,
test fixtures with real type names, and example values in the design note. They were replaced
(`git reset --soft` to the last pushed commit, then new commits through `commit.sh`) before
anything was pushed, so no pushed commit holds them.

M4d's latest commits are merged in, twice, as M4d moved on (merge commits). Its importer now sizes buildings from their
art, so the rules diff passes the art list on. The report was rerun on the merged rules and still
has nothing needing a fix or an explanation.

## Known gaps

- An inheritance the import adds (`[[flag_inherit]]`) isn't compared; M5c's immunity pass reads
  those flags (D-131).
- Two errors of the C# command don't name what they concern well enough: the duplicate-trait
  error names no actor, and the rethrow naming the weapon has no test. M5b touches the command and
  fixes both.
- The private reasons are as good as the classification behind them. Each family's reason is
  the mod's general rule for that kind of key. M5c revisits the families that point at it.
- `rules_from_ini.py` is at 86 % line coverage. Its untested lines are older error paths.

## Next: M5b plan

The combat checks are drafted and reviewed:

- the combat map (`cases.lua`, `combat.lua`);
- `tools/fidelity/combat.py` and its 37 tests;
- the `combat` subcommand.

M5b commits them on `m5b-combat-checks` (stacked on this branch), plays the map under the lock,
aims at 40 or more passing duels, and shows breaks that the cases catch. Its committed report
gives tallies by outcome only (D-130).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
