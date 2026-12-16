# Faithfulness report

Written by `tools/fidelity/fidelity.py` ([design](../design/fidelity-harness.md)). The rules diff runs
the importer on the game's rules and compares what it writes with the rules as the engine loads them,
then sets every key of the game's sections against what the import reads. Each finding is to be a
match or explained: by a family of the format's keys in `tools/fidelity/explained.toml`, or by a
reason in the private explanations; the last line counts those that are neither. This report gives
tallies over the whole comparison only; which type, field or key each finding concerns, and every
value, are in the private listing under `generated/fidelity/`, which is never committed (D-130).

## Rules diff

| Verdict | Findings |
| --- | --- |
| match | 3957 |
| explained | 1030 |

### Explained, by the verdict each replaced

| Was | Findings |
| --- | --- |
| unapplied | 243 |
| unmatched | 339 |
| unconverted | 5 |
| unmapped | 443 |

Findings needing a fix or an explanation: 0.
