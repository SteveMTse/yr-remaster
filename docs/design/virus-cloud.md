# M4g — the virus's poison cloud

The Yuri side's virus (`virus`) is a sniper whose kills leave a cloud of poison gas where
the soldier fell. The cloud drifts with the wind and hurts every soldier it passes over,
whoever owns it, and a soldier it kills leaves a cloud of its own. This note fixes the
approach, the interfaces and the tests before any of it is built.

Sources: the engine's code, read in its source; ModEnc's public pages on `InfDeath`,
`InfantryVirus`, `SpawnsParticle`, `NumParticles`, `Poison`, `ImmuneToPoison`, particles and
their `MaxEC`, `MaxDC` and `WindEffect`; Wenbo's files, through the importer, for every number,
every count and every image. No number from his files is typed here.

## What the original does (ModEnc)

- A warhead whose `InfDeath` is 8 that kills a soldier plays the animation `[General]
  InfantryVirus` names; when it ends, the animation spawns `NumParticles` of the particle
  its `SpawnsParticle` names. A soldier marked `NotHuman`, or one in the air, spawns one.
- Those particles behave like gas: each lives its `MaxEC` frames plus a random bonus of up
  to as many again, is pushed every frame by the wind, `[General] WindDirection`'s step
  times its `WindEffect`, starts with a small random push of its own, and every `MaxDC`
  frames hurts each object in its cell with its warhead, without spread. The system has no
  owner. A particle that ends spawns its `NextParticle`, if it names one.
- A warhead marked `Poison` neither damages nor affects a type marked `ImmuneToPoison`.

## What upstream does

- **Death weapons.** `FireWarheadsOnDeath` impacts its weapon, without a projectile, where
  its actor dies, when the killing damage has one of its `DeathTypes`; not when the actor
  dies outside the world, inside a transport (`FireWarheadOnDeath.cs:106`).
- **Death animations.** `WithDeathAnimation` with `UseDeathTypeSuffix` plays nothing for
  a death type its `DeathTypes` doesn't name (`WithDeathAnimation.cs`), so a soldier killed
  only by a type neither of `^Infantry`'s two names leaves no body.
- **Effects.** An `IEffect` ticks with the world and renders itself; projectiles are
  effects that change the game, and the engine keeps them deterministic by using the
  shared random only. `FloatingSprite`, a drifting smoke, uses the local random, as it
  changes nothing. `CreateEffect` plays a sprite once where its weapon lands.
- **Ownerless damage.** Upstream's radiation (`DamagedByTintedCells`) hurts actors with the
  world actor as the attacker, so no player gets the kill.
- **Warheads.** A warhead's `Delay` holds its impact for that many ticks; `DamageWarhead`
  scales its damage by `Versus` against the armour of the hit shape nearest the impact.

## Behaviour

- The virus's weapons kill with the damage type `VirusDeath`. Every soldier
  (`^Infantry`) has `FireWarheadsOnDeath@virus`, which, on a death of that type, fires
  `VirusCloud` where it fell. Its body plays no death animation of its own.
- `VirusCloud` plays the virus death animation (`CreateEffect`) and, through `SpawnGas`,
  releases the cloud: as many puffs as the import's count, each a `GasPuff` effect at the
  spot, on the ground.
- A puff lives `Lifetime` ticks plus a random bonus of one to `Lifetime` more, drawn from
  the shared random. Every tick it moves by the wind, a fixed step the import works out from
  the wind's direction and the particle's `WindEffect`, and by its own drift, a step drawn
  at its start from the shared random, no longer than `Drift`.
- Every `PulseInterval` ticks after it starts, a puff impacts its `PulseWeapon` where it
  is, with the world actor as the firer. That weapon's `CellDamage` warhead hurts every
  actor in that cell, each by its full damage scaled by `Versus`, and no other: the gas
  hurts soldiers and, as the import's `Versus` says, anything else, the virus's own side
  included. Its damage type is `VirusDeath`, so a soldier it kills leaves a cloud too.
  It leaves a type immune to poison alone: the import gives each such soldier and vehicle
  `^PoisonImmune`, whose target type the pulse weapons don't hit.
