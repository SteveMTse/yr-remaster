# M3 — Yuri's Revenge Allied and Soviet additions: plan and approach

M3 brings every Allied and Soviet type that Yuri's Revenge adds or changes, and that
upstream ra2 lacks, into the `yr` mod, working in skirmish. Its scope is the 38 M3 rows of
`docs/FEATURES.md`. Nine of them are the countries, which upstream already has, so 29 rows
remain. They group into the items below. Each item gets its own design note when it needs
C#, and a test map in `mods/yr/maps/test/` in every case.

Facts about the original's rules come from Wenbo's `rulesmd.ini`, read locally. This note
names types and mechanics only. Every number reaches the mod through the importer
(`tools/import/rules_from_ini.py` and `ini_mapping.toml`), never by hand.

One row leaves M3: the tank bunker (`NATBNK`). Its owner list names every country, but its
prerequisite is Yuri's construction yard, so only Yuri builds it. It moves to M4 with the
rest of Yuri's side, which leaves 28 rows.

## What upstream already covers

The yr mod loads all of upstream ra2's rules, so anything upstream has works in yr already,
with values the importer overrides. The audit of the rows found:

- **Support powers.** Upstream already has the nuke (`namisl`), the iron curtain (`nairon`),
  the lightning storm (`gaweat`), the chronosphere's two steps (`gacsph`; YR's `ChronoWarpSpecial`
  is only the second step, held by a dummy building) and both paradrops (`amradr` for the
  American bonus, `caairp` for the tech airport's). These rows are a check, not a build: a
  test map fires each one, and the importer brings its charge time. Two powers are missing:
  the spy plane (`naradr`) and the force shield (on all three battle labs).
- **Dog and engineer.** Upstream merges the two sides' dogs into `dog` and the engineers into
  `engineer`. In the original they differ only in the side that builds them, their art,
  voices and names, and the Allied dog's weapon projectile; no stat differs.

## Items

| # | Item | Rows | Approach | New C# |
|---|------|------|----------|--------|
| 1 | Allied dog, Soviet engineer | `ADOG`, `SENGINEER` | Separate actors inheriting upstream's `dog` and `engineer`, each side building its own, with their own art, voices and name IDs, so the importer can give each its values | — |
| 2 | Guardian GI | `GGI` | Deploys to switch to its second weapon and stops moving, as upstream's GI deploys (`e1`): `GrantConditionOnDeploy` and conditional armaments | — |
| 3 | Industrial plant | `NAINDP` | The plant provides a prerequisite; every type its cost bonuses cover gets a `ProductionCostMultiplier` that requires it. The engine derives build time from the modified cost, and the original's manual says the plant shortens build time along with cost. A prerequisite is met by one plant as by several, so the discount never stacks; the import gives the plant the original's build limit | — |
| 4 | Robot tank and its control center | `ROBO`, `GAROBO` | The center provides a prerequisite while its owner's power is normal; the tank's `GrantConditionOnPrerequisite` enables its movement and weapon, and without it the tank stands idle. It isn't mind-controllable and never gains rank. Switching the center off and an offline marker wait for M5: upstream has neither | — |
| 5 | Battle fortress | `BFRT` | An open-topped transport: `Cargo` and `AttackGarrisoned`, whose passengers fire their open-transport weapon through ports on the hull. Each infantry type gets a hand-written armament named `opentopped` with that weapon (`mods/yr/rules/open-topped.yaml`); the weapons' values come from the importer | — |
| 6 | Garrisonable bunker | `NABNKR` | A buildable garrison: the same `Cargo` and `AttackGarrisoned` as upstream's civilian buildings, with the occupants' garrison weapons | — |
| 7 | Siege chopper | `SCHP`, `SCHD` | One actor, as the original's simple deployer is: its deploy pauses its flight, which lands it, and swaps in the landed model and a turret (D-035). Deployed, it is long-range ground artillery that can't move and refuses orders to | engine patches 0004 to 0007 (D-036, D-037, D-039, D-040) |
| 8 | Spy plane | `SpyPlaneSpecial`, `SPYP` | The engine's `AirstrikePower` with a camera actor, as the RA mod's spy plane | — |
| 9 | Force shield | `ForceShieldSpecial` | A power that makes the player's buildings in a radius invulnerable for a while, then blacks out the player's power. `GrantExternalConditionPower` covers the shield; the blackout needs a small trait that calls the power manager's outage | small |
| 10 | Missile spawners | `V3`, `V3ROCKET`, `DRED`, `DMISL` | The launcher holds missile actors and launches one at its target; the missile flies its own arc, can be shot down, and explodes on arrival. Built on upstream ra2's `BaseSpawnerParent`/`BaseSpawnerChild`. M4 decides how the Boomer's missile launches | yes |
| 11 | Boris and his air strike | `BORIS`, `BPLN` | Boris's designator marks a target, and a team of strike planes arrives to bomb it, with a recharge time per team | yes |
| 12 | Terror drone infection | `DRON` | The drone enters a vehicle and damages it from inside until the vehicle dies, a repair depot kills the drone, or the drone is killed | yes |
| 13 | Temporal erase | `CLEG` | The legionnaire's beam erases a target over a time that grows with its health; the target is frozen and can't be hit by others meanwhile, and recovers if the beam stops | yes |

Every new actor also needs its art described to the engine: which file, and for infantry
and buildings the frames of each animation. Upstream wrote its sequences by hand from
RA2's `art.ini`. Ours come from Wenbo's `artmd.ini` instead, so their frame numbers stay
out of git as the rules' values do (hard rule 1): a new importer,
`tools/import/sequences_from_art.py`, turns the art rules' infantry sequences (each a
start frame, a frame count and a facing stride), and the new buildings' build-ups and
loops, into OpenRA sequences under `mods/yr/sequences/imported/`, which git ignores. The
committed sequence files name only the files and which animations an actor has. M4's Yuri
infantry and buildings use the same importer.

Items 10, 12 and 13 have candidates in GPL projects (`docs/design/reference-mods.md`). They are
ports at best: those projects target older engines. Each item's design note says whether
porting or writing anew is less work, and a port keeps the original copyright header and
gets a `docs/CREDITS.md` entry.

## Parts

M3 is about twice what PLAN.md expected, mostly because six mechanics need C#. It goes up
in three parts. Each was planned as a PR well under CLAUDE.md's ~3,000 lines, but M3a came
to about 10,400 changed lines, some 5,900 of them tests and test maps, so it goes up as
four stacked PRs of about 3,000 lines or fewer:

- **M3a: rules only.** Items 1 to 8, the support-power check, the art importer, the
  rules importer's additions (support powers' charge times, the plant's discount, build
  limits and the new buildings' sizes), and their test maps. Item 9's trait turned out
  small enough to come along.
- **M3b: spawned actors.** Items 10 and 11 ([note](m3b-spawned-actors.md)).
- **M3c: units acting on units.** Items 12 and 13.

The milestone's acceptance (PLAN.md) is checked at the end of M3c: every M3 row of
FEATURES.md ✅ with a test map, `make check` and `make test` clean, and a 20-minute skirmish
between AIs on both sides without exceptions. Each part runs that skirmish too, so a
regression shows up in the part that caused it.

## Open questions, answered in each item's note

- Which infantry fire from a battle fortress and with which weapon, and how the original
  places its fire ports (item 5).
