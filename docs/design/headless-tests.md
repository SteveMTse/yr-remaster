# Design: test games without a window (`run_test_map.py --headless`)

A test map plays at the pace of a game somebody watches: forty milliseconds a tick, and a picture for
every tick. Nobody watches it. The Mac plays one game at a time, and four sessions and the cluster's agent
wait for it in one queue, so the pace of a test game is the pace of the work. While the cluster's
model keeps the graphics processor busy, drawing slows a game further.

## What sets the pace

The simulation counts ticks. It is lockstep: replays and network games already rely on a tick's result not
depending on when it runs or on what is drawn. The few places where the engine does look at the clock are
listed below. Three things outside of the simulation set the pace:

1. **A tick's length.** The game loop starts a tick when the last one's `Timestep` is over.
2. **A frame a tick.** `Game.Loop` draws at least one frame after each tick, unless the window is
   minimized (`Renderer.WindowIsSuspended`).
3. **A limit on frames a second**, if the player has set one: with a minimized window the loop still
   counts the frames it doesn't draw, and starts no tick between two of them.

## The approach

- **`OpenRA.Platforms.Null`** is a platform like `Default` and `Metal`: the engine loads it when it is
  told `Game.Platform=Null`. Its window says it is minimized, so the loop draws nothing; its textures know
  their size and keep no picture; its sounds never end. No engine patch is needed, and nothing in the
  mod knows of it. It says a line of its own when it starts: the engine replaces a platform that fails by one
  with a window, and `run_test_map.py` gives up a headless game that hasn't said the line.
- **Ticks of one millisecond.** The engine starts a map given on the command line with the lobby option
  `gamespeed default`, whatever speed the map's rules or the mod's `DefaultSpeed` name. (A map that locks
  the option would keep its own and play at the usual pace; none does.) So the speed called
  `default` is the one whose `Timestep` changes, and only in a copy of the mod's manifest
  (`tools/testmaps/headless.py`): players never see it. The copy lies in `build/testmaps/headless/yr`;
  every other entry of that folder is a link to the mod's own, and `Game.Mod=<folder>` makes the game
  take the mod from there.
- **Lua's seconds stay.** `DateTime.Seconds(n)` turns seconds into ticks by the `Timestep` of the speed
  that the manifest names as `DefaultSpeed`. The copy names one with the usual length there, so a
  script waits as many ticks as ever.
- **Orders** wait for a number of frames that the game counts by its ticks, not by the clock.
- **The end of a game.** Once every side has won, lost or has no objectives, the engine waits 1.5 seconds of
  the clock, then pauses the world for good, its scripts included. Those are 37 ticks in a window and
  hundreds without one, so a script that goes on after that could pass headless and stand still when it is
  drawn. The test maps' shared rules (`test-map.yaml`) set the wait to nothing, and both games end at the
  same tick. A map with other rules keeps its wait, so what its script does after the end counts only when
  it is drawn.
- **`run_test_map.py --headless`** makes the copy and adds the arguments. Everything else is the same
  run: the same support folder, log, verdicts and exit codes.

## What a headless run doesn't show

- **Whatever draws.** No frame is drawn, so a renderer that throws, or draws the wrong thing, passes.
  Each map that a change touches is still played once as it is before its PR, and screenshots,
  `render-parity`, `perf-skirmish` and the benchmarks need the real platforms by their nature.
- **Sounds, music and films** never end. A film in full screen pauses the world until it has been shown, so a
  headless game stands still there until the runner's timeout.
- **A time limit** for the game. `TimeLimitManager` turns its minutes into ticks by the `Timestep` of the game's
  speed, so it would last forty times as many ticks; no map sets one. The statistics that observers see
  are sampled by the same measure.

## Rejected

- *Shorter ticks alone.* They bring most of the gain (see "Measured"), but the loop still draws a frame a tick,
  with the graphics processor that the cluster's model needs, in a window that takes the screen from
  whoever works at the Mac.
- *A map rule, `MapOptions: GameSpeed`.* The start from the command line overrides it, without a word.
- *A shorter `Timestep` for the default speed, with nothing else changed.* Lua's seconds would become
  forty times as many ticks, so a script would wait forty times as long.
- *A dedicated server.* It relays orders and simulates nothing.
- *An engine patch that skips drawing.* The platform interface already allows it.
- *A replay instead of a game.* A replay shows that a game repeats itself, not that new rules work.

## Tests

`tests/tools/test_headless.py` (the changed manifest, also of the mod itself, and the copy) and
`tests/tools/test_run_test_map.py` (the option, its arguments, and a game that opens a window after all). That
the game is the same one is shown by its maps: see "Measured".

## Measured

Five maps, played headless on 21 December 2026 and compared with their last run in a window, up to a day
older. Every case had the same verdict and the same details in both, word for word. The time is that of the
whole run, about five seconds of which the game takes to start:

| Map | Cases | As it is | Headless |
|---|---|---|---|
| `berserk-gas` | 25 | 121 s | 11 s |
| `bunker` | 6 | 79 s | 12 s |
| `combat` | 1 | 75 s | 11 s |
| `yuri-base` | 18 | 66 s | 11 s |
| `high-bridge` | 9 | 36 s | 11 s |

"As it is" means drawn by OpenGL, as test runs are unless told otherwise. `berserk-gas` drawn in the same way but
with the short ticks took 16 s, again with the same verdicts and details.
