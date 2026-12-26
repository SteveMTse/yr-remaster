# The original's mechanics (M11i)

Wenbo's word of 25 December asks for every feature of the original. The audit for M11i found mechanics that the
engine and upstream's mod leave out or do another way. This note covers them in the order they are built: the lobby,
low power and promotion sounds first; spies and skirmish crates next; ore growth and high bridges last. Where the
original's behaviour comes from public references (ModEnc, whose pages describe the game's rules keys) rather than
from Wenbo's files, the note says so, and the numbers still come from his files through the importer.

## The lobby (D-409)

- **Random deals the Yuri side.** The original's Random picks among every country, Yuri's among them. `Faction@random`
  in `mods/yr/rules/world.yaml` lists the countries directly instead of upstream's two random sides, so each country
  is equally likely, as in the original. The lint pass `CheckRandomFactions` fails the rules when a country that the
  lobby offers is one no random choice can deal, so a country added later can't be forgotten.
- **No fog of war.** The original's skirmish has the shroud but no fog: a cell once seen stays seen. The player's
  `Shroud` has the fog checkbox off by default; a player may still turn it on.
- **Superweapons.** The original's lobby can forbid superweapons. `LobbyPrerequisiteCheckbox@SUPERWEAPONS` grants
  `global-superweapons`, which every superweapon building now also requires. It is ticked by default, as in the
  original.

The rest of the original's options (credits, starting units, tech level, short game, build off an ally, redeployable
construction yards, crates, game speed) the lobby already has.

Rejected: a weighted random that picks a side first and then a country, as upstream does; the original weighs
countries, not sides.

## Low power (D-411)

ModEnc describes the original's rule: with too little power, building slows by the shortage times
`LowPowerPenaltyModifier`, and the pace stays between `MinLowPowerProductionSpeed` and
`MaxLowPowerProductionSpeed`. With `provided` and `drained` power, in whole percentages:

    share = provided * 100 / drained              (0 when nothing is provided)
    speed = clamp(100 - (100 - share) * penalty / 100, minimum, maximum)

and the build time is multiplied by `100 * 100 / speed` percent. Enough power keeps the normal pace.

The engine's queues slow by a flat `LowPowerModifier` each, the same at any shortage. Engine patch 0140 lets a
player trait answer that modifier instead (`IProductionLowPowerModifier`); the queues, their items and the
production tooltip ask the queue's `LowPowerModifier`, which asks the trait when the player has one. The player trait
`LowPowerProduction` holds the three numbers, which the importer writes from `[General]`. Everything is integer
arithmetic, so the simulation stays deterministic.

Rejected: setting each queue's flat modifier from the rule at the import (it can't follow the shortage); a trait
that rewrites every queue's modifier as power changes (the queues' info is shared and read-only); a modifier on each
build time from the mod side (the engine reads its own modifier in three places and offers no hook). The mission
houses' unlisted buildings (`UnlistedBuilding`) ask the queue as well.

ModEnc doesn't say which bound wins if a map gives a minimum above the maximum; the trait refuses such rules at load.

## Promotion sounds (D-410)

The original plays a sound of its own when a unit becomes a veteran and another when it becomes elite
(`UpgradeVeteranSound`, `UpgradeEliteSound` in `[AudioVisual]`), heard by the unit's owner. Upstream plays one
level-up sound for every rank. `RankSound`, a conditional trait on `^GainsExperience`, plays its sounds to the owner
when its rank's condition is granted; the importer writes each rank's sound. The engine's `LevelUpNotification` is
cleared so that a promotion isn't heard twice. A unit that is made with a rank already (a veteran factory's) stays
silent: its condition is granted before it first comes into the world, and nothing was promoted. A soldier promoted in
a garrison or a transport is heard at the transport, since a passenger's own position stays where it boarded; so is one
that a mission makes straight into its transport. A unit that gains two ranks at once plays both sounds, as upstream's
notification played twice.

## Spies (D-412)

The original lets a spy into a building whose rules say `Spyable`, and what the spy does follows from what the
building is (ModEnc): a power plant loses its power for a while, a building that stores ore loses half its owner's
money to the spy's owner, a barracks or war factory makes every soldier or vehicle the spy's owner builds afterwards a
veteran, a radar resets its owner's map, and a superweapon's charge starts again. Upstream has these effects for the
Allied and Soviet buildings, and the Yuri side's power plant, barracks, war factory and radar inherit theirs. A check of
Wenbo's rules (private) found two gaps:

