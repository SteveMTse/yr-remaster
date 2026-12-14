# Reference projects for YR mechanics

M2 studied two GPL-3.0 OpenRA projects that already have Yuri's Revenge content.
Nothing has been copied yet. Before any port, copy from the commit named here,
keep the original copyright header, and add the file to `docs/CREDITS.md`.

| Project | License (checked 2026-12-12) | Engine it targets | Last push |
|---------|------------------------------|-------------------|-----------|
| [cookgreen/Yuris-Revenge](https://github.com/cookgreen/Yuris-Revenge) | GPL-3.0 (`COPYING`) | `release-20200503` | 2024-11 |
| [MustaphaTR/Romanovs-Vengeance](https://github.com/MustaphaTR/Romanovs-Vengeance) | GPL-3.0 (`LICENSE`) | a fork of the engine (`MustaphaTR/OpenRA`) | 2025-07 |

Both target engines years older than ours (`release-20250330`), so any trait is a
port, not a drop-in: trait interfaces, activities and the condition system have
changed since. Upstream ra2 already covers mind control, carriers, mirage,
chrono miners, rad beams, garrisons, disguise and cloaking, so only the gaps
below matter.

## Candidates, by the mechanic they would cover

| Mechanic (rows in `docs/FEATURES.md`) | cookgreen/Yuris-Revenge | Romanov's Vengeance | Milestone |
|---------------------------------------|-------------------------|---------------------|-----------|
| Slave miner and slaves (`SMIN`, `YAREFN`, `SLAV`) | `SlaveMinerMaster`, `SlaveMinerSlave`, `SlaveMinerHarvester` and its activities | — | M4 |
| Missile spawners (`V3`, `DRED`, `BSUB` and their missiles) | `MissileSpawnerMaster`/`Slave`, `ShootableBallisticMissile` | `MissileSpawnerOldMaster`/`Slave`, `BallisticMissileOld` | M3, M4 |
| Tank bunker (`NATBNK`) | `Bunkerable`, `BunkerCargo`, `BunkerPassenger`, `EnterBunker`, `AttackBunkered` | — | M3 |
| Tractor beam (`TELE`) | `Tractable`, `TractorWarhead`, `TractionFallToEarth` | — | M4 |
| Berserk gas (`CAOS`) | `Berserkable` | — | M4 |
| Terror drone infection (upstream's `dron` only leaps, like a dog) | — | `InfectRV`, `InfectableRV`, `AttackInfectRV` | M3 |
| Temporal erase (upstream's `cleg` only damages and freezes) | — | `AffectedByTemporal`, `TemporalDamageWarhead` | M3 |
| Grinder, money from units (`YAGRND`) | — | `StealResourceWarhead` is related; no grinder trait | M4 |
| Map import from the original's `.map` files | `ImportRA2MapCommand` | `ImportRA2MapCommand` | M5, M7 |

Gattling spin-up, the psychic dominator and genetic mutator powers, the
infantry-fed power plant and cloning vats have no candidate in either project.
We write those in M4.