- A puff that ends impacts its `ExpireWeapon`, if it has one, where it ends: the late
  cloud, `VirusCloudLate`, whose `SpawnGas` releases the next particle's puffs, which have
  none. A puff that drifts off the map ends without one.
- A puff is drawn, looping its animation, only where its viewer sees through the fog. It
  lies on the ground (`ZRamp: 1`), around the legs of whoever stands in it. The soldier's
  burst stands up, nearer the viewer than its cell (`Offset`) by as much as upstream's
  explosions. At their cell's depth, the terrain in front would hide the lower half of both.
  The price is upstream's explosions' too: where a building or a cliff stands just in front of
  the cell, what rises high enough in the burst shows over it.

## Edge cases

| Edge | What happens | Why | Case |
|------|--------------|-----|------|
| The virus kills a soldier | A cloud forms where it fell and hurts a soldier beside it | `FireWarheadsOnDeath@virus` | `kill-leaves-cloud` |
| Another weapon kills a soldier | No cloud | The death type differs | `other-death-no-cloud` |
| The virus's own soldier stands in the cloud | Hurt | The gas has no owner | `cloud-hurts-own-side` |
| A soldier immune to poison stands in the cloud | Not hurt | `^PoisonImmune`'s target type is among the puffs' `InvalidTargets` | `immune-spared` |
| The cloud kills a soldier | Its own cloud forms | The gas's damage is `VirusDeath` | `cloud-chains` |
| The virus kills a vehicle | No cloud | Only `^Infantry` has the death weapon | `vehicle-no-cloud` |
| A vehicle stands in the cloud | Hurt only as `Versus` says | `CellDamage` scales by armour | `vehicle-takes-versus` |
| A soldier stands next to the puff's cell | Not hurt by it | Only the puff's cell | `neighbour-cell-spared` |
| The wind blows | The cloud drifts downwind, reaching a soldier there, never one upwind | The wind's step | `drifts-downwind` |
| The cloud's time runs out | The late puffs take over, then nothing is hurt | `ExpireWeapon`, then none | `cloud-runs-out` |
| The virus kills a soldier on the deck of a high bridge | The cloud lies on the deck: it hurts a soldier there, and none under the bridge | `Surface` | `on-high-bridge` |
| The wind blows a cloud off the side or the end of a bridge | It goes on over the ground there, and hurts whoever stands on it | The puffs follow the nearest surface | `off-high-bridge`, off the end |
| A soldier inside a transport in the cloud | Not hurt | Not in the world | `passengers-untouched` |
| A soldier dies inside a transport | No cloud | `FireWarheadsOnDeath` needs the world | none: only a transport's death kills its passengers, by its killer's damage |
| The virus dies of its own cloud | Its own cloud forms | It is a soldier | none: the chain case covers it |
| A cloud drifts over the edge of the map | Its puffs end there | Off the map | none: needs a wind and a map edge the test map can't time |
| Two puffs share a cell | Each hurts its occupants | Each puff pulses | none: the count is the import's |
| A soldier killed in the air or one the original marks `NotHuman` | A full cloud, where the original makes one puff | A gap (open question 1) | none |

## Alternatives

- **Gas as actors** (`D-122`): an invisible actor per puff with a `PeriodicExplosion`
  would reuse traits, but needs movement of its own for the wind all the same, and adds
  an actor to the world, the actor map and every actor query for each puff; an effect
  is what upstream's projectiles already are.
- **A spread warhead** for the gas's damage: it reaches by distance rather than by cell,
  and scales by distance unless every falloff step is full (D-123).
- **The damage on the dying soldier's owner, or on the virus's:** the original's gas has
  no owner, and a cloud that outlives its virus would have none to credit.
- **The death animation in each soldier's own sequences**, as upstream's radiation deaths
  are: it is one animation for every soldier, so one image plays it.
- **Typing the images' files in committed sequences:** the effect rows of the art import
  read them from his art rules (D-126).