- **The Yuri refinery** stores ore and is spyable, but had no spy effect. It now has the other refineries' theft.
- **The Yuri side's veterans.** Upstream gives the spied barracks' and war factory's veterancy
  (`ProducibleWithLevel`) to a list of Allied and Soviet units only. It now sits on the infantry and vehicle templates,
  so every soldier and vehicle has it, and the aircraft the war factory builds, and an import row takes it from a
  unit whose `Trainable` is off, as the engine would otherwise give such a unit its levels directly. Ships keep none,
  as no spy enters a shipyard. A mission team's rank counts from what its member already has, so a spy doesn't add one
  to it. The engine's trait goes by the owner's prerequisites, not the factory, so a unit got by a deploy, a crate or a
  script after the spy is a veteran too: a known gap (D-412).

Shipyards, construction yards, the grinder and the cloning vats aren't spyable in the original either, so they stay as
they are.

Rejected: the import making buildings spyable from `Spyable` (every spyable building already has its effect; a row
would only repeat the hand-written list) and a veterancy list per side (it would miss units added later).

## Skirmish crates (D-413)

The original's skirmish crate draws one powerup by its share in `[Powerups]`, among those a crate may give where it
lies, and `[CrateRules]` says how many crates lie about, how soon a taken one comes back and how far the gifts around a
crate reach. Upstream's crate gives one of three sums, the map, or a rank to its finder alone. Ours has one action for
each powerup that the original's skirmish crate can give: money, the map, armor, firepower and speed for everyone
around it, a rank for everyone around it, a heal of all its finder's owner has, and a vehicle. The import writes every
share, the money's sum, the reach and the spawner's numbers; a powerup whose share is none has no action. What each gift
does is upstream's or the missions' crates' traits (`GrantConditionAroundCrateAction`, `LevelUpAroundCrateAction`),
which already give to everyone near, as the original does.

The vehicle is one picked at random among those the rules mark as a crate's goodie (`CrateGoodie`), which a new
`[[flagged_types]]` row of the importer lists. The engine's `GiveUnitCrateAction` gives every unit of its list at once,
so `GiveRandomUnitCrateAction` picks one among those with room beside the crate, and is never drawn where none has.
The MCV for a player without a base stays upstream's.

Known gaps: an entry's water field isn't read, so a powerup that the original keeps off a crate at sea can come from one
here, but for the vehicle, which has no room there; a check of Wenbo's rules (private) found that no powerup without an
action has a share, but the import doesn't check it; the multipliers of armor, firepower and speed and the veteran's
levels stay upstream's, as for the missions' crates, which `mission-crates` already covers along with what armor,
firepower and speed do.

