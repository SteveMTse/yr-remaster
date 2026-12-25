# The missions' maps

`make missions` makes the campaign's missions from the player's own files: each a map folder that the engine loads as
any other. What a mission does once it runs is in [mission-player.md](mission-player.md). This note tells how its map,
its rules, its players and its ground come about.

## The steps

`tools/import/build_missions.py` makes each mission that `missions.toml` lists.

1. The engine's utility takes the map out of the archives. `mapsmd03.mix` holds the maps; it is a package of the
   installer's own, "Campaign Missions", which skirmishes don't need.
2. `triggers_dump.py` reads the map's triggers, teams and houses, and `mission_data.py` writes `triggers.yaml`.
3. `mission_rules.py` writes `rules.yaml` and, if the map changes a weapon, `weapons.yaml`.
4. `mission_map.py` writes a frame: a `map.yaml` without ground and actors, but with the players, the bounds, the title
   and the list of rules.
5. `--import-mission MAP FRAME FOLDER` adds the ground and whatever stands on it, and saves the map.
6. Our own part, `mods/yr/missions/<id>/`, lies in the folder from the start: `mission.yaml` with the goals.

A mission is made whole in `generated/` and only then put in place, so that one that fails leaves the last good one.
Everything that is written is in folders that git ignores.

The menu lists the missions through the engine's own browser: `mods/yr/missions.yaml` names their folders in the
campaign's order. It shows a mission's name and briefing, which come from the player's string table, and lets them
choose how hard it is. A map in it has the visibility `MissionSelector`, so that no skirmish offers it.

## What a map changes of the rules

A map may hold sections of the original's rules, which the game reads over its own. We import the rules twice, as the
game has them and as the map changes them, and write **the difference of the two imports**. So a map can change
whatever the import knows, with no second list of what that is, and a value that it repeats unchanged writes nothing.

- What only the plain import wrote goes back to what our own rules say, or is removed.
- A type that no longer takes a template of ours, such as a house that a map closes to soldiers, loses the traits that
  the template brought. The engine can remove what a type inherits, but not that it inherits it. Where our type has the
  trait by itself as well, it stays as the template has it, and that is printed.
- A type of the map's own is a **twin**: it inherits the actor of ours that its `Image` names and looks like it, but its
  own section says what it needs before it is built, in place of what the model's says. Where that, or any list that
  says what a type needs, names nothing, and nothing of ours hides the type for another reason, the import stops: no
  mission has such a type. One whose image we lack is left out, and named in the output. If we have an actor of the
  type's own name, it is that one.
- What the map changes and nothing of ours reads, or what ours can't have, is printed: a section with its keys, or the
  value and what is wrong with it.
- The original's rules name some prerequisites by what a building does (`PROC`, `TECH`). They become the names that our
  buildings give for the same. A building of ours that gives none yet, since nothing in a skirmish asks for it, gives
  its own (`ProvidesPrerequisite@mission`). A name that not even the original's rules have a building for is left out
  and printed, and the type needs what is left; any other that ours can't provide stops the import. A map that says anew
  what is of a kind (`PrerequisiteTech`) has that printed as something that nothing of ours reads.
- What the player may build is worked out for the house that the map gives them. The original asks for the house's level
  and, by `RequiredHouses` and `ForbiddenHouses`, for its country, by that one's own name and not for the one that it
  stems from (D-219); ours for prerequisites. So a type that the house may build loses those that go by who builds
  (`player.soviets`). It keeps those that go by what the player has, so that a captured factory makes its own side's
  types. Where the map leaves alone what the type needs, ours say it, unless they say that nobody builds it, or no more
  than who does: then the original's list says it. Where a map has the type need something else, the map's list says it.
  Either list takes the place of all that ours stood for, the factory too, and only what hides ours for another reason
  stays, such as a technology that has to be stolen. A factory of the type's kind that the list names hides the type
  until it is there, as ours do: a tank that the map has made in the other side's factory asks for that one alone. A
  list that names a kind of building (`BARRACKS`), or no factory, lets any of that kind make it, where the original asks
  besides that the factory have a country in common with the type (`Owner`), which ours don't read; in no mission does
  that let the player build more (D-219). A type that the house may not build gets `~disabled.player`, which nothing
  provides: the computer's houses still build it, as they ask for no prerequisite but `~disabled`. That is what a type
  gets which nobody builds, by a `TechLevel` of -1.
- A type whose level a trigger changes gets a prerequisite that `MissionTechLevels` provides.

`mission_numbers.py` adds the numbers of the original's rules that every mission goes by, as the map has them: how far
a member may stray from its team, how often a house looks for a new team, by difficulty, and how many it has at a time.