## Interfaces

- **`SpawnGasWarhead`** (`OpenRA.Mods.YR/Warheads/SpawnGasWarhead.cs`): `Count`, `Image`,
  `Sequence`, `Palette`, `Lifetime`, `MaxLifetime` (the most a puff lives, random bonus and
  all; none when 0), `PulseInterval`, `PulseWeapon`, `ExpireWeapon`, `Wind` (a `WVec` per
  tick), `Drift` (a `WDist` per tick). Releases `Count` puffs on the surface nearest to the
  impact.
- **`GasPuff`** (`OpenRA.Mods.YR/Effects/GasPuff.cs`): `IEffect`; its movement and pulses
  are the pure `GasPuffMotion` (`OpenRA.Mods.YR/GasPuffMotion.cs`: position, age, lifetime
  and the ticks between pulses), with NUnit tests.
- **`CellDamageWarhead`** (`OpenRA.Mods.YR/Warheads/CellDamageWarhead.cs`):
  `DamageWarhead` that hurts the actors in the impact's cell, on the surface nearest to the
  impact, each at the hit shape nearest to it.
- **`Surface`** (`OpenRA.Mods.YR/Surface.cs`): the ground, or the deck of a high bridge over
  it, whichever is nearer to a place: where on it the place lies, and who stands on it in
  that cell. The engine measures heights from the ground alone and lists a cell's actors by
  its movement layer, so whatever lies on the ground, as the gas and the chaos drone's
  burst do, asks here.
- **Rules:** `^Infantry`'s `FireWarheadsOnDeath@virus` and `^PoisonImmune`
  (`rules/defaults.yaml`), whose target type a frozen actor drops as its others; `virus`
  (`rules/yuri-infantry.yaml`), which inherits upstream's sniper with its own rifles and
  no cash to deliver, and so its red transport pip and its fire out of an open-topped
  transport (`rules/open-topped.yaml`, with the virus's rifles); its weapons with
  `DamageTypes: VirusDeath`, and `VirusCloud`, `VirusCloudLate` and the two pulse weapons
  (`weapons/virus.yaml`). The virus asks for a radar, so the psychic sensor provides
  `radar` (`rules/soviet-structures.yaml`), as upstream's radars do. That reaches beyond
  the virus: every type that asks for a radar, the Yuri tech centre among them, can be
  built with the sensor, where no Yuri building gave a radar before.
- **Importer** (`tools/import/ini_mapping.toml`, a block of M4g's): a `[[gas]]` row
  that follows `[General] InfantryVirus` to its animation, its particle and that
  particle's next, and writes the counts, lifetimes, pulse intervals, wind steps and the
  pulse weapons' damage and `Versus` into the four weapons
  (`tools/import/rules_from_ini.py`), and is reported where our rules lack one of them;
  `[[flag_inherit]]` rows that give the infantry and vehicles marked `ImmuneToPoison` the
  template; the virus's own weapons through the usual weapon rows; the images of the death
  animation and the two particles through effect rows in
  `tools/import/art_sequences.toml` (D-126). Tests in `tests/tools/`.
- **AI:** the bot trains `virus` among its Yuri soldiers.

## Test maps

`virus-cloud`, with the cases above. The map's weapons have its own numbers — count,
lifetimes, pulses, wind, damage — so no case depends on the import, and it measures what a
cloud does by the health of the soldiers it places, since a script can't see effects. Each
case is shown to fail under a break of the rules, but for those that only the game's code
decides, which M4g's report names.

## Open questions

1. The original makes one puff for a soldier marked `NotHuman` or killed in the air; ours
   makes the full cloud.
2. The original's puffs appear as the death animation ends; ours as it starts.
3. How many puffs does an ending particle make of its next? Ours makes one, where
   ModEnc's note on smoke systems says each successor comes twice.
4. A soldier the virus or its cloud kills falls without a cry: none of `^Infantry`'s
   `DeathSounds` names `VirusDeath`. Which sound the original plays, if any, is left to M5,
   with the other sounds.