Rejected: one crate actor per powerup, drawn by the spawner (the spawner draws actors by shares too, but its lint and
the missions' crates expect one skirmish crate); the engine's unit crate with one vehicle (it would always give the
same one).

## Ore growth (D-414)

The original's ore grows denser and spreads; upstream's lies as the map laid it, but for the seeding trees. The rule
here is the released Red Alert source's (`CELL.CPP`, `MAP.CPP`; read for facts only), a stand-in for Yuri's Revenge's
own, which no source we may read documents; the switches and the rate are Wenbo's `[General]`.

A world trait, `OreGrowth`, scans the map a few cells a tick in a fixed order, spread evenly so that a scan takes
exactly `ScanTicks` (the imported growth rate) on a map of any size. Of the cells it sees, it keeps two samples, each
half a map row long: ore not yet as dense as it gets, to grow, and ore at least `SpreadDensity` dense, to spread. It
keeps cells by the original's rule: every cell while the sample has room, then each with a chance that falls as more
are offered, in place of one picked at random; a long scan keeps cells from all of it, slightly favouring its later
ones, as the original does. At the scan's end each kept cell still of ore grows a step, and each still dense enough
seeds the first neighbour, going round from one picked at random, that ore may lie on and that has none, with ore of
`SeedDensity`. A kept cell is looked at again first, as a harvester may have taken its ore since. Whether a neighbour
can take ore is the resource layer's own rule: allowed terrain, no building, no ramp. The two switches turn growing and
spreading off. Gems neither grow nor spread, as the original's don't. All randomness is the world's shared random, and
the samples' order follows the scan's.

The original's densities run from 0 to 11, ours from 1 to 12, so its "above 6" to spread is our 8; ore starts a new
patch at its least. A growth rate that comes to less than a tick is refused by the import and reported.

Known gaps: the per-ore `Growth`, `GrowthPercentage`, `Spread` and `SpreadPercentage` keys of `[Tiberiums]` aren't
read, as what Yuri's Revenge does with them isn't documented well enough to follow; and a map of the original that
turns growth off keeps it on here.

Rejected: the engine's `SeedsResource` on every ore cell (an actor per cell, and it seeds without growing); growing
every ore cell every scan (the original's samples bound the work and the growth on a large field, which a player notices
as ore that comes back slowly).

## High bridges (D-415)

The original's high bridge falls a section at a time and comes back when an engineer enters the repairers' hut beside
it; upstream's deck is a fixed layer of cells that nothing can bring down. Each step of a deck is a piece actor that the
mission import already places for the overlay there. A piece becomes a section, `HighBridgeSection`, with health and
heavy armor, aimed at and hit four steps of height above the ground beneath, where the deck lies, and only by force
fire, like a low bridge. Destroyed, it makes the three cells across the deck at its step impassable on the elevated
bridge layer, kills what stands on them, and leaves a dead section, `DeadHighBridgeSection`, in its place. Both join
the engine's bridge layer over those cells, so that the engine's bridge hut finds them from its neighbours and then
along the deck: an engineer's repair brings back every dead section and heals every damaged one, and C4 on the hut
brings the sections down, as the original's does.

The original weighs a hit on a bridge against heavy armor and its bridges' strength: each hit brings a section down
with a chance of the damage over the strength. Ours gives a section the imported strength as health, which brings it
down after the same damage on average, without a roll in the middle of a damage query, and shows on its health bar.

Engine patch 0141 lets the elevated bridge layer make part of its deck impassable and passable again, and tells each
locomotor of every cell it changes, which nothing could; it opens the bridge layer and its segment interface to the
mod, with a way to add a segment that isn't a building.

Known gaps: the original lets only the warheads that harm walls hurt a bridge, which our import doesn't read, so any
weapon that can force fire at the ground does, as at a low bridge; whether a fallen section takes its neighbours with
it isn't documented, and ours does only when the blasts of what dies on it bring the next one down; the deck's broken
ends and the explosions as it falls aren't drawn; a map's switch that makes its bridges indestructible, the repair's
sound and the units too tall to pass beneath aren't read; the deck is taken to lie four steps above the ground
beneath, as the original's do; the bots don't repair bridges; and a section a script takes away without killing it
closes the deck but leaves nothing for the hut, which, like upstream's for a low bridge, then crashes.

A map whose decks all lead nowhere keeps their pieces without the layer for them: its sections still fall and come
back, with no deck to close. A section's cells outside the map's cell layers are left out; those outside only its
playable area are kept. A section and its dead actor must lie the same way and be of the same type, or the rules
refuse them; and a dead section that two repairs reach in one tick, from two huts or two engineers, comes back once. A
mission's hut stands a step farther from a high bridge's first section, beyond its ramp, than upstream's hut looks
round itself for a low bridge's, so ours looks a step farther, for low bridges too: the missions' maps put every hut
near a high bridge within that reach, and no hut's reach spans two bridges, which the engine's hut would take on
together.

Rejected: a layer of our own beside the engine's (it would copy the engine's layer and its placeholder, and the
locomotors still couldn't be told of a changed cell); the engine's low bridge segments (they are buildings whose cells
are those of the ground, which a high bridge must leave free beneath it).

## Saved games and checkpoints (D-416)

The original saves a single-player game at any moment, from its menu, under a name. Upstream's in-game menu does the
same, and the Load menu loads any save; a loaded game replays the saved orders to the moment of the save, checks that
the replay reached the state the save recorded, and opens paused with the game menu up, until the player resumes.
Nothing had ever tried that round trip in the remaster, so the test map `game-saves` now does: it saves a game with
two AIs half a minute in, loads it, presses Resume as the player would, and checks that the replay kept in step, that
orders given before the save still finish and that the AIs go on. It found nothing broken.

What a player missed was saving more often without the menu. `Checkpoints`, after upstream's later AutoSave, saves a
single-player game by itself every five minutes of game time at the default speed (7500 ticks), keeping the newest ten
of each map as `checkpoint-<map>-<time>` saves beside the player's own, the oldest going as a new one is written, so
that a skirmish never prunes a mission's; only a moment may follow a map's prefix, so another map whose title starts
the same keeps its own. A save that can't be deleted stays, and is logged. The Load menu lists them with the rest. Command-S saves at once, as `quicksave-<time>`, a new save each time; quick saves are never deleted.
Neither saves where the menu couldn't: a replay, a game being loaded, one with other players, or one the player has
won or lost. The saves' orders never reach the simulation, so the checkpoints' timer needs no sync, and the moment in a
name is the clock's, never the game's state. The clock is local, so in the hour that daylight saving gives back a
newer checkpoint may sort before an older one and go first, a cost of names the player can read.

Rejected: upstream's AutoSave itself (it isn't in our engine, and its settings live in the engine's settings file, which
a mod can't extend without a patch); a settings page for the interval (the original has none; a known gap if it's
wanted); a checkpoint at each mission objective (the original has none, and a timed one covers skirmishes too).