## The first game's maps

A map whose name ends in `md` is the expansion's. The others are the first game's and were made for its rules, which
`game_of` in `triggers_dump.py` goes by. Ours are the expansion's, so such a map brings the difference (D-221):

- The first game's rules are laid over the expansion's, key by key, and the map's own over both. What the import then
  makes of them is compared with ours, as for any map.
- A key that the first game's rules don't have stays the expansion's. That is so for the mechanics which came with the
  expansion, and which ours have in every mission alike.
- A type that only the expansion lists gets the `TechLevel` of what nobody builds. One that such a map places all the
  same is there.
- The numbers by which a map names its buildings, sounds and AI triggers count in the first game's lists, and so do its
  name, its briefing, its speeches and its tracks.

## Players

Every house of the map becomes a player that nobody can choose, but for the one of `[Basic] Player`. Who is whose ally
comes from the houses, where the original counts whoever isn't an ally as an enemy; the engine would leave them neutral.
A house whose country takes no part in the war is no combatant, and nobody's enemy. The one called `Neutral` owns the
map; if there is none, a player of that name is added for it. One more player, `Creeps`, takes the units that nobody
controls any more and whose former owner has lost, as on every other map. The engine knows both by that spelling alone,
so a house that differs from one of them only in its capitals stops the import.

A house besides the player's own that the map puts under their orders (`PlayerControl`) names the player's as its
`Commander`: they select its units and order them about like their own ([mission-player.md](mission-player.md),
"Houses"; D-216).

Its country says for itself what side it is on and whether it takes part, or else the country that it stems from does.
One that names itself as the country it stems from stems from none. A house that fights on another side than the country
it stems from gets one of ours of its side. What it builds doesn't go by that: a house of the computer's has its teams
and its plan, and for the player the prerequisites say it.

Of what `[Basic]` says besides, `HomeCell` is the waypoint that the player's view starts at (`MissionView`),
`FreeRadar` gives them the radar without a building for it, and `IgnoreGlobalAITriggers` counts for the dump
([mission-triggers.md](mission-triggers.md)). `Theme` is the track that the mission begins with (`MusicPlaylist`). One
that the map's own game doesn't have is printed, and so is one that a trigger plays. `Brief`, `Intro`, `Lose`, `Win`
and `PostScore` name the mission's films, which play where [bink-films.md](bink-films.md) says (D-231). The rest is
dropped on purpose, as are `[SpecialFlags]` and `[Ranking]`:

| Dropped | Why |
| --- | --- |
| `Action`, `PreMapSelect` | films with no place in ours, which has no second film as a mission starts nor a map-selection screen ([bink-films.md](bink-films.md), D-231) |
| `NextScenario`, `AltNextScenario`, `SkipMapSelect`, `SkipScore`, `OneTimeOnly`, `EndOfGame` | our menu has the campaign's order |
| `CarryOverMoney`, `CarryOverCap`, `Percent`, `TimerInherit`, `StartingDropships` | no mission of ours goes on from another |
| `[Ranking]` | times for a score screen that ours don't have |
| `MCVDeploy` | whether a yard packs up, which none does in a mission of ours |
| `DestroyableBridges`, `InitialVeteran`, `FixedAlliance`, `HarvesterImmune`, `FogOfWar`, `TrainCrate`, `TruckCrate`, `FillSilos` | our missions share one setting of each |
| `TiberiumGrows`, `TiberiumSpreads`, `TiberiumGrowthEnabled` | ore grows by our own rules, in every mission alike |
| the other `Tiberium…`, `Vein…`, `Ice…`, `IonStorms`, `Meteorites`, `Visceroids` | left over from Tiberian Sun |
| `AltHomeCell`, `InitTime`, `Inert`, `Official`, `NewINIFormat`, `MultiplayerOnly`, `Briefing` | nothing in a mission goes by them |

The high bridges of upstream's mod stand for good, so a trigger that waits for one to fall never springs. The lint
warns of each.

## The importer

`ImportMissionCommand` derives from upstream's `ImportRA2MapCommand`, whose tables of overlays it needs. That
command was a copy of the engine's importer for the second generation of the games. It is now a subclass of that
importer too, which leaves of it only what differs, so that one can derive from it.

- Each thing has the name by which the triggers know it: `Structure12`, `Unit3`, `Infantry40`, `Aircraft1`,
  `Waypoint7`.
- The map lists the ground's overlays, among them the low bridges, before the things that stand on them. A low bridge
  kills, as it comes into the world, whatever on it may not stand there, which the world can tell only once it has
  loaded: a unit listed before the bridge under it would make the map fail to load. Upstream's importer lists the
  overlays last.
