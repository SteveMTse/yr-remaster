# M9 — the particle systems that a mission plays

A trigger of a map can put one of the game's particle systems at a waypoint (the action `Particle Anim at`, 88). The
first game's missions do so for smoke and for sparks. This note fixes how the import finds the system, what ours show,
and the tests, before any of it is built.

Sources: FinalAlert 2's tables and code, which EA published under the GPL (`FAData.ini`; `ListParticles` in
`functions.cpp`); ModEnc's public pages on `ParticleSystems`, `Particles`, `BehavesLike`, `HoldsWhat`, `Spawns`,
`SpawnFrames`, `SpawnRadius`, `SpawnCutoff`, `Slowdown`, `SpawnTranslucencyCutoff`, `ParticleCap`, `Lifetime`,
`Velocity`, `Deacc`, `WindEffect`, `MaxEC`, `StateAIAdvance`, `EndStateAI`, `DeleteOnStateLimit`, `Translucency`,
`SparkSpawnFrames`, `SpawnSparkPercentage`, `XVelocity`, `YVelocity`, `MinZVelocity`, `ZVelocityRange`, `Gravity`,
`ColorList`, `ColorSpeed`, `LightSize` and `OneFrameLight`; the engine's code; Wenbo's files, through the importer, for
every number and every image. No number from his files is typed here.

## What the original does

- **Which system.** The action's number picks a particle system as the game counts them: the rules' `[ParticleSystems]`
  list from 0, and after it the systems that a section names without the list naming them, in the order in which the
  game meets them. FinalAlert 2 offers the `[Particles]` list for the number instead, but the original's own missions
  show that the game counts systems. No source says in which order the game meets those that the list leaves out.
- **Smoke** (`BehavesLike=Smoke`). While it spawns (`Spawns`), the system makes a particle of its `HoldsWhat` every
  `SpawnFrames` frames at a random point within `SpawnRadius` of its place, as long as fewer than `ParticleCap` of them
  are out. Past `SpawnCutoff` particles it spawns more slowly (`Slowdown`), and past `SpawnTranslucencyCutoff` the new
  ones are fainter. It lasts `Lifetime` frames, and for ever at -1.
- A smoke particle floats at least 5 leptons above the ground. `Velocity` is its speed, which `Deacc`, a factor, takes
  away over its life: the less of that, the higher it floats. Every 10 / `WindEffect` frames the wind pushes it by a
  step of its direction. Its frame is its state, which goes up by one every `StateAIAdvance` frames. With
  `DeleteOnStateLimit` it ends when its state reaches `EndStateAI`; otherwise once `MaxEC` frames have passed, and a
  random bonus of one to `MaxEC` more. It is as see-through as its `Translucency` says, which is constant.
- **Sparks** (`BehavesLike=Spark`). For `SparkSpawnFrames` frames, each frame with the chance `SpawnSparkPercentage`,
  the system makes a spark of its `HoldsWhat`. With `OneFrameLight` it lights a circle of `LightSize` for one frame.
- A spark is one pixel. It is the first colour of its `ColorList` at first, moves on to the next at `ColorSpeed`, and
  keeps the last. It starts with a speed along each axis that `XVelocity`, `YVelocity`, and `MinZVelocity` give or take
  `ZVelocityRange` set, falls by `[AudioVisual] Gravity`, and ends where it touches the ground, or once `MaxEC` frames
  and a bonus have passed.

## Ours

- **The import.** `triggers_dump.py` names the system by its place in the rules' list, which a map may add to. A
  number past the list's end stays a number, and `mission_data.py` leaves the action out, saying so: no source says
  which system the game would play. `particle_systems.py` writes, for every system of the list that ours can show, an
  actor of the system's name that inherits `^SmokeSystem` or `^SparkSystem` (`mods/yr/rules/particles.yaml`), with the
  numbers of the system and of its particle, and a sequence of the particle's frames for smoke. Ours show smoke that
  spawns and that no wind moves, and sparks. The lint reports a mission that plays a system which isn't written.
- **`PlayParticles` (`Particles`)** puts that actor at the waypoint, owned by nobody, as `CreateCrate` puts a crate.
  The actor shows nothing itself. Its trait puts the particles out as effects, which change nothing in the game and so
  draw their chances from the local random, as upstream's `FloatingSprite` does. Each is drawn only where the player
  sees its place. Whatever decides when the actor goes is the same on every computer: it goes when its time is over,
  and the particles that are out live on without it.
