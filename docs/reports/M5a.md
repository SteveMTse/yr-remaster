# M5a — the rules diff: report

**Branches:** `m5-skirmish-fidelity` (part 1, #39, on `m4d-yuri-infantry`), `m5a-2-every-key` (part 2,
on part 1) and `m5a-3-fifth-review` (part 3, on part 2), three stacked PRs · **Claude Code setting:**
Opus 5.5, high; parts 2 and 3, max · **Date:** 2026-12-16; parts 2 and 3, 2026-12-19

## Summary

M5a is the first of M5's six parts ([part plan](../design/m5-skirmish.md)): the faithfulness
harness's rules diff, PLAN.md's item 5 without the combat checks. It runs beside M4e to M4g as one
of the parallel tracks (D-087).

`tools/fidelity/fidelity.py rules` runs the importer in memory on the game's rules and asks three
things:

- whether each value it writes is the one in the rules as the engine loads them;
- whether the import used each key of the sections it answers for, by the importer's own record;
- where such a section leaves out a key that the import's rows read, whether our rules say what the
  original reads there.

The sections are those of our infantry, vehicles, aircraft and buildings, of their support powers, of
our weapons and of those weapons' warheads. The design note lists
[what it doesn't cover](../design/fidelity-harness.md#what-it-doesnt-cover). Every finding comes out
as a match, or as explained by a reason. The committed [faithfulness report](fidelity.md) tallies the
verdicts over the whole comparison and names no type, field, key or value (D-130). The listing with
names and values, and the reasons that pair a type with a key, stay in git-ignored
`generated/fidelity/` on this Mac.

What the diff found and M5a fixed:

- **in the importer:** aircraft now take their turn rate from the game's rules (D-134); a
  carrier takes the aircraft it carries, how many, and how fast it replaces one; an actor that
  can disguise shows its own name on its disguise's tooltip; the shape yaw is written as the
  engine stores it.
- **in the harness itself:** footprints, conditions, sets and negative lengths compare as the
  engine reads them; the importer records each key it uses, so one whose trait or warhead our rules
  lack can't pass unseen; a key that a section leaves out is compared too, in the rules as they load,
  so a value or a removal that a type gets from its counterpart's import shows (D-135).

What it leaves to the parts that own the types goes into the part plan for M5c: what each type is and
can do, which no row of the mapping reads and nothing compares yet; values our actors lack the trait
for; weapons our armaments fire under upstream's names; values that ours keep where a section leaves
the key out; numbers that a trait of ours could take but no row reads yet (jumpjet flight, projectiles'
speeds, the blasts, what our abilities take by hand); civilian garrisons and FEATURES.md's `check` rows.

## Acceptance

PLAN.md's M5 acceptance, as far as M5a reaches:

| Criterion | State |
| --- | --- |
| The rules diff has no unexplained mismatches; explained ones are documented | Met for what it compares: the values that the mapping's rows read, in the sections it answers for. The report, as the tool writes it: 0 findings needing a fix or an explanation. Each explanation is documented: the committed key families in `tools/fidelity/explained.toml`, the per-type reasons privately (D-130). Not met yet for the keys that no row reads: a family's reason says what stands for them in our rules, not that the two agree, and M5c compares them ("Known gaps") |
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
  - `compare` sets each value the import writes against ours: match, overridden or lost;
  - `unused` finds the keys the import didn't use (unapplied, unmapped);
  - `left_out` compares ours with what the original reads for a key its section leaves out, and with
    the abilities a section leaves its type;
  - `rules_diff` runs the import and the three comparisons, and adds the types and weapons without one
    of ours (unmatched) and what the importer couldn't convert;
  - `explanations` matches findings by subjects, paths, keys and key patterns, refuses an entry that
    names nothing or every key, and reports a stale name;
  - `report` renders the committed tallies and the private listing;
  - `fidelity` is the CLI. It exits 0 when everything is a match or explained, 1 while a
    finding is unexplained, and 2 on an input, engine or write error.
- **In the importer:** `ImportSummary.use` records each key where the import takes it into account, and
  a mapping row says what a key left out means: a `default`, or the `lists` whose types have the
  ability (D-135). It also says where the files lack a warhead's section, or a `[General]` key that a row
  reads. What it writes didn't change.
- **`--rules-json --with-imported`**: the merged rules with the imported values, which show the diff
  what our rules set; without the option, as before, the hand-written rules that the import builds on.
- **Explanations, in two files:**
  - committed, `tools/fidelity/explained.toml`: 21 families of the INI format's keys, written as
    names and patterns from its public documentation, each with what in our rules stands for them and,
    where they are to be compared or imported, the part that does it;
  - private, `generated/fidelity/explained.toml`: the reasons that name the game's types.
- **One utility runner** in `extract_game_files.py`, which extraction, the importer's index and
  the harness now share.

## Verification

- **Python:** 2,593 tests pass and one is skipped. Ten of them test the dev app, which needs a Mac
  with the engine built, so CI's Linux runner skips those too. `ruff check`, `ruff format --check` and
  `mypy --strict` are clean on `tools/` and `tests/`. Line coverage:

  | Module | Coverage |
  | --- | --- |
  | `compare` | 100 % |
  | `effective` | 100 % |
  | `explanations` | 100 % |
  | `fidelity` | 99 % |
  | `findings` | 100 % |
  | `left_out` | 100 % |
  | `normalize` | 100 % |
  | `report` | 100 % |
  | `rules_diff` | 100 % |
  | `unused` | 100 % |
  | `extract_game_files` | 99 % |
  | `rules_from_ini` | 99 % |
  | all of `tools/` | 99 % |
- **C#:** 426 NUnit tests pass, among them 26 on the two commands, and the build has 0 warnings.
- **Privacy:** a test feeds the public renderer findings whose names and values are sentinels,
  and checks none appears. A private check over every line this branch adds found no type of the
  game's rules named beside a key; the only hits were English words and kinds of unit. The
  earlier unpushed commits that held such pairs were replaced before any push (see "History"
  below).
- **The run:** `fidelity.py rules --report docs/reports/fidelity.md` exits 0. It writes the
  committed tallies and the private listing.
- **Test maps:** the four maps with aircraft (spy plane, paradrop, chrono, countries) pass with
  the new turn rates, one run each under the lock.
- **Every commit:** each was checked by itself in a checkout of its own. Part 1's first fifteen, two
  merges among them, passed the build, the YAML and interface checks, NUnit where C# changed, ruff, mypy
  and pytest where Python changed, and the check for game data. Each of part 2's and part 3's, and the
  merge that brought M4d's last commits into each part, passed ruff, its format check, mypy, the data
  check and all of pytest in a checkout cleaned of every ignored file; those merges and the one commit
  that changes C# passed the build and NUnit too, and that one the YAML and interface checks. CI runs all
  of it on each part's last commit.
- **The breaks:** the five breaks that the fourth review made, which the old tests let pass, fail the
  new ones, and so do twenty smaller ones that each undo a part of them. A script then made 971 small
  changes to the harness's code, one at a time: of the 72 that the tests let pass, two emptied cells of
  the private listing, which a test now checks, and the rest change the words of a message or of the help
  text, or nothing that a run can show. Such a script changes one operator, name or value; the fifth and
  the sixth review broke more by hand, in the command line and the importer, and the tests now catch each
  of those as well.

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

The blocking privacy finding went to the integrating session, which settled what may be committed
(D-130): no committed text names one of the game's types with a key or field, and the report gives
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

It judged the gap of the inheritances that the import adds acceptable as documented: M5c's immunity
pass covers those flags (D-131). It also noted two errors that don't name what they concern: the
duplicate-trait error, which doesn't name its actor, and the new weapon-name rethrow, which has no
test. Both are left for M5b, which touches the command again.

The fourth review, three days later and by a reviewer who hadn't seen the others, asked for changes
again. It found the comparison itself sound: no two different values count as a match. What it found
wrong lay around it, and all of it is fixed:

- **Blocking: a key the import didn't use could vanish.** The diff asked whether any row names a key,
  not whether the import used it: a unit's primary weapon, a projectile's speed or the damage of a
  weapon without exactly one damage warhead differed without a finding. The importer now records each
  key it uses, and every other key of the sections the diff answers for is a finding.
- **Blocking: the part plan said the diff finds what it couldn't.** A key that a type's section leaves
  out, so that ours keeps its counterpart's value (D-083), gave no finding. `left-out` is a verdict of
  its own now, for the keys the mapping's rows read. How many soldiers a destroyed building leaves has
  no row, so M5c compares it.
- **Blocking: the report claimed every section.** Its header, the design note and "Known gaps" name
  the sections it answers for and those it doesn't.
- **Blocking: five breaks of the tool, made together, passed its tests.** The tests now assert each
  kind of mapping row, each step of the whole diff, the weapon sections, a path that mustn't match, the
  default inputs and explanations, and the text of both reports ("The breaks", above).
- **Blocking: explanations covered more than they said.** An entry that names nothing is refused, the
  committed families name their keys, and a test holds them apart from each other and from the
  mapping. Build time has an entry and an owner.
- **Blocking: D-132 had the next part commit pairs of types.** It says tallies by outcome (D-130).
- **The others:** unreadable input exits 2; the four new mapping rows have tests, a jumpjet that keeps
  its turn rate among them; the importer's note and the list of work left to M5 are complete; committed
  text states the rules it follows rather than naming files that aren't in the repository; FEATURES.md's
  civilians that only the original's maps place belong to M7. FEATURES.md keeps its column of owner
  sides, which an earlier milestone took from the game's rules, and D-130 now says why.

The fifth review, by the fourth's reviewer, asked for changes once more. It found the committed report to
be the tool's output byte for byte and no private fact in the text. Of its eleven findings two blocked:

- **Blocking: a key could still vanish through the inheritance.** A removal that the import writes for a
  type reached the types that inherit it without a finding where their own flag keeps the ability, and
  neither did a value that the import gave the inherited type. The diff now checks the first against
  each flag and the second against the rules as they load. Neither happens in today's rules.
- **Blocking: committed reasons that weren't true of their keys.** Some families held what a type is and
  can do, which nothing compares, under reasons that sounded settled. Each reason now says what stands
  for its keys and, where they are to be compared, that M5c does it; M5c's plan, the design note and
  "Known gaps" say so too.
- **Tests:** one runs the command itself, with a stand-in for the engine; others cover what the review
  broke by hand: the command's inputs swapped, an unreadable string table, an explained finding without
  its reason, an ability's finding without its type, a stale entry without its names, a missing verdict,
  and two keys the importer must not record as used.
- **The importer** reports a weapon whose warhead has no section.
- **A key of `*` alone** is refused: its reason would cover every key.
- **The part plan and the design note** list what the diff doesn't see, each with the part that owns it.
- **This report's slips** are corrected: which module finds the unmatched types, why ten tests are
  skipped on CI, what M5b's branch stands on.

The sixth review, by the same reviewer, approved the three parts for merging together and in order, with
nothing blocking. It made 1,215 small changes of its own and repeated every break of the rounds before. Its
seven smaller findings are fixed too:

- **Tests** for what it could still break: a flag that takes an ability away, the listing's empty cells, the
  `[[flag_inherit]]` flag's record, and the command's `--art` and `--mod`.
- **The importer** now says when a warhead that a shared section names has no section, and when `[General]`
  lacks a key that a row reads; it did so for a weapon's own warhead only.
- **A path of `.*` alone** is refused, as a key of `*` is.
- **The documents:** the header of the committed explanations names the three keys that the import does read
  for a few types, the support powers' family names its owner, the importer's note agrees with D-083, and
  this report no longer calls the fifth reviewer a fresh one, nor gives part 2's share of drafted lines for
  all three parts'.

### The pull requests' reviews

On 18 and 19 December 2026 each of the three pull requests was read once more by a reviewer of its own. Part
1's asked for changes; parts 2 and 3 were approved, with points to mend. The branches were pushed by then, so
the answers go up with those to the rest of the stack, in pull requests of their own on top of it.

| Part | Finding | Answer |
|------|---------|--------|
| 1 | An explanation for the weapon that a type fires as it dies also hid the key that scales that weapon's harm, which nothing of ours reads | The key is in the family of those that M5c maps |
| 1 | No test map plays a type that launches aircraft: how many it carries, and how it gets new ones | The map `carrier` |
| 1 | FEATURES.md said of one type that only the original's maps place it, though its rules use it too | Corrected |
| 2 | A missing key's default was compared though the import had written that field from another key of the section | The comparison of what the import writes answers for such a field; tested |
| 2 | A mapping, an index or an art list that isn't UTF-8 ended in a trace, or in a message without the file's name | Every file of ours that a tool reads goes through `text_files.read_utf8`, which names the file and the first byte at fault |
| 2 | `unapplied` was described too narrowly, and a warhead that shares its section with a country has that country's keys counted with its own | The note and the module say both |
| 3 | A removal row asked which list a type is on though its section had the flag | It asks only where the flag is missing; tested |
| 3 | Of two weapon sections whose names differ only by case, the last won without a word | The first fills our weapon, and the import names the other, which it doesn't read |
| 3 | An explanation that names no key, or no subject, could explain everything of its verdict | Refused, as a key of `*` is |
| 3 | This report said that the import tells of every `[General]` key that a row reads and the files lack, but a blast's damage, the name of its warhead and a missile's flight stayed silent | It tells of all three |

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

**Share of lines.** Counted line by line against the drafts (`tools/llm/delegation_share.py`), 27 % of
the three parts' code lines and 12 % of their test lines are a draft's, far below the 70 % target; part
1 by itself has 57 % and 30 %. An earlier version of this report said two thirds, counted by file.
These were mine:

- the importer's changes;
- `findings.py` and `explained.toml`;
- the fixes from the six reviews: the privacy rework, which changes what may be committed, and the
  fourth's to the sixth's, which decide what the diff can miss. `compare.py` holds lines moved out of
  `rules_diff.py`, which the count gives to the commit that moved them.

**Top failure patterns:**
- drafts compared representations instead of values (footprints, conditions);
- per-row logic where the rule is per key;
- message wording that tests then pinned.

## History

Seven unpushed commits held pairs of the game's types and keys: an `explained.toml` with them,
test fixtures with real type names, and example values in the design note. They were replaced
(`git reset --soft` to the last pushed commit, then new commits) before anything was pushed, so no
pushed commit holds them.

M4d's latest commits are merged in, three times, as M4d moved on (merge commits). Its importer now sizes
buildings from their art, so the rules diff passes the art list on. The report was rerun on the merged
rules and still has nothing needing a fix or an explanation.

## Pull requests

The fourth review's fixes took the branch past the 3,000 changed lines at which CLAUDE.md splits a PR,
and the fifth's would have taken the second past them too, so they go up as three, each stacked on the
one before. The counts are changed lines, added plus removed, from `git diff --numstat`.

| PR | Branch → base | Commits | Code, tests and tables | Docs |
| --- | --- | --- | --- | --- |
| #39, part 1 | `m5-skirmish-fidelity` → `m4d-yuri-infantry` | 16, `bca741f` to `217b04b` | 2,996: Python 1,287, Python tests 1,080, C# 287, C# tests 200, TOML 142 | 929 |
| part 2 | `m5a-2-every-key` → `m5-skirmish-fidelity` | 8, `6692ba5` to `51faafa` | 2,844: Python tests 1,591, Python 1,150, TOML 103 | 525 |
| part 3 | `m5a-3-fifth-review` → `m5a-2-every-key` | from `f3dee32` to this report's last | 1,225: Python tests 817, Python 241, TOML 140, C# 18, C# tests 9 | 129, and this report |

Part 1 holds the diff as the third review approved it, part 2 what the fourth asked for, and part 3 the
tests that a run of small changes showed missing and what the fifth and the sixth asked for. The three
are to be merged together, in order: each of the first two alone has the faults that the next review
found.

## Known gaps

- **What a type is and can do isn't compared**: whether it can be captured, crushed, bombed or
  promoted, how it moves, and what its hits do beside their damage. No row of the mapping reads those
  keys, and many of ours may differ; the committed families say so. M5c pairs each key with the trait it
  stands for and compares them type by type.
- The diff answers for the sections of our types, their support powers, our weapons and those weapons'
  warheads. It doesn't answer for projectiles, countries, `[General]`, `[CombatDamage]` and the art; for
  which weapon a unit fires and what builds what; for an actor or weapon of ours that no section
  describes; nor for a key left out of a few kinds of row. The design note lists each with its owner.
- An inheritance the import adds (`[[flag_inherit]]`) isn't compared; M5c's immunity pass reads
  those flags (D-131).
- Two errors of the C# command don't name what they concern well enough: the duplicate-trait
  error names no actor, and the rethrow naming the weapon has no test. M5b touches the command and
  fixes both.
- The private reasons are as good as the classification behind them. Each family's reason is
  the mod's general rule for that kind of key. M5c takes up every family that points at it and every
  value ours keeps where a section leaves the key out.

## Next: M5b plan

The combat checks are written on `m5b-combat-checks`, stacked on part 1: the combat map and its cases,
`tools/fidelity/combat.py` with its tests, and the `combat` subcommand. M5b merges part 3 in, plays the
map, where 40 duels or more must pass, and breaks the rules three ways to show that the checks catch it.
Its committed report gives tallies by outcome only (D-130).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