- A placed unit's posture, its rank, its group and whether teams may recruit it are in `MissionUnitInit`, and a
  building's flags in `MissionBuildingInit`.
- What the original lists as infantry has its place in the cell, but for those of ours that fill one, as the animal that
  swims does.
- A type that the mod lacks is left out, counted and named. So is what else the map says of a thing and ours don't have,
  such as a building's power that is switched off or its upgrades.
- Every key of the frame has to be one that the command gives the map, and `build_missions.py` looks whether each is
  there afterwards.
- The **bounds** end a little higher where a map ends with high ground. That is drawn further up, so nothing fills the
  lowest rows, and the engine makes no preview of a map without ground right below its bounds.
- A **lamp** is an actor like any other, with the light that the import of the rules gives it, and that the difference
  of the two imports changes where the map does. Upstream's importer writes a map's lamps by itself, which ours leaves
  out.
- A **wall** is an overlay in the original, whose picture says how damaged it is. It becomes an actor of nobody's with
  as much health as shows the same picture of ours. The Moon's **rocks** are overlays too. The one that stands for the
  rubble of a fallen building stays unknown, as a map doesn't say what stood there.
- The original draws a **high bridge** as overlays, one for each step along its middle. `HighBridgeDecks` finds each
  deck, and the map's rules get the engine's `ElevatedBridgePlaceholder` for it, on which units cross. A deck that
  breaks off, or that runs over the edge of the map, is only seen: it has no bridgehead at one of its ends. Its overlays
  are counted in the output.

## Theaters

The missions of Yuri's Revenge lie in six theaters. Upstream has three, as Red Alert 2 had them. `tilesets.py` writes
the new urban one, the desert and the moon, and the urban and the snowy one anew, since Yuri's Revenge added pieces to
those. The engine's `--tileset-import` reads each piece's size, height and kind of ground from the game's files. How the
kinds of ground behave is upstream's, in each theater: its files hold it before the pieces. A piece may have further
pictures, so that a field of one kind doesn't repeat itself. One that hasn't the size of its piece would stop the engine
as it loads the theater, and so would a piece without any tile, so both are left out, and named in the output. On a
machine without the game, a new theater has no pieces and an old one has upstream's.

Upstream's sequences name a file for each of its three theaters. `TheaterSpriteSequence` finds the files of the others
by the original's own rule, so no list has to name them: a building's file has the theater's letter for its second, or
`g` where one file serves all; a tree's has the theater's extension.

The tiles that show where a building or a chronoshift may go are a different case. The engine looks one up by its name
with the theater's appended, as `build-valid-snow`, and by the bare name where the theater has none of its own; upstream
names them only for its three theaters, so placing a building in the other three threw. Upstream's tiles are the same
frames in each, so `mods/yr/sequences/misc.yaml` gives the bare names those frames. The engine's sequence check doesn't
read these names in full: a building's are written in the engine's code, a minefield's have no mark, and the
Chronosphere's is read as a prefix. So `CheckFootprintSequences` checks that every theater finds each tile that the
engine looks up this way, naming the traits that draw it. It is a mod pass and a map pass rather than a sequences pass,
which the engine runs once for each theater over the same names, and for a map's own sequences with the mod's rules: the
mod's rules are checked once, in every theater, and, for a map with actor rules or sequences of its own, the map's rules
against the map's sequences, in the map's theater. `SequenceLint` holds what it shares with `CheckDeathAnimations`,
which runs the same way.

## Civilian buildings

Upstream wrote the civilian buildings of the skirmish maps by hand, and the missions place others.
`civilian_buildings.py` makes them whole, an actor and its sequences each, since the original's files say all there is
to say: `Foundation` gives the size and the offset, `Height` the height, `LeaveRubble` and a fourth picture the rubble.
Made that way, upstream's own come out as they were written, but for a few. `civilian_buildings.toml` lists the types
and their files. The import of the rules then gives them health, armour, names and garrisons, as it does all others.

The people, animals, vehicles, trees, rocks and lamps that are missing are few, and written by hand in
`rules/civilians.yaml`. So is the template of the one building that is more than a part of the land: a monument whose
head, a voxel of its own, turns and fires as long as its owner has power for it.

## Playing a mission without a person

