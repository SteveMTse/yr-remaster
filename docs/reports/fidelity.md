# Faithfulness report

Written by `tools/fidelity/fidelity.py` ([design](../design/fidelity-harness.md)). The rules diff runs
the importer on the game's rules and compares what it writes with the rules as the engine loads them.
It then accounts for every key of the sections of our infantry, vehicles, aircraft and buildings, of
their support powers, of our weapons and of those weapons' warheads: each is one the import used, or a
finding. Where a section leaves out a key that the import's rows read, it compares what our rules say
with what the original reads there. It doesn't answer for the other sections, such as projectiles,
countries, `[General]` and the art's: the design note's "What it doesn't cover" lists them.

Each finding is to be a match or explained: by a family of the format's keys in
`tools/fidelity/explained.toml`, or by a reason in the private explanations; the last line counts those
that are neither. This report gives tallies over the whole comparison only; which type, field or key each
finding concerns, and every value, are in the private listing under `generated/fidelity/`, which is never
committed (D-130).

## Rules diff

| Verdict | Findings |
| --- | --- |
| match | 13497 |
| explained | 1179 |

### Explained, by the verdict each replaced

| Was | Findings |
| --- | --- |
| left-out | 221 |
| unapplied | 283 |
| unmatched | 147 |
| unconverted | 44 |
| unmapped | 484 |

Findings needing a fix or an explanation: 0.