- **Smoke** (`SmokeSystem`): every `SpawnInterval` ticks, while fewer than `Limit` of its particles are out, a particle
  at a random point within `SpawnRadius` of the actor's place, `Height` above the ground, for `Lifetime` ticks or for
  ever. A particle rises by `RiseSpeed` in its first tick, and in each tick loses `Slowing` thousandths of its speed.
  It shows the frames of its `Sequence` one after another, at the sequence's pace, which the import sets from
  `StateAIAdvance` as it does for gas; with `EndsWithLastFrame` it ends after the last, and otherwise after
  `ParticleLifetime` ticks and a bonus of one to `ParticleLifetime` more, showing its last frame until then. It is drawn
  `Translucency` percent see-through. Its height and speed are kept in thousandths of a WDist (`SmokeMotion`), so that
  a slow particle still slows.
- **Sparks** (`SparkSystem`): in each of its first `SpawnTicks` ticks, with a chance of `Chance` percent, while fewer
  than `Limit` of its sparks are out, a spark at the actor's place. A spark's speed is drawn along the map's two cell
  axes, each from minus `CellSpeedX` or `CellSpeedY` to it, and upwards from `UpSpeed` less `UpSpeedRange` to `UpSpeed`
  plus it; it loses `Gravity` of its upward speed in each tick. A step along the cell axes is turned into the world's
  as `conversions.gas_wind` turns the wind's: (a, b) is ((a - b) × 724 / 1024, (a + b) × 724 / 1024). A spark goes
  `ColorSpeed` thousandths of the way to its next colour in each tick (`SparkColors`), is drawn as a line `Width` wide
  from where it was a tick before, and ends when it reaches the ground or after `SparkLifetime` ticks and a bonus
  (`SparkMotion`).
- **Units.** One of the original's frames is one tick; a lepton is 4 WDist. The import rounds a decimal speed to the
  nearest WDist and a factor to the nearest thousandth, half up, and a chance to the nearest percent. It takes a
  `Translucency` of 0, 25, 50 or 75, and leaves out a system whose particles have another, or whose numbers are
  negative where ours aren't, saying so. So it does one that lacks a number which ours can't do without, as no
  default would stand for the original's: how often it spawns, how many may be out, a spark's colours and life, and
  how long a smoke particle lasts unless it ends with its last frame.

## Rejected

- **Upstream's `FloatingSpriteEmitter`.** Its sprites move at a speed that is drawn again every few ticks, never slow
  down, are never see-through and have no cap on how many are out, and it never removes its actor. Making it do all
  that would change upstream's trait for one mod.
- **A layer of the world that plays every system, without actors.** The lint could then only check a name against a
  list of its own, and the import would write that list; an actor per system is checked as every other type is, and
  its rules hold its numbers.
- **Effects that the game's simulation shares, as gas is.** Nothing in the game depends on smoke or sparks, so their
  chances need not be the same on every computer; only the actor's own time, which ends it, is counted in the
  simulation.

## Tests

- `tests/tools/test_triggers_dump.py`: a number names the system at its place; one past the list's end stays a number.
- `tests/tools/test_mission_data.py`: the action names the system's actor; one past the list is left out, saying so.
- `tests/tools/test_particle_systems.py`: every number of a smoke system and of its particle, and of a spark system and
  of its spark, in our units; the defaults where a key is missing; a system of another kind, one that doesn't spawn and
  one whose particles the wind moves are left out; the frames of the smoke's sequence.
- Unit tests of the particles' motion, frames and colours, apart from the effects that draw them.
- The test map `mission-particles`, whose rules pin each number: a trigger puts each system at a waypoint, the actor is
  there, a smoke system's actor stays for its `Lifetime` and a spark system's goes when its `SpawnTicks` are over; a
  system for ever stays. The pictures are looked at by eye.

## Open questions

1. Which system does a number past the list's end play? Ours leave the action out.
2. `SpawnCutoff`, `Slowdown` and `SpawnTranslucencyCutoff` change how much a smoke system spawns, and how faint, but no
   source says by how much. Ours don't read them.
3. Is `Deacc` taken from the speed in each frame, or is the speed multiplied by what is left? Ours take its share of
   the speed. The pages also say that the particle's image shrinks; ours doesn't.
4. How a spark's speed is drawn along X and Y: the pages call `XVelocity` and `YVelocity` its least. Ours draw it from
   minus to plus, so that sparks fly to every side.
5. What `ColorSpeed` measures: the pages give it in minutes. Ours take it as a share of the way per frame.
6. The spark system's light for one frame: ours have none.
7. The import writes the expansion's systems, and the first game's missions play those too. Where the first game's own
   differ, its missions would show them otherwise.