`tools/testmaps/play_mission.py <id> [--end loses] [--difficulty hard]` plays a built mission to the end that is asked
for. It works out from the mission's triggers which of them lead there. A win comes by way of the mission's goals: for
each one in the order of `mission.yaml`, the triggers that give it to the player are a stage, those that show it to be
reached are the next, and what wins is the last (D-220). What leads to a stage is followed back over what enables or
forces a trigger and over what changes the variables that it waits for, also by the script of a team that one makes.
A goal that only another difficulty makes spring is no stage, and the run names it. A trigger of a goal that no
difficulty, each by itself, makes spring fails the run to win, even beside another one of the goal that does: a chain
that leads to it is broken. A stage of a goal that the player needn't reach (`IsRequired: false`) isn't missed if it
never comes, and where it shows that goal to be reached it counts only once the goal was given. Reaching a goal that
the run's difficulty never gives is no stage, as the game counts only a goal that it gave as reached.

`mods/yr/scripts/mission-driver.lua` reads that plan and looks once a second at what the stage still needs. Where a
trigger sleeps or waits for a variable, others have to spring first. The rest the driver brings about itself: it lands
tanks beside what has to go, sends a soldier to where one has to come or to see somebody, puts up the building that is
waited for, and has a house finish one where a trigger waits to see it finish it. Into a building that one has to come
into it sends a spy, a soldier who occupies it or an engineer who captures it, each time beginning with the next of
these ways that the building takes. Each starts beside the building, where it sees it: the engine ends at once an order
into what the unit's house has never seen. Where the driver puts a unit, nothing takes up the cell (`Mission.IsTaken`):
a big building's edge cells lie far from its centre. Once guards have killed one on the way in, those that follow it
into that trigger's buildings have a shield that the copy's rules give them, and the verdict counts such ways in: a
person would first clear the guards away or sneak past them. Where the house's attack on something wins and its damage
loses, a psychic of that house takes it over, a shot that does no harm (D-228). What has to go is what the mission
counts, so a house's buildings include those that can be neither sold nor repaired. What its tanks can't destroy in time
it kills, and the verdict counts how often. A variable of the campaign or the countdown it can't read: it waits for
these once a trigger that changes them has sprung. A stage is over once one of its triggers has sprung. If nothing new
has sprung for longer than any trigger of the plan waits by a clock or sets the countdown to, and at least twelve
minutes, the driver goes on to the next stage, and the run fails in the end even if the mission is won.

To win it harms nothing of the player's, though triggers may wait for such a loss: that is for the enemy to bring about,
as it is in a mission whose hero is taken and has to be freed. It also keeps enemies off whatever the player loses with,
which is what carries the tag of a trigger that waits for its end, and each building of a type whose last one a house
mustn't lose (`building-gone`), and kills one that hurts it from further away.

So a run shows that the goals come one after the other and lead to the end, with the mission's own triggers, teams and
houses at work and no crash or script error on the way. It says nothing of how hard the mission is, which only a person
can judge. A copy of the map is played, with rules of its own: the driver's scripts, the difficulty, a thing that counts
among the player's units and buildings, since their army, which nobody leads, may be gone before the end, and the shield
of the units that it sends into buildings. The verdict says from when the player had nothing else, so that a loss that
this thing kept off doesn't go unseen, and which trigger ended the mission.

## Rejected

- **A walk-through written by hand for each mission**, of this campaign and of the three to come: each would be a
  second account of what the triggers say.

- **Extending the import of the rules by a mode for maps.** It would write a map's values over ours, but couldn't take
  back what the game's values wrote and the map's don't.
- **Listing the files of the three new theaters in upstream's sequences.** Several hundred lines in upstream's files,
  all of which one rule gives.
- **Committing the tilesets**, as upstream does with its three. They are lists of the game's own files.
- **Naming the placement tiles for each new theater**, as upstream does for its own: three entries for each tile where
  the bare name serves every theater. **Or an engine patch** that falls back to another theater's tile: the engine
  already falls back to the bare name, which needs no patch.
- **Actors by hand for the civilian buildings.** Actors whose every number the import would write again.

## Tests

- `tests/tools/`: `test_mission_rules.py`, `test_mission_numbers.py`, `test_mission_map.py`, `test_build_missions.py`,
  `test_tilesets.py`, `test_civilian_buildings.py`, and `test_ini.py` for one file's changes to another.
- `test_play_mission.py`: what leads to a mission's end, and the copy that is played.
- NUnit: `HighBridgeDecksTest`, `MissionMapFieldsTest`, `ImportMissionCommandTest`, `TheaterFilesTest`,
  `CheckFootprintSequencesTest`.
- The test map `mission-types`, for the armed monument, the animal that swims, the cosmonaut and a building that no
  weapon harms.
- The missions themselves, each made and played (`docs/reports/M7.md`).