Known gaps: the Command-S key can't be pressed in a headless run, so only its code's review covers it; saves belong to
the build's version, as upstream's do, so a new build's Load menu doesn't list the last build's saves.

## Game speed while playing (D-417)

The original's options let a single player move the game speed on a slider while playing. Ours set the speed only in
the lobby and the mission browser (D-400 put off a change in play, which needs an engine patch). The game menu now has
the slider, for a single player only: its steps are the mod's speeds, slowest first, and the game opens at its lobby
speed. Moving it changes only the pace, the milliseconds between ticks: engine patch 0142 gives the world a local
timestep that the order manager ticks a game by in place of its speed's. Game time, by which the simulation and Lua
reckon seconds, stays the lobby's, so missions' timers, saves and replays are as they would be at that speed. A loaded
game starts again at its lobby's speed. Other players' games keep the lobby's pace for all, so the slider isn't shown
there.

Rejected: changing the world's speed itself (it is the simulation's measure of time, shared by every player and
recorded in saves); buttons as a replay's bar has (the original's is a slider).

Known gaps: headless runs tick as fast as they can, so no test map can tell the pace; the slider's look on each screen
size waits for a drawn run.

## The score table at a game's end (D-418)

The original shows each side's score when a game ends. Ours ended on the game menu with the info window's usual
panel: in a skirmish the players' names, factions and experience, in a mission its objectives. Once the game is over,
that panel now shows a score table instead of its lists: the game's length, then a row for each side with the units and
buildings it destroyed and lost and the credits it earned, from the engine's PlayerStatistics and PlayerResources.
The local player's row comes first, then its allies', then the rest. Every side that could be played has a row, and a
mission's other sides have one once they fought or earned, which leaves out onlookers. Until the game is over the
panels stay as they were, since the table would show what the other sides have. `GameScoreLogic` sits on a container at
the end of each panel, so that the lists it hides, which its logic argument `Replaces` names, already exist.

Rejected: opening the observers' statistics panel at the end (an engine patch, and it shows only once the menu is
closed); a panel of its own in the info window (the engine fixes its tabs).

The world pauses as a game ends, and a script's triggers with it, so the test map reads the table through
`Controls.OnGameOver`, which calls back once the end's screens are up, and `Controls.VisibleTexts`, which reads the
labels on screen.

## Homing missiles' speed (D-420)

A playtester found that the Allied anti-aircraft missiles were slow and never hit aircraft. Our shots' speeds were
hand-written (D-153), so the missiles flew at upstream's generic missile speed while aircraft flew at the original's,
and some aircraft outran them; upstream also let some missiles miss their lock now and then. The import now reads a
weapon's `Speed` for every weapon whose projectile is one of our missiles, as leptons a frame, which is how it already
reads a leaping unit's weapon. Read that way, the original's anti-aircraft missile outruns every aircraft by a good
margin, as its play needs; ModEnc gives the key no unit, so the rest of our shots keep their hand-written speeds. The
anti-aircraft missiles always lock on.

