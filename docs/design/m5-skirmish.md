# Design: M5, skirmish complete and the faithfulness harness

PLAN.md's M5: the skirmish plays like the original, with every country, the tech buildings, the
superweapons' warnings, bots for every side, and a harness that shows the numbers match. M5 runs
beside M4e, M4f and M4g (D-087), so it is split into parts that land in an order that waits on M4
only at the end.

## Parts

Each part is a PR of at most about 3,000 changed lines of hand-written code, stacked on the one
before it, on `m4d-yuri-infantry` until M4d merges and on `main` after.

| Part | Branch | What | Waits on |
|---|---|---|---|
| M5a | `m5-skirmish-fidelity` | The rules diff: the engine's effective rules as JSON, the comparison with the import, the committed report without values ([fidelity-harness.md](fidelity-harness.md)) | — |
| M5b | `m5b-combat-checks` | The combat checks: a Lua duel framework, one map of at least forty duels, the expected times computed privately, verdicts in the report | M5a |
| M5c | `m5c-countries-tech` | Every country's units and powers checked against its rules, the prerequisites' diff (D-080), and the tech buildings: oil derrick, hospital, machine shop, airport, outpost, power plant, secret lab | M5a |
| M5d | `m5d-superweapon-warnings` | The superweapons' timers, warnings and EVA notifications by string ID; the sound import the earlier parts left (mind control, the dominator, the slaves) | — |
| M5e | `m5e-bots` | Bots for the Allied and Soviet sides: difficulties, the support powers they fire, their tech buildings and country units | M5c |
| M5f | `m5f-yuri-bot-ffa` | The Yuri side's bot (the grinder, mind-control targets, the slave miners' count of D-072), the four-player game with every side, Wenbo's two skirmishes | M4e–M4g on `main` |

The order of work follows the table except that M5d's specs and drafts run on the local models
while M5a and M5b are reviewed, since nothing in it depends on them.

## What earlier milestones left to M5

Searched in `docs/` for "M5". Each item lands in the part named.

- The rules diff (M5a) compares every type's effective values with the import's, so it finds a
  key a Yuri type keeps from its counterpart (D-083), a removal that reaches through the
  inheritance, and the crews' pattern (D-086). Fixes to what it finds land in the part that owns
  the type: M5a for the importer's own bugs, M5c for prerequisites and owners.
- The prerequisites and owners of every buildable type (D-080) are compared privately in M5c;
  the hover transport's locomotor and queue with them.
- `MindControllable` on the units upstream leaves without it, and the eight open questions of
  `mind-control.md`: M5c's prerequisites pass reads the immunity flags with the rest; the open
  questions on how the game behaves are answered by play, in M5f.
- Sounds: mind control's, the dominator's warnings, the slave freed and the slave's voice
  (D-072): M5d.
- The slave miners' count for the AI (D-072), whether the AI grinds, the dominator fired by the
  bot, the stolen technology of the Yuri tech centre: M5f.
- Which transports take the slave miner (D-077), the fortress's comparison (D-0xx in
  `m3a-rules.md`), the flights side by side (`m3b-spawned-actors.md`): play in M5f, each answer
  recorded as a decision.
- The dominator against a submarine under water: M5f's skirmish maps have water.

## Decisions

- D-130: the committed fidelity report states no value from Wenbo's files (fidelity-harness.md).
- D-131: the effective values come from the rules as the engine loads them.
- D-132: the combat checks run on the imported rules and pin nothing; their expectations are
  computed privately.
- D-133: the skirmishes use upstream's maps; importing the original's multiplayer maps waits for
  the map importer M7 builds for the campaign.

## Acceptance (PLAN.md)

- The rules diff has no unexplained mismatches: every mismatch is fixed or has a reason in
  `tools/fidelity/explained.toml`.
- At least forty combat checks pass within ±10 %.
- A four-player free-for-all with every side runs to its end.
- Wenbo plays two skirmishes; his notes become issues before the last PR merges.
