# Faithfulness report

Written by `tools/fidelity/fidelity.py` ([design](../design/fidelity-harness.md)). It names actors,
weapons, fields and INI keys, and gives verdicts and counts; it states no value from the game's files
(D-130). The values are in the private listing under `generated/fidelity/`, which is never committed.

## Rules diff

| Verdict | Findings |
| --- | --- |
| match | 3957 |
| explained | 1064 |

### Explained, by the verdict each replaced

| Was | Findings |
| --- | --- |
| unapplied | 243 |
| unmatched | 339 |
| unconverted | 5 |
| unmapped | 477 |

Findings needing a fix or an explanation: 0.