## Shadows on a high bridge's deck (D-422)

A playtester saw units crossing a high bridge cast their shadows on the water far below. The engine draws every
shadow, of a sprite, a voxel model, a projectile, a parachute or an aircraft, as far below its thing as the thing is
above the ground. Engine patch 0143 lets a world trait say how far above the surface its shadow falls on a thing is,
and our `ShadowsOnDecks` answers with the surface nearest below the thing: a high bridge's deck for anything on or
over it, the ground for anything beneath it, such as a boat or a shell fired from below, and the ground under a part
of the deck that is destroyed, which the deck's layer now tells. The audit of every kind of shadow, against the
original: buildings' shadows are frames of their art, on the ground they stand on; infantry's and other sprites'
shadow frames, voxel units' projected shadows, missiles', bombs', parachutes' and aircraft's shadows all go through
the hook, straight below (D-264); a low bridge is part of the ground, so it needs nothing. A voxel's shadow still
takes the slope of the ground under a deck's cell, which is flat water on every bridge but at its ends (known gap).
Test: `high-bridge`'s `shadows` case, through the `ShadowDepth` actor property; with the trait taken away, it fails.

## Interfaces

- `IProductionLowPowerModifier.LowPowerModifier(ProductionQueueInfo)` (engine patch 0140), implemented by
  `LowPowerProduction`, whose static `Speed` is the rule above and `BuildTimeModifier` its build time.
- `RankSound` (conditional trait, `Sounds`).
- `GiveRandomUnitCrateAction` (crate action, `Units`).
- `OreGrowth` (world trait: `ResourceType`, `ScanTicks`, `Grows`, `Spreads`, `SpreadDensity`, `SeedDensity`), with
  its rules apart in `OreGrowthRules` and its sample in `OreSample` for the unit tests.
- Lua: `Resources.TypeAt(cell)`, `Resources.DensityAt(cell)`, `Resources.Lay(type, cell, density)` and
  `Resources.Clear(cell)`, for test maps that lay ore and watch it.
- `CheckRandomFactions` (lint pass, static `Check` for its unit tests).
- `HighBridgeSection` (`Way`, `DeadActor`, `Type`, `DamageTypes`) and `DeadHighBridgeSection` (`Way`,
  `RepairedActor`, `Type`), with where a section lies in `HighBridgeSections`; engine patch 0141's
  `ElevatedBridgeLayer.SetDestroyed(cells, destroyed)`, `BridgeLayer.Add(actor, cells)` and
  `Remove(actor, cells)`, with `Locomotor.UpdateCellCost(cell)` open to the engine's assembly.
