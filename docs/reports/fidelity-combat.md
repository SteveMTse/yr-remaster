# Combat checks

Written by `tools/fidelity/fidelity.py combat` ([design](../design/fidelity-harness.md)) from the combat
map's kept log. Each duel of the map's case table is timed from the target's first hit to its death and
judged against the time the game's own formula gives, within 10 % (D-132). This report gives only the
outcomes over all the duels and whether enough of them time a reload; each duel's pair and numbers are in
the private listing under `generated/fidelity/`, which is never committed (D-130).

## Outcomes

Played: `combat-20261221T014640-run1.lua.log`.
Passing: 54 of 54 duels.
At least 40 passing duels take at least one reload.

| Outcome | Duels |
| --- | --- |
| pass | 54 |