- Lua: `Player.Sees(cell)`, beside `Player.HasExplored(cell)`, for test maps that tell fog from shroud.
- `Checkpoints` (world trait: `Interval`, `Keep`, `Prefix`), `QuickSaveHotkeyLogic` (`QuickSaveKey`), and
  `GameSaveFiles` (the saves' folder, timestamped names, and which old saves go).
- `World.LocalTimestep` (engine patch 0142), set by `GameSpeedLogic` through `GameSpeedSteps` (the speeds as a
  slider's steps: `Steps`, `StepOf(timestep)`, `StepAt(value)`).
- `GameScoreLogic` (logic argument `Replaces`), `GameScoreOrder` (`IsListed`, `GroupOf`); Lua for test maps:
  `Controls.VisibleTexts(id)`, `Controls.OnGameOver(func)`.
- Lua: `GameSaves.Save(name)`, `Exists(name)`, `Count(prefix)`, `Load(name)`, `ResumeWhenLoaded()`, `FromSave`,
  `Loading` and `GameOver`, for test maps that save and load.

## Tests

- NUnit: `LowPowerProductionTest` (the rule's shortage, penalty, bounds, rounding, no power at all, the build time
  and the refused rules, each by the values it reports), `RankSoundInfoTest` (a sound without its rank is refused)
  and `CheckRandomFactionsTest` (nested randoms, cycles, unselectable factions).
- pytest: the importer's rows for low power and the two rank sounds.
- pytest: the import row that takes the spied factories' veterancy from an untrainable unit.
- pytest: the crate entry's two conversions, the `[[flagged_types]]` row kind, and the committed crate rows.
- Test map `skirmish-crates`: crates that give one gift each, money, the map, a rank around, a heal of all the
  finder's owner has and one vehicle beside the crate; and a crate whose only vehicle has no room, which gives its
  money instead.
- NUnit: `GiveRandomUnitCrateActionInfoTest` (no units, and a unit without a place, are refused).
- Test map `spy-effects`: a spy in the Yuri refinery takes half of its owner's money; a Yuri soldier and a Yuri vehicle
  are rookies before a spy goes into an enemy barracks or war factory and veterans after, and so is the Yuri war
  factory's aircraft after the spy. Each case fails with its new
  piece taken out.
- Test map `skirmish-rules`: the fog stays off once a unit has gone, the superweapons checkbox is ticked, and three
  players short of power build at the rule's pace, at the floor and at the ceiling. A run with fog on fails its fog
  case.
- The promotion sound has no map check: a test map can't hear. The lint checks that every actor with the trait
  has the rank conditions it waits for.
- NUnit: `OreGrowthTest` (a scan looks at every cell once in exactly its ticks, on maps smaller and larger than it;
  what grows and what spreads; the sample keeps all until full, no more than it holds, cells from all of a long scan,
  the same cells for the same seed, and starts afresh; refused rules, a resource the world lacks among them).
- Test map `ore-growth`: thin ore grows a step at a time until it is full; full ore stays full and seeds one neighbour
  with ore of the least density; ore of the least density seeds its first neighbour only in the scan that saw it at 8,
  having grown to 9 in it; ore taken away while a scan runs doesn't come back; gems neither grow nor spread. Planted
  mistakes: growing two steps fails `grows`; spreading at any density, or a step too thin, fails `thin`; growing a
  sampled cell without looking at it again fails `gone`.
- pytest: the yes-or-no and period conversions, and the growth rows on made-up rules, a rate under a tick among them.
- NUnit: `HighBridgeSectionsTest` (the cells a section lies across, its neighbours along either way, and each side
  of a pair refused on its own for a partner of another way or type, or one that is no section of its kind).
- Test map `high-bridge-repair`: a tank's fire brings a section down and its dead actor takes its place; a falling
  section takes the soldier and tank on its cells, not one on another section nor one beneath; a tank can't cross
  where a section fell; engineers that clicks send into two huts in one tick bring each fallen section back once; the
  repair heals a damaged section; the tank then crosses; and C4 on a hut brings every section down with the tank on
  the deck. Planted mistakes: a deck left passable fails `blocked`, units left standing fail `falls`, a hut that
  doesn't know high bridges fails `once`, and so do a hut that looks only as far round itself as upstream's and a
  repair that asks whether the dead section is gone rather than going. `high-bridge` still passes.
- Test map `high-bridge-no-deck`: a map with pieces but no deck layer loads, and a piece destroyed there leaves its
  dead actor; a piece at the map's edge, outside its playable area but for the cell by which a hut beside it finds it,
  falls, and an engineer in that hut brings it back. Planted mistakes: a section that needs the layer fails the map's
  load; cells kept only inside the playable area crash the hut in `border`.
- pytest: the bridges' strength on every section, and a strength of none kept hand-written.
- NUnit: `GameSaveFilesTest` (names carry the moment and sort as it does; which old checkpoints go, never other saves
  nor another map's; a map's prefix from its title).
- Test map `game-saves`: a save is written, loads, keeps in step, goes on, and never more checkpoints stay than kept.
  Planted mistakes: a change only the loaded game makes ends it out of step, and the cases left never report; keeping
  a hundred checkpoints fails `checkpoints`.
- NUnit: `GameSpeedStepsTest` (slowest first, ties by name, a pace's step and the nearest, a slider's value within the
  steps, no speeds refused). The `game-saves` map's loaded game opens the game menu, which builds the slider headless.
- NUnit: `GameScoreOrderTest`. Test map `game-score`: tanks win the game; the table's rows, columns and time line are
  checked against the players' statistics, and the panel's own list is out of sight. Planted fault: a column showing
  losses as kills fails `counts`.
- pytest: `test_rules_from_ini_missile_speed.py`. Test map `aa-missiles`: an aircraft faster than upstream's missile
  flies straight away from an anti-aircraft site five times, and is hit every time; with the old speed it is hit
  none.
