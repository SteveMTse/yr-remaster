# The mission player: the original's triggers, played by the engine

M7 to M10 rebuild 38 missions. What happens in one is data in its map: triggers, teams, scripts, variables and
waypoints, which `triggers_dump.py` reads (`mission-triggers.md`). This note covers what plays them: one interpreter in
C#, the files a mission is made of, and how they are built. The decision to interpret rather than translate is D-190.

Nothing here comes from a map. The rules come from ModEnc, from the mission editor and from the Red Alert source that EA
published under the GPL (`docs/CREDITS.md`). Where those are silent the choice is ours, and "Open questions" lists what
is still to be compared with the original in play.

## What a mission is made of

`make missions` writes one folder for each mission, `mods/yr/maps/campaign/<id>/`, which git ignores:

| File | Holds | Written by |
| --- | --- | --- |
| `map.yaml`, `map.bin` | the terrain, the players, every placed object under its own name | `--import-mission` |
| `triggers.yaml` | waypoints, variables, tags, triggers, teams, scripts, AI triggers and the houses' plans | `mission_data.py` |
| `rules.yaml`, `weapons.yaml` | what the map changes of the rules for itself; the second only if it changes a weapon | `mission_rules.py` |
| `mission.yaml`, `<id>.lua` | our part: the goals, by string ID, and what must differ from the original | copied from `mods/yr/missions/<id>/` |

Only the last row is in git. It names strings, triggers and objects by ID and holds no number of the original's. The
texts that a mission shows need no file: the mod loads the player's whole string table.

The map lists its rules in this order: `yr|rules/campaign.yaml`, `rules.yaml`, `triggers.yaml`, `mission.yaml`.
`campaign.yaml` is ours and committed: it puts the traits below on the world, the players and the units, and takes the
skirmish traits away. It also says what each type counts as, by the original's own lists of infantry, vehicles, aircraft
and buildings, in which whatever hovers is a vehicle; ours counts ships apart from those.

## The traits

| Trait | On | Does |
| --- | --- | --- |
| `MissionTriggers` | the world | holds the waypoints, the variables and the tags with their triggers; looks at the triggers every tick and runs their actions; keeps the countdown and a census of what every house has and lost, and what the player discovers |
| `MissionTeams` | the world | holds the team types and scripts; makes teams, moves them through their scripts and breaks them up |
| `MissionHouses` | the world | holds every house's plan: its base, whether it produces, its AI triggers; builds and replaces what the plan asks for |
| `MissionActor` | every unit and building | says what the actor counts as, keeps its tag and its team, and tells both what happens to it |
| `MissionBridge` | every bridge that can fall | tells the tags on the cells beneath it as it does |
| `MissionPosture` | every unit that moves | what the unit does while nobody orders it about |
| `MissionRadar` | every radar | tells the record of what the player discovers when a spy darkens the map by getting into a radar of the player's |
| `MissionGoals` | the world | gives the player the mission's goals, notes those that are reached, and ends the mission |
| `MissionView` | the world | does with the player's screen what the mission asks: has the view start at a waypoint, moves the camera, keeps it to a part of the map, takes no input, darkens the radar, opens a tab of the sidebar, says what the countdown counts to |
| `MissionTechLevels` | each player | says which of the types whose level triggers change the house can build |
| `MissionCameoFlash` | each player | has a type's picture flash in the sidebar |
| `MissionSounds` | the world | holds the sounds and speeches that the mission names, and plays them |
| `ChronoScreen` | the world | takes the colour out of the player's view and lets it come back |
| `Cheers` | every soldier | draws it cheering once, as long as it has nothing to do |
| `MissionObjectives`, `LuaScript` | the engine's | the player's objectives, and the mission's own script |

The plans are on the world and not on each player because a map's rules change every player alike. `MissionTriggers`
ticks before `MissionTeams`, and that before `MissionHouses`, so what a trigger starts begins in the same tick.

## Time

A mission counts in the original's seconds, of 15 frames. One of its frames is one of our ticks, as for every rate and
speed the import reads, so a mission second is 15 ticks. Timers, waits and units keep the pace they had to each other.
The countdown shows mission seconds, as the original's does.

## Tags and triggers

An object, a cell or a team carries a **tag**, at most one. A tag holds one trigger, or a chain of them that share it:
a trigger may link to a second, which then has no tag of its own. A trigger has **events** and **actions**: once
every one of its events is met it *springs*, and runs its actions in order.

**Three kinds of event.** A *state* can be looked at any time: credits, time gone by, what still stands. It is met while
it holds. An *occurrence* passes in a moment: something was entered, hit or destroyed. The trigger remembers it until it
starts over, so that "destroyed" and "thirty seconds gone" can be met in either order. A *variable check* is a state
that the others wait for: while one isn't met, wherever it stands in the list, the trigger looks at nothing, and once it
is met the trigger forgets what it remembered and its clock starts, since ModEnc says that only what comes after the
variable is set counts.

**When.** An occurrence is looked at on the tick after it, in the order in which they came, by the triggers of the tag
of what it happened to that listen for such a one. Then every tag in the order of the file takes the tick's look, at how
things stand. What an action brings about, such as a death, is for the next tick, and so is a trigger that an action
enables: a chain of triggers may wait for the same event, each of which enables the next, and one event is to spring
one of them.

**The clock** of a trigger starts when it is enabled, which for most is the start of the mission, and again each time it
springs. "Time gone by" and "a random delay" read it. The random delay is drawn when the clock starts, from half to one
and a half times its value.

**How often** is the tag's:

| Repeat | What happens when a trigger of the tag springs |
| --- | --- |
| `Once` | its actions run, and the tag is gone with every trigger it holds, once those of them that are due in the same look have run theirs |
| `OnceAll` | as `Once`, but what happens to a carrier counts only while it has happened to each of those that carry the tag by then, also to who has come since |
| `Always` | its actions run, and it forgets its events and starts over; the tag's other triggers go on as they were |

In Red Alert's source a carrier lets go of such a tag as it meets the event, and the actions run once none is left. Ours
keeps the carriers until the actions have run, since some of those are for them: to change hands, to be sold. Whoever is
gone without having met the event isn't waited for, but springs nothing by that either.

**Enabled.** A trigger that is disabled looks at nothing and remembers nothing. Enabling one that is enabled already
changes nothing. The community's headers of Yuri's Revenge (YRpp, `TriggerClass::Enable`) have that start its clock
again, but then one of the original's own missions couldn't be won as it means to be: a trigger that repeats would start
the clock of the one that wins it over and over. One that is gone can't be enabled. One that is forced runs its actions
at once, whatever its events say and whether it is enabled or not, and then its tag goes the way of its repeat. One
without events never springs by itself, but waits for another to force it. A trigger that is running its actions can't
spring again inside them.

**Whose.** Every trigger has a house. "Its credits", "no factory left" and the counts of what was lost speak of that
house; an event with a house of its own speaks of that one. Where a house has to bring the event about, as in
`EnteredBy`, -1 is `Anyone`; one that looks at a house, as `AllDestroyed` does, needs its name.

**Difficulty.** A trigger that the mission's difficulty leaves out isn't there at all, and an action on it does nothing.

**The countdown** runs from the moment its time is set. The timer's own actions stop it, have it run on and add to its
time. It runs out once, and then stands, whatever starts it, until it is set again or has time added.

**As it was then.** By the time that a trigger looks at an occurrence, the carrier may be dead, and have neither health
nor owner. So whoever raises one says with it whose the carrier was and what health it had.

**Lost without dying.** A house loses a unit or a building also when another side takes it, by an engineer, by mind
control or by the psychic dominator: the triggers that wait for its loss spring, those that wait for an engineer to come
in before them, and it counts among what its house has lost. It keeps its tag, but for a team's. Whoever is aboard a
transport that is taken is lost with it. What a trigger or a script gives to another house isn't lost, nor is what goes
back to its owner, nor a house in the street that soldiers move into or lose: those whom another side takes in it are
lost, and the house isn't, for anybody (D-206). An engineer or a spy who goes into a building for good is lost to some
of the triggers, though not to his house's count. (D-215)

**Given away under control.** What a trigger or a script gives to another house stays under the control that somebody
has over its mind, and goes back to its first owner once that ends. So does whoever rides along (D-215).

## The events

Each is a class `<Name>Event` in `OpenRA.Mods.YR/Missions/Events/`, named as `trigger_types.toml` names its number, and
its fields are its values in `triggers.yaml`. M7 plays these; each later campaign adds its own.

| Names | Kind | Met when |
| --- | --- | --- |
| `Never` | state | never: such a trigger is there to be forced |
| `AtOnce` | state | always: the trigger springs as soon as it is enabled and its other events are met |
| `TimeElapsed`, `RandomDelay` | state | the trigger's clock shows `Seconds`; about `Ticks` |
| `MissionTimeElapsed` | state | the mission has lasted `Seconds` |
| `MissionTimerExpired` | occurrence | the countdown reached zero |
| `LocalSet`, `LocalClear`, `GlobalSet`, `GlobalClear` | variable check | `Variable` is set; isn't |
| `EnteredBy`, `EnteredOrOverflownBy` | occurrence | a unit of `House` enters a cell with the tag, or a building with it: as passenger, captor, spy or occupant, but not a tank that drives into a bunker. The second counts aircraft over the cell |
| `CrossesVerticalLine`, `CrossesHorizontalLine` | occurrence | a unit of `House` enters a cell on the column of the tagged one; on its row |
| `SpiedOn` | occurrence | a spy gets into a carrier |
| `DiscoveredByPlayer` | occurrence | the player discovers a carrier ([what that is](#what-the-player-discovers)) |
| `SelectedByPlayer` | occurrence | the player selects a carrier. The selection is local, so it travels as an order |
| `AttackedBy`, `AttackedByAnyone` | occurrence | `House` hits a carrier or takes it over with a controller, a shot that does no harm (D-228); someone who is no friend of its owner's does |
| `FirstDamaged`, `QuarterHealth` | occurrence | a carrier is damaged, by whatever it was; and has a quarter of its health left or less |
| `HalfHealthInCombat`, `QuarterHealthInCombat` | occurrence | somebody's fire, a friend's too, leaves a carrier with half of its health or less; with a quarter. The world's own damage doesn't count, nor the carrier's to itself |
| `Destroyed`, `DestroyedNotInfiltrated` | occurrence | a carrier is killed, sold or taken by another side; the first counts one that goes into a building for good as well |
| `DestroyedByAnyone` | occurrence | someone who is no friend of its owner's kills a carrier |
| `AllDestroyed`, `AllUnitsDestroyed`, `AllLandUnitsDestroyed`, `AllNavalUnitsDestroyed`, `AllBuildingsDestroyed` | state | `House` has none left: of anything; of infantry, vehicles and ships; of infantry and vehicles; of ships; of buildings. Aircraft never count |
| `BuildingsDestroyed`, `UnitsDestroyed` | state | the trigger's house has lost `Count` to others: buildings; infantry, vehicles and ships |
| `NoFactoriesLeft`, `CreditsBelow` | state | the trigger's house has no building that produces; has less than `Credits` |
| `LowPower`, `FullPower` | state | `House` uses more power than it makes; doesn't |
| `HouseDiscovered` | state | the player has discovered something of `House`'s since the mission began, whatever has become of it |
| `BuildingBuilt` | occurrence | the trigger's house finished a building of `Type`: placed it, or deployed a unit into it, as a construction yard comes of nothing else |
| `UnitBuilt`, `InfantryTrained`, `AircraftBuilt` | occurrence | the trigger's house finished a unit of `Type`, which the vehicle that a building becomes again is not; the three are one event under three names |
| `BuildingExists`, `BuildingGone` | state | the trigger's house has one of `Type`; has none |
| `TypeExists`, `TypeGone` | state | at least `Count` of `Type` are in the world, whoever's; none is |
| `BridgeDestroyed` | occurrence | the part of a bridge that lies over a cell with the tag falls |

An event that passes in a moment says in `ListensTo` what it is told of, and only then is the world asked: no cell is
watched, and no actor awaited, that no trigger asks about. An event that may be asked about what happened before its
trigger was enabled has the world look out for that from the start, in `WatchFromStart`. Both discovery events have
the record of what the player explores kept from then on, as long as one of them may ask: while a house that a
`HouseDiscovered` names is undiscovered, and to the end once a trigger waits for the discovery of what carries its tag,
as a tag may come to a new carrier at any time. Things of a house are looked for only so long.

### What the player discovers

A thing is discovered once it stands where the player has explored the map by their own means, and nothing hides it from
them, as a cloak would (D-223). Those means are what of theirs reveals the map to them, now or since the place last went
dark, and what the mission shows them. What reveals the map is the sight of whatever they command, units, buildings, the
cameras of their spy plane and their psychic reveal and the planes that a carrier of theirs launches alike, and their
spy satellite, which reveals all of it while it has power. A darkening takes back all but what they see now, whether a
trigger darkens the map or a spy of another house's who gets into a radar of the player's. Once a spy of theirs gets
into another house's radar, the engine shows them what that house had explored, but they discover nothing by it, as that
house's sights and its allies' explored it. The original's missions keep friends' bases waiting to be discovered far
from where the player begins, and ModEnc's page on the map events has a thing discovered as it comes within the sight of
something the player owns. The engine, though, shows the player all that an ally has, wherever it is, what an ally's
units see, and what a superweapon sees that everybody sees, so its answer whether the player sees a thing would have
such a trigger spring as the mission begins. None of the original's missions asks about a house or a thing that
everybody sees.

`MissionDiscovery` keeps the record, an `ExplorationRecord`: a layer of the shroud's cells beside the engine's own,
which, as the engine's, never has a cell outside the map's bounds explored. From the first tick it follows what comes
onto the map and leaves it, by the world's own events. Whatever the player commands as it comes has `ActorEyes`, which
mark what it reveals where and when the engine reveals it anew: as it comes onto the map; as it moves, once it has come
into another cell or gone farther than its sight's threshold; and in its own tick, once its range has changed or a move
has ended. They measure that with the engine's own `Shroud.ProjectedCellsInRange`, from the same places. The mission's
tick comes before the actor's, so it sees a move as it happened, and what the actor's own tick did a tick later, from
where the actor stood then, which it saw at its last look. As each look takes in only what has happened since the one
before, the record also looks where it must be up to date between two of the mission's ticks: a darkening first takes in
a teleport's moves since the last look and, at the end of a tick, as where a script's delayed action darkens the map,
what the actors' own ticks did in it; and a teleport has it look as soon as its units have jumped, so that what their
own ticks change afterwards counts from where they landed. Where the engine looks more than once between two of the
mission's ticks, as at a unit that finishes a step and starts the next in one tick, the record has only the last of
those looks. That loses nothing for a sight that measures from the cells that a unit takes up, as most do, since the
record looked from the cell left behind while the unit went to it; for one that measures from the centre, as an
aircraft's, the last look lies less than a tick's move from the others, which can leave out a sliver at the edge of the
sight. A sight that only others see by, as a superweapon's that everybody sees, is none of its owner's. An actor changes
hands only by leaving the world and coming back, so one that becomes the player's looks around anew, and one that is no
longer theirs no longer counts. The mission's reveals and darkenings change the record as they change the shroud, also
when a teleport has them done again, and so does a spy who darkens the player's map, of whom `MissionRadar` tells the
record on each building where the engine has a spy darken its owner's map, as a lint checks, unless the engine's GPS
keeps the map as it is, which nothing in the rules launches. A darkening leaves what each sight revealed at its last
look, from where things stand as the map goes dark, as the engine leaves explored what its sight covers.

`ActorPlace` finds a thing by what the engine's shroud finds it by: a building that freezes under the fog by every cell
of its footprint, also those that units drive onto, as a service depot's; a unit by the cells that it takes up, and a
soldier on his way, who shares his cell, by the one ahead; what the rules have found by its centre, as aircraft, by
the cell of the shroud that the centre falls in, which for one in the air is not the cell beneath; and what takes no
room, as a lamp, by its own cell, as in the original. Only a thing that stands where the player has explored is put to
the engine, for what hides it. Fog is off in the campaigns, so what is explored is seen; with fog, the engine would
hide what the player explored but doesn't see now, and the record would have to as well.

The cost in a tick: a look at where each of the player's things stands, whether it moves and how far it sees, and the
cells of each one that looks anew, which the engine's own sight measures as well, with arrays of its own. While a
trigger waits for a carrier, it is looked for on a few cells of the record, and while a house that a trigger names is
undiscovered, each thing on the map that counts for a house is. The engine is asked only about one that stands where
the player has explored, but its answer makes an array for a unit, and more for a cloaked one, whose cloak asks after
detectors: in each tick, for a thing that it hides there, as a cloak or a gap generator does, until the thing or its
house is discovered. Once no trigger may ask any more, as when every house that one names has been discovered and none
waits for a carrier, the record and what it follows are let go; a mission with a trigger that waits for a carrier
keeps them to its end.

A bridge falls part by part, and what happens at its other end is nothing to the tag. The engine's high bridges belong
to the terrain, so nothing can bring one down, and a trigger that waits for it never springs; the lint warns of it. A
cell beneath one counts as entered by what drives over the bridge, too.

## The actions

Each is a class `<Name>Action` in `OpenRA.Mods.YR/Missions/Actions/`, one file for each group. "Its house" is the
trigger's.

| File | Action | Does |
| --- | --- | --- |
| `TriggerActions.cs` | `Nothing`; `EnableTrigger`, `DisableTrigger`, `DestroyTrigger`, `ForceTrigger` (`Trigger`) | as named |
| | `DestroyTag` (`Tag`) | the tag and every trigger it carries are gone |
| `VariableActions.cs` | `SetLocal`, `ClearLocal`, `SetGlobal` (`Variable`) | as named |
| `CountdownActions.cs` | `SetTimer` (`Seconds`), `StartTimer`, `StopTimer`, `TimerText` (`Text`) | setting it starts it; the text stands beside it on the screen |
| | `ExtendTimer` (`Seconds`) | adds to its time, though never below none; it runs or stands as before, and one that ran out and has time again stands until it is started |
| `OutcomeActions.cs` | `Win`, `Lose` (`House`) | the player wins when `Win` names the player's house or `Lose` another, and loses otherwise |
| | `AnnounceLose` | the player loses |
| `TeamActions.cs` | `CreateTeam` (`Team`) | a house makes a team, of the units it has first ([whose](#teams)) |
| | `DestroyTeam` (`Team`) | every team of the type breaks up; its members stay |
| | `Reinforce` (`Team`), `ReinforceAt`, `ReinforceByChronosphere` (`Team`, `Waypoint`) | a whole team arrives: at its own waypoint; at the one named; there with the chronosphere's flash |
| | `FlashTeam` (`Team`, `Ticks`) | its members flash |
| `HouseActions.cs` | `AllHunt` (`House`) | every unit of the house's hunts |
| | `TeleportAll` (`Waypoint`) | the house's units that go by ground or water stand at a waypoint at once ([who, and what then](#houses)) |
| | `FireSale` (`House`) | the house sells its buildings, and its units hunt, also those that it gets from then on, such as the buildings' crews |
| | `AllChangeHouse` (`House`) | everything of its house's becomes the one named's |
| | `MakeEnemy` (`House`) | its house and the one named are enemies |
| | `MakeAlly` (`House`) | they are allies, both ways, and each sees what the other sees |
| | `ProductionBegins`, `AITriggersBegin`, `AITriggersStop` (`House`) | the house's plan (below) starts or stops |
| | `DestroyAllOf`, `DestroyBuildingsOf`, `DestroyLandUnitsOf`, `DestroyNavalUnitsOf` (`House`) | kills them, as an explosion does (`DeathTypes`); aircraft go with all. Who sits in something shares its fate, and lives on in what isn't destroyed |
| | `CreateBuilding` (`Type`, `Waypoint`) | its house gets the building there, at once, unless another stands there |
| | `RestoreStartingBuildingsOf` (`House`) | each building that the map gave the house is whole again, or stands again |
| | `SetBaseCenter`, `SetPreferredTarget` (`Waypoint`), `ClearPreferredTarget` | where its base counts as being; where its superweapons aim |
| | `PreferTarget` (`Target`) | the kind of thing that its superweapons aim at where no target is set ([which](#houses)); `None` for none |
| | `SetSuperweaponCharge` (`Power`, `Percent`), `SetSuperweaponRecharge` (`Power`, `Ticks`) | of its house's superweapon |
| | `SetTechLevelOf` (`Type`, `Level`) | the houses whose level is as high can build the type from now on, and no others |
| | `Cheer` (`House`) | those of its infantry cheer who have nothing to do |
| `CarrierActions.cs` | `ChangeHouse` (`House`), `DestroyAttached`, `SellBuilding`, `EvictOccupiers`, `WakeSelf`, `TurnOffBuilding` | done to every carrier of the trigger's tag; who is destroyed dies as above, and a lamp, which has no health to lose, is gone. The tank in a bunker is no occupier and stays. A building that is turned off has the condition of one without power (`UnpoweredCondition`) for good, whatever power its owner has; a unit is left as it is |
| `ViewActions.cs` | `RevealMap`, `ReshroudMap`, `RevealAround`, `RevealZoneOf` (`Waypoint`) | of the player's shroud |
| | `ReshroudAround` (`Waypoint`) | what the player explored around a waypoint is dark again, but for what their units and buildings see |
| | `MoveCamera` (`Speed`, `Waypoint`), `JumpCamera` (`Waypoint`), `LockInput`, `UnlockInput`, `ResizeView` (`Bounds`) | what the player sees and may do |
| | `FlashBuildings`, `FlashCameo` (`Type`, `Ticks`), `OpenSidebarTab` (`Tab`), `RadarEvent` (`Waypoint`), `BlackoutRadar` (`Ticks`), `ChronoScreen` (`Ticks`) | to the player alone |
| `MediaActions.cs` | `ShowText` (`Text`), `PlaySpeech` (`Speech`), `PlaySound` (`Sound`), `PlaySoundAt` (`Sound`, `Waypoint`), `StopSoundsAt` (`Waypoint`) | to the player alone |
| | `PlayMusic` (`Music`) | the music track plays, if installed |
| | `PlayMovie`, `PlayMovieInGame`, `PlayMoviePaused` (`Movie`) | full screen with the game held, in the radar with the game going on, in the radar with the game held until the film ends (`MissionFilms`, [bink-films.md](bink-films.md), D-234) |
| `EffectActions.cs` | `PlayAnimation` (`Animation`, `Waypoint`, `Sound` if it starts with one), `Explosion` (`Waypoint`), `Damage100` (`Waypoint`), `CreateCrate` (`Crate`, `Waypoint`), `ClearSmudges` | in the world. An animation's sound plays once at its waypoint, and `StopSoundsAt` doesn't stop it (docs/design/mission-pieces.md). The blast is our weapon `MissionBlast`, the explosion `MissionExplosion`, the crate with money our `crate.money` (D-192), the one with a unit our `crate.unit` (D-213) |
| `StormActions.cs` | `LightningStorm` (`Waypoint`), `StartStorm` (`Ticks`), `LightningStrike` (`Waypoint`) | the lightning of the weather device that `StormDevice` names, which nobody need have: a storm at the waypoint for as long as the device's lasts, a storm over a random cell of the map for `Ticks`, one bolt at the waypoint |

**A type's level.** The engine asks for prerequisites and has no levels of technology. A type whose level a trigger
changes asks for `~mission.<type>` in the map's rules, and the trait `MissionTechLevels` of each player gives that name
to its house while the type's level is 0 or more and no higher than the house's. The computer's houses, which build
without prerequisites, ask the trait itself.

**The part of the map that the player sees.** The original plays on the rectangle that `ResizeView` says. Ours has the
largest of the mission's rectangles as the map's bounds, and `MissionView` keeps the camera to the one that counts now
(`Bounds`). Changing the bounds of a map that is being played would need each part of the engine that has worked with
them already, from the pathfinder to the shroud, to do so anew.

**An explosion's weapon.** The original names it by its number in a list that its engine makes as it reads the rules,
and that no file holds. The importer drops the number, and `MissionExplosion` is seen and heard and hurts nobody.

**Crates.** `CreateCrate` puts down the actor that `MissionTriggers: Crates:` names for the original's kind of crate.
The crates that make units better give it to all who stand around them on the ground as one is taken, whoever they
belong to, as the original's do, where the engine's give only to the taker's house: `GrantConditionAroundCrateAction`
gives for good a condition of `^CrateStatModifiers`, by which a unit takes less harm, does more or goes faster, and
`LevelUpAroundCrateAction` gives a rank. How far they reach comes from the original's rules (`CrateRadius`); what a
gift does is upstream's, as in a skirmish, for the original's numbers for it aren't imported. Its taker gets it once,
even where a soldier's place in its cell leaves it outside of a small reach, and a unit in the air above gets nothing.
The crate that heals is the engine's: all that the taker's house has is whole again, wherever it is. The one that
should make units invulnerable only shows its animation, as in the original, where it does nothing more.

**Who may do what.** An action that changes the world runs the same on every machine. One that only the player notices
(a sound, the camera, a flash) may look at the local player, and then may not touch the world or `SharedRandom`.

## The goals and the end

The original's maps hold no objectives: a mission tells the player what to do by the texts that it shows, and its win
and its loss are actions. The engine's list of objectives, which the menu shows, needs them all the same, and the
engine ends a game by them. So each mission gets a list of ours, the **goals**, in `mission.yaml`:

```yaml
World:
	MissionGoals:
		Goals:
			base:
				Text: MISSION-Something
				ReachedBy: 01000005
			rescue:
				Text: yr-goal-something
				IsRequired: false
				GivenBy: 01000011
				ReachedBy: 01000012, 01000013
```

- `Text` is the key of a text: the player's own, or one of ours where the original has none. The first game's maps
  break a long text into lines that are texts of their own, and a goal then names them all.
- A goal comes with the first of the triggers in `GivenBy` that springs, and without any at the start. One that is
  required must be there from the start, or the engine would know nothing by which to lose the mission.
- It is reached with the first in `ReachedBy`, and without any with the win.
- **The last required goal that is open is never closed before the win**, as the engine would end the game there and
  then. It is looked at again whenever a trigger springs, since the next goal may have come by then.
- **Long goals are shown in full.** The engine's panel cuts a text off after one line. Ours is a copy of its layout with
  one more label, which `WrappedObjectivesLogic` fills, so an update of the engine's file has to be carried over by hand.
- **Winning** closes every goal that the player has, but for an optional one that no trigger showed to be reached.
  **Losing** fails the first required one that is open, which is enough for the engine.
- Then nothing springs any more, and no time goes by for the mission. The action's trigger still runs the rest of its
  actions, which may show a last text. The engine plays on for a moment and shows the outcome, as after any game.
  The same goes for a mission that the player gives up.

## The player's screen

What a mission does with the screen is the player's own: it never reaches the simulation, and a replay shows it without
keeping its viewer from anything.

- **The view** starts at the waypoint of `HomeWaypoint`.
- **The camera** jumps to a waypoint, or glides there in a straight line at a steady speed. It moves with every frame
  and not only with every tick, or it would stutter.
- **Locked input** leaves the player to watch. A widget in front of the world's controllers and the sidebar
  (`MissionViewWidget`) takes the mouse and the keys before they do. It leaves the menu's key, so that nobody is shut
  in, and the keys of the music, the sound and the screenshots. What the mouse holds already, such as a frame that is
  being drawn around units, may finish. A mission that is over locks no one out.
- **The radar** stays dark for so many ticks, as it does without power.
- **The countdown** stands where the engine shows a mission's text, and beside it the text that `TimerText` named. So a
  mission's own script leaves that text alone.
- **The chronosphere's screen** is the engine's own effect, which our world has for nothing else.
- **The radar points out** the place of a radar event with the ring that the engine has for such things. The original
  has a kind for each event and a look for each kind; ours all look alike, so the import drops the kind.
- **Speeches** are spoken one after the other, as two at once would drown each other. One that waits already, or is just
  being spoken, isn't taken again, as in Red Alert's source. **Sounds** play at once. One that
  the original loops goes on at its place, a file of its list after another with a pause in between, until
  `StopSoundsAt` names that place. One whose `Type` is `global` is as loud wherever the player looks, at a place or not.
  `MissionSounds` knows both by the original's names, and what the player's own lists say of each comes with the
  mission's rules.

## Teams

A **team type** is a list of members, a script and a few wishes; a **team** is one made from it. One that a house makes
by itself is that house's. One that an action makes or brings in belongs to its type's house, whichever the trigger
names (D-205). Only for a type of no house, as the game's own AI triggers have them, is it the trigger's, and the lint
reports an action for which there is neither.

- **Made** by `CreateTeam`, or by a house that makes its own. It takes the nearest units of its house that it lacks:
  those that are in no team, or in one of a lower priority whose type lets its members go, of the group that it asks
  for, and that may be recruited at all. A team that still lacks some looks again every second, and takes what its
  house produces meanwhile. It starts its script once it is full. One that a house made by itself and that isn't full
  after `UnfilledTeamTime` is broken up, so that it doesn't keep others from being made.
- **The player's units** are taken as any other house's, also one that they have built, sent somewhere or taken over by
  mind control (D-217). Once a team of theirs has begun its script it takes nobody more, as in Red Alert's source, even
  if its type replaces losses: whom they have ordered away from it stays away.
- **Brought in** by `Reinforce` and its kin: every member is created on a free cell as near the waypoint as there is
  one, with the rank that the type asks for. Where the type wants it, the members that can carry others arrive with
  those that fit in them aboard. The team starts its script as soon as they are there, whatever it lacks.
- **By plane** (`ArrivesByPlane`), those who can jump come in as many planes as they need, one behind the other
  (`TeamPlanes`). They fly in over the type's `TransportWaypoint`, or else from their house's side of the map, always
  from beyond its edge, turn round over the place until everybody has jumped, and leave across the edge ahead
  (`DropPassengers`). The team starts its script once all have landed whom it still has. Who can't jump stands on the
  ground from the start; the lint warns of that. A plane is no unit of its house's: nothing that a trigger does to
  those is done to it. Whoever comes by chronosphere comes by no plane.
- **Transports that return** (`TransportsReturn`) leave the team and the map by the nearest edge that they can get to,
  once the step `Unload` has emptied them (`LeaveMap`). No other team takes them on their way.
- **Whom a member takes over by mind control** does what the type says (`MindControlled`): joins the team, beside those
  that the type asks for; goes into the nearest grinder or bio reactor that takes it; looks for enemies; or stays, as it
  also does where there is no such building. Whom a team of a house that the player commands takes over is left to them.
- **Members** leave a team as they die, change hands or are taken by another. One that the player commands leaves it too
  with the first order that has it do something, as in Red Alert's source; how to stand is no such order. One that
  becomes something else, as a vehicle that deploys into a building does, stays in it as that. A team that replaces its
  losses recruits again; a team without members is gone.
- **A team that changes its house** (`ChangeHouse`) goes over with all its members, and on with its script as the new
  house's. The original's own missions show that it does: some of their scripts give a team to another house first, and
  then send it on, or set the variable that the mission waits for. It no longer counts among those that its first house
  may have at once.
- **At the end of its script** a team breaks up. Its members stay where they are, in their house's posture, and may
  join another team.
- **Its tag**, if the type has one, is carried by every member. Who leaves gives it back, unless the player commands the
  team's house, as in Red Alert's source. A tag that has sprung for the last time, or is just doing so, is made anew for
  a team that is made then: some of the original's missions have a team come again each time that it is lost, until a
  trigger ends that. Its clocks start again, and a trigger that an action has enabled, disabled or taken out of the game
  is so in the new one too. Who carried the old one keeps it, and nothing springs for them any more (D-218).

**How many.** A type names how many of its teams there may be at one time, whichever houses made them. Only a house
that makes teams by itself asks; what an action makes or brings in is made.

**On the way** a team goes by its type's two wishes:

| Aggressive | Ignores attacks | On the move |
| --- | --- | --- |
| either | yes | drives on, whatever happens; what can fire while it drives does |
| yes | no | stops to fight what it meets, and then goes on |
| no | no | drives on until it is hit; from then on the member that was stops to fight, and then goes on |

A team with no orders of its own for a moment, and one at the end of its script, fights as its members' posture says.

### Scripts

A **script** is a list of steps. Each is a class `<Name>Step` in `OpenRA.Mods.YR/Missions/Steps/`. A team that comes to
a step gets a copy of its own, since two teams may follow one script; `Begin` has its members act, and from the next
tick on the team goes to the following step once `IsDone` says so. It comes to one step in a tick at most, so a script
may jump in circles, and two may hand a team to each other. A step that can't be done, such as an attack on a kind of
building that nobody has, is done at once; only `Attack` takes its next look first, so that a script which jumps back to
it doesn't search in every tick.

| File | Step | What the members do | Done when |
| --- | --- | --- | --- |
| `MoveSteps.cs` | `MoveTo` (`Waypoint`) | go there as the team goes | each has stopped, or is within the stray distance of it and carries nobody |
| | `PatrolTo` (`Waypoint`) | go there, always stopping to fight | the same |
| | `MoveToOwnBuilding`, `MoveToBuilding` (`Type`, `Which`) | go to the building of their house's; to that of a side that isn't theirs | the same |
| | `RegroupAtOwnBase`, `GatherAtEnemyBase` | go to the middle of their base; to the safe distance from the enemy's | the same |
| | `FollowFriendlies` | gather where the first of them on the map stood as the step began; that one isn't sent anywhere | the same |
| | `Scout` | go one of the eight ways, drawn as the step begins, as far as the first of them on the map could drive straight on: to the map's edge, or up to what it can't cross. If that one can't drive, as an aircraft can't, none of them goes anywhere | the same, or at once if it can't take a step that way |
| | `Scatter`, `Panic`, `Face` (`Facing`) | leave their cells; the infantry runs apart; turn | each has |
| | `CalmDown` | — | at once: `Panic`, which it is to end, is over by then |
| `AttackSteps.cs` | `Attack` (`Target`) | go for the enemy of that kind that is nearest to the team, all for the same, then for the next. Whom they can't make out, or take for a friend, they leave alone | none is left that one of them could hit and get to |
| | `AttackAt` (`Waypoint`) | each does to the building there what a click of a player's on it would: capture, plant, garrison, fire; without one, fires a salvo at the ground | it is gone or changed hands, or nobody is at it |
| | `AttackBuildingAt` (`Waypoint`), `AttackBuilding` (`Type`, `Which`) | the same, to the building there; to the one that `Which` picks of those that aren't their side's | the same |
| | `TakePosture` (`Posture`) | take up the posture | never, unless it is `Guard` |
| `WaitSteps.cs` | `Guard` (`Tenths`) | stand guard | so many tenths of a minute have gone by |
| | `Flash` (`Ticks`) | flash | at once |
| | `JumpToLine` (`Line`) | — | at once; the next is that line, of which the first is 1 |
| | `SetLocal`, `ClearLocal` (`Variable`), `RegisterSuccess` | — | at once |
| | `DeleteTeam` | vanish | at once |
| | `ChangeHouse` (`House`) | change hands, and their team with them | at once |
| | `ChangeScript` (`Script`) | — | at once; the next is the first of the other script, and what follows in this one is never taken |
| | `IdleAnimation` (`AnimationNumber`) | — | at once: the original has soldiers show one of their idle pictures, and ours show theirs by themselves |
| | `TakePostureHarvest` | those that can harvest do so, for as long as they are in the team, also where they find no ore that they can reach; the others stand. A slave is never sent: it works for its miner if it has one, and can't harvest if it hasn't. It is `TakePosture` with the posture `Harvest`, which ours hasn't got | never, while one of the miners that it sends is in the team |
| `TransportSteps.cs` | `LoadOntoTransport` | board those of the members that can carry them | nobody is on the way aboard |
| | `WaitUntilLoaded` | — | at once, since `LoadOntoTransport` has waited already |
| | `Unload` (`Keep`) | those that carry others put them down where they are, or at the nearest place within ten cells where they can stop and a passenger get off | nobody is aboard who could get off; then the team lets go whom `Keep` doesn't name |
| | `Deploy` | each that can deploys, unless it is already | each has |
| `EnterSteps.cs` | `GarrisonBuilding`, `OccupyBattleBunker`, `EnterBioReactor`, `OccupyTankBunker`, `EnterGrinder` | each that can enters the nearest of the kind: a neutral one that takes soldiers; one of their own house's that a house can build; one of their own side's, a tank bunker for each | nobody is on the way in |
| `SuperweaponSteps.cs` | `IronCurtainOnTeam` | their house makes the first of them that is on the map, and whoever stands beside it, invulnerable. The player's does nothing: they fire for themselves | it has, or its superweapon has less than `NearlyReadyPercent` of its charge |
| | `ChronoshiftToTarget` (`Target`) | their house puts the same ones beside the nearest enemy of that kind that it can see, where most of them find room | they are there, or the same |
| | `ChronoshiftToBuilding` (`Type`, `Which`) | their house puts the same ones beside the building that `Which` picks of those that aren't their side's | the same |
| `ScreenSteps.cs` | `CenterCameraOnTeam` (`Speed`) | the player's view glides to where the first of them stands | at once |
| `MediaSteps.cs` | `PlaySpeech` (`Speech`), `PlaySound` (`Sound`) | — | at once: the player hears it wherever they look, as with the actions of these names |

**What a click would do.** An engineer captures, a SEAL plants a charge, a spy slips in and a tank fires: the original
decides by each unit's abilities, as ours does when a player clicks. So these steps ask the unit's own traits for the
order that a click would give, and give that (`ClickOrders`). Which order a click picks depends on the world alone,
never on who sits at the machine. A building that a script names by its place, or by its type and which of them, is
fired at even where a click would do nothing to it because it is no enemy's: ModEnc says that step 59, our
`AttackBuildingAt`, doesn't ask whose the building is, and the editor's words for `AttackAt` name no owner either.

**Whoever is deployed**, or sits in a tank bunker, packs up or drives out before a part for which it has to leave its
place. It stays as it is to fire at what is in its range, and `Face` passes it over.

**Whoever gets nowhere** holds up no script. What no way leads to isn't attacked, entered or boarded. Every 25 ticks a
step looks at how its members get on, and one that has neither left its cell nor fired for twenty looks is through with
its part, as is the team with a quarry before which all who could hit it stand like that. Only who puts others down
waits as long as it takes, since those around it make room. A plane may stand on its pad for longer than that. One that
has no shot left, and whose house has nothing to arm it again, is through with firing at once, but flies where a step
sends it.

### Postures

What a unit does when nobody orders it about is its **posture** (`MissionPosture`, on every unit that moves). The map
gives each placed unit one, and a script's `TakePosture` step sets it. A posture that ours don't have is a step of its
own, which the import names after both (`TakePostureHarvest`). Any other unit, also one that changes hands or
leaves its team, takes up its house's: `Hunt` once a trigger sold the house's base, else `AreaGuard` for a house that
guards its area, else `Guard`. In a team it takes `AreaGuard`, or `Guard` if the type ignores attacks, and whom the
player orders about, or has told how to stand, takes `Guard`.

| Posture | The unit |
| --- | --- |
| `Guard` | fires at what comes into its range, and stays |
| `Sticky` | the same, and no team takes it |
| `AreaGuard` | goes for enemies that come near where it stands, and walks back once it has followed one too far from there, or stands idle elsewhere. Who is busy with something else, such as mining, isn't called back. A slave miner works wherever it stops, as it lets its slaves out there, so it stands guard where it last stood idle: it is called back there from an enemy that it follows too far, and not to where it stood before. A slave guards no place while it works for a miner, unarmed, and once freed guards where it is freed |
| `Hunt` | looks for enemies wherever they are |
| `Sleep` | does nothing, even under fire, until it is woken. One that a script has stop or wait does no more than that either |
| `Harmless` | the same, and nobody fires at it unless told to |

## Houses

Every house of the map is a player, named as in the map; `MissionHouses` holds their plans. Nothing here acts for the
player's own, nor for another whose units the map puts under their orders. The others see the whole map, as the
original's computer does, and look about once a second, each in a tick of its own.

- **A second house of the player's.** The map's players name the player's own house as the `Commander` of such a one.
  The player selects its units and orders them about as their own, a control group may hold both houses', and what the
  notes above say of the player's units holds for them. Everything else keeps the two apart: the triggers count each for
  its own house, each has its own friends, and the sidebar, the radar and the goals go by the player's own house alone.
  Such a house's buildings can't be sold, as in Red Alert's source. What its units see, the player sees too if the two
  are allies (D-216, engine patch 0081).
- **Units.** Once its production begins, a house builds what its teams lack, the team that has waited longest first: one
  unit at a time for each kind of factory, at the type's cost and in the time that a skirmish would take. Before that it
  builds a miner for each refinery that came with one and has none any more, if it replaces them (`ReplacesMiners`). It
  needs the factory, and not what the type asks for beside it: the original's computer can build what it needs. What
  nobody is to build (`~disabled` in our rules, a `TechLevel` of -1 in the original's) it doesn't build either.
- **Base.** The plan lists buildings with their places, in order. One is there while a building of its type stands in
  its place, whoever has it. While its production is on and it has a construction yard, a house puts up the first that
  is missing, at its cost and in its time, whatever the type asks for beside it, even where nobody is to build it. A
  type that no queue lists goes up in a queue of the yard, in the time and for the money of a buildable with the
  engine's defaults, paid as the work goes on and slowed down by low power, as the others are (D-207). The house's own
  units step aside for the building. If something else is in its place, or they stay, it goes up at the nearest cell
  with room, as the original's does. A wall doesn't, as it is of no use elsewhere. A place off the map, where the engine
  can't keep a building, has no room either. What finds no place goes up once the rest of the plan stands and there is
  one.
- **Repairs and sales.** A house that repairs (`RepairsBuildings`) does so to each damaged building as long as it has
  money. One that sells (`SellsBuildings`) sells a building with less than a quarter of its health that it doesn't
  repair, but not its construction yard, nor one with a tag. The map says of each building whether either may happen to
  it. A trigger that sells (`FireSale`, `SellBuilding`) doesn't ask.
- **AI triggers** make teams once `AITriggersBegin` names the house: at each look, so many ticks apart, one whose
  condition holds is drawn by its weight, which rises when its team registers a success and falls when the team ends
  without one. It has to be for the house and its side, and for no more technology than the house has. The rules say for
  each difficulty how long it is between two looks, how many teams of this kind a house has at one time, and how many
  that are there to defend its base.
- **Superweapons** are fired as they are ready, at the preferred target if a trigger has set one. Else they aim at the
  enemy's dearest thing of the kind that a trigger prefers (`PreferTarget`), a kind as a team's script means it, and if
  the enemy has none, or no kind is preferred, at the dearest of the enemy's buildings.
- **Money** comes from the plan's credits and from its own miners, as a skirmish house's does.
- **The enemy** of a house is the player's house if they are enemies, and else the first in the map's order that is.
- **Teleported** by `TeleportAll`, a house's units stand near the waypoint at once, as far as there is room within the
  teams' `ArrivalRange`, with the chronosphere's flash where they vanish and where they appear (`MissionTeleports`).
  They drop what they did, and one that guards a place guards the one where it is then. Teams go on with their scripts
  from there, and miners that were at work harvest near it. Who is aboard something goes where that goes, and slaves go
  if their miner does, which a deployed one doesn't. Aircraft stay, and an empty transport that is leaving the map goes
  on. Some of what a unit does can't be broken off, such as a step to the next cell or the way from a hatch: it jumps
  once that is over, within half a minute (`TeleportPatience`), and its team's script waits as long (D-211). Until then
  a unit of the player's still lights up its old place, so what a trigger shows or darkens meanwhile it shows or darkens
  again once the unit is gone from there.

What the plan leaves unsaid or the original does otherwise:

- The dump's `percent-built` says how much of the base stands as the mission begins. The map places those buildings by
  itself, so nothing reads the number. No source says whether a house whose base stood whole puts up again what it lost
  (ModEnc: such a house typically doesn't build from its plan); ours does, as Red Alert's source does.
- Slave miners come with no refinery, so a house of Yuri's doesn't replace those that it lost. The original counts them
  apart (`AISlaveMinerNumber`).
- The original also sells what draws power while its house is short of it (`PowerEmergency`), and sells by chance, where
  ours does so at the next look.
- A team's own `tech-level` and an AI trigger's `skirmish` are read by nothing, and `mission_data.py` drops them.
- The original's computer also builds aircraft, infantry and vehicles for no team, as many as the shares that
  `aircraft-ratio`, `infantry-ratio` and `unit-ratio` leave to chance, and `ai-team-ratio` shares its teams out between
  its AI triggers and the map's own (FinalAlert 2's tables). No source says what it builds then, nor what the shares
  are before an action sets them. Ours build for their teams alone, and `mission_data.py` drops these actions.
- In Red Alert's source the computer goes on thinking for a house that the player only commands. Ours leaves it alone,
  so that nothing takes its units out of the player's hands, and `mission_data.py` drops the habits that its `iq` would
  give it.

## Saved games and replays

The engine saves a mission by playing its orders again, so all of this must give the same result twice: whole numbers
only, `World.SharedRandom`, and lists in the file's order. What a person does outside orders (selecting, moving the
camera) is never read by a trigger except as an order. `MissionTriggers` adds the number of springs, the variables and
the countdown to the sync hash. What the engine selects by itself, as it loads a game or as a unit turns into another,
is no selection of the player's, and no order goes out for it.

## Interfaces

Namespace `OpenRA.Mods.YR.Missions`; the traits are in `OpenRA.Mods.YR.Traits`.

- `MissionState`: the mission apart from the world. `Now`, `Random`, `Locals`, `Globals`, `Countdown`, `Tag(id)`,
  `TagForTeam(id)` (for a team that is made now, anew where the tag is spent), `Trigger(id)` (null where the difficulty
  lacks it), `Raise(tag, moment)`, `RaiseAt(cells, moment)` with the tags on
  those cells, `RaiseWithAll(moment)`, `Tick()`; `Sprung`, an event raised before a trigger's actions run; `End()`,
  `IsOver`.
- `MissionGoals`: `End(isWon)`. `MissionGoalBook` is its logic apart from the world: `Note(trigger)`, `Win()`,
  `FirstOpen`.
- `MissionMoment`, a read-only structure: `Occurrence`, `Carrier` (the actor, or null for a cell), `Source` (who did it,
  or null), and what each of them was then: `SourceOwner`, `CarrierOwner`, `CarrierHP`, `CarrierMaxHP`. The tick's look
  is `Occurrence.None`.
- `MissionEvent`: `ListensTo`, `IsCondition` (a variable check), `StartClock(state)`, `WatchFromStart(trigger)` (once
  for each trigger of the map as the game begins, not for one that its tag makes anew, so it keeps nothing of its own),
  `IsMet(trigger, in moment)`.
- `MissionAction`: `Run(trigger)`.
- `MissionTrigger`: `Info`, `Tag`, `State`, `Mission` (the trait), `WatchFromStart()`, `Enable()`, `Disable()`,
  `Destroy()`, `Run()`.
- `MissionTag`: `Info`, its triggers, its carriers; `Attach(actor)`, `Detach(actor)`, `Force(trigger)`; `IsSpent` once
  it springs for the last time, and `IsOver` once that is through. The ID stands for the tag that was made last, so
  whoever watches a cell asks for the tag as something happens there.
- `MissionTriggers`: `State`, `Census`, `Human` (the player's house), `House(name)`, `Means(name, player)`,
  `Waypoint(number)`, `CellsAround(cell)`, `Show(cells)` and `Darken(cells)` (what an action does to the player's
  shroud and to `Discovery`); the traits beside it, `Teams`, `Houses`, `Goals`, `View` and `Sounds`, for the actions.
- `MissionDiscovery`, the triggers' `Discovery`: `AwaitCarriers()` (from now on, for what carries a tag),
  `Await(carrier)`, `Watch(house)`, `Show(cells)`, `Darken(cells)`, `LookNow()` (takes in what the player's things have
  revealed since the last look, as after a jump), `Tick()`. `ExplorationRecord`: `Explore(cells)`, `ExploreAll()`,
  `Forget(cells)`, `IsExplored(cell)`, `AnyExplored(cells)`. `ActorEyes.Of(actor, player)`, null for what reveals
  nothing to the player: `Actor`; `LookOnArrival(record)`, `LookAround(record)` and `LookAgain(record)` mark what it
  reveals; `LooksAgain(...)`, the engine's rule for when a sight looks anew as its actor moves, and
  `LooksInOwnTick(...)`, the `OwnLook` that it takes in the actor's own tick. `ActorPlace`, a mission actor's `Place`:
  `IsSeenBy(player, record)`; `MeasuredAt(map, position, type)`, where the shroud measures from;
  `TakesUpCellBehind(from, to, sharesCell)`, the engine's rule for the cells of a unit on its way.
- `MissionView`: `JumpTo(cell)`, `GlideTo(cell, speed)`, `LockInput()`, `UnlockInput()`, `BlackOutRadar(ticks)`,
  `Flash(actor, ticks)`, `PointOut(cell)`, `CountdownText`, `Bounds`, `TabToOpen`, `IsInputLocked`,
  `IsRadarBlackedOut`. `CameraGlide` is a move of the camera apart from the world: `Tick()`,
  `PositionAfter(part)`, `IsOver`. `ChronoScreen`: `Play(ticks)`.
- `MissionTechLevels`: `Allows(type)`, `Set(type, level)`. `MissionCameoFlash`: `Flash(type, ticks)`.
- `MissionSounds`: `Say(speech)`, `Play(sound)`, `PlayAt(sound, cell)`, `StopAt(cell)`. `SpeechQueue` is the order of
  the speeches apart from the world: `Add(speech)`, `Next()`.
- `MissionHouses`: `Of(player)`, `BaseCenter(player)` (null without a base), `Enemy(player)` (null without one),
  `IsPersons(player)` (whether the player has the house or commands it).
- `MissionHouse`, what `Of` gives: `Player`, `Info`, `Superweapons`, `IsDiscovered`, and what the triggers change:
  `Produces`, `MakesTeams`, `IsHunting`, `BaseCenter`, `PreferredTarget`, `PreferredKind`.
- `HouseSuperweapons`: `SetCharge(name, percent)`, `SetRecharge(name, ticks)`, `IsCharged(name, percent)`,
  `Fire(name, cell, source)`, by the original's names; only the chronosphere has a source. A time to recharge that is
  set for a weapon that the house hasn't got yet counts once it gets it, and a charge does not (D-191).
- `Quarries`: `Nearest(team, kind, suits)`, the nearest thing that a script means by an `AttackTarget`, and
  `Dearest(houses, house, enemy, kind)`, the enemy's dearest, at which a house's superweapons aim.
- `MissionStep`: `Begin(team)`, `IsDone(team)`, `OnJoined(team, member)`, `OnAttacked(team, member, attacker)`.
  `MemberStep` gives each member a part, in `Act(team, member)`, and is done once nobody is at one any more. Its parts
  say whether a member has to move for one (`HasToMove`), is near enough (`IsCloseEnough`), did it (`IsThrough`) and
  waits as long as it takes (`IsPatient`). `Standstill` counts the looks in which a unit got nowhere.
- `MissionTeam`: `Info`, `Owner`, `Tag` (what its members carry), `State`, `Teams` (the trait), `Members`, `Lacking`,
  `JumpTo(line)`, `Follow(script)`, `GoOverTo(house)`, `Succeed()`, `End()`, `IsCommanding` (whether an order that a
  member gets now is the team's), `SetToWork(member)` (has a member begin its part of the step anew).
- `MissionTeams`: `Type(id)`, `Script(id)`, `Create(type, owner)`, `Reinforce(type, owner, cell, byChronosphere)`,
  `Destroy(type)`, `Teams`, `IsNear(actor, cell)`, `SetDown(unit, cell)` (false without a free cell near),
  `ShowChronosphere(position)`.
- `MissionTeleports`, the teams' `Teleports`: `Send(unit, cell)`, `HoldsUp(team)` (whether a member has yet to jump).
- `MissionActor`: `Tag`, `Carry(tag)`, `Team`, `CanJoin(team)`, `Join(team, type)`, `LeaveTeam()`, `GiveTo(house)` (as a
  trigger does), `BeTaken(from, by)` (as an enemy does), `Destroy()`, `Vanish()`, `Salvos` (fired so far),
  `Owner`, `Place`, `TryDiscover(player, record)` (raises the discovery once the player has discovered it),
  `TurnOff(condition)` (gives a building the condition of one without power, for good).
- `MissionPosture`: `Take(posture)`, `TakeDefault()`.
- `ClickOrders`: `Give(actor, target)` gives the order that a player's click would, `Pick` only says which. Null where
  there is none, or where the actor can't make the target out.
- `FireSalvo`, an activity: to where a weapon reaches a place, and one salvo at it. The engine's own attack on bare
  ground never ends, as nothing falls there.
- `MissionUnit`, an actor's init in the map: its first `Posture`, its `Group` and whether it `IsRecruited`.
  `MissionBuilding`, a building's: whether the computer may repair it (`IsRepaired`) and sell it (`IsSold`). What the
  map leaves out is null, and whoever reads the init supplies the default, as the engine makes an init without running
  its constructor.
- For scripts, a global `Mission`: `OnSprung(trigger, func)`, `Force(trigger)`, `Enable`, `Disable`, `IsEnabled`,
  `Carriers(trigger)`, `Cells(trigger)`, `Local(n)`, `SetLocal(n, value)`, `Waypoint(n)`, `Kill(actor, by)`,
  `Build(type, owner, cell, func)`, which has the owner finish a building at the end of the tick, at the nearest place
  to the cell where it can stand then, as if they had built and placed it, so that the triggers hear that they finished
  it, and hands it to `func`; and `CountsAmong(actor, forces)`, whether the census counts the actor among a house's
  forces of that kind, as the events that ask what a house has left do. The mission driver asks the last, so that it
  strikes a building that can be neither sold nor repaired, as a civilian's can't, as well; and it has a house `Build` a
  building that a trigger waits to see it finish.
- For test maps alone, a global `Controls`, which does what the player at this machine does with the mouse and the keys,
  as far as the engine lets them: `Selected`, `Drag(from, to)`, `Click(cell)`, `WouldSendTo(actor)`, `SelectAll()`,
  `MakeGroup(n)`, `SelectGroup(n)`. What is selected is no part of the simulation, so no mission's script may go by it.

## From the dump to `triggers.yaml`

`mission_data.py --side SIDE DUMP OUTPUT` turns a mission's `triggers.json` (`mission-triggers.md`) into the rules that
the traits load, with the sounds, the speeches and the music that it names from the player's own lists, which
`make import` extracts. Everything stands in the dump's order, in which tags and AI triggers are looked at, and a
thing's fields in the order of the table below. The classes refuse a key that they don't know, so a misspelled one
fails the lint. A whole file, made up:

```yaml
World:
	MissionTriggers:
		Locals: 1, 4
		Waypoints:
			7: 40,52
		Tags:
			02000001:
				Repeat: Always
				Cells: 41,50, 41,51
				Actors: Structure4, Unit0
				Triggers:
					01000001:
						Name: The bridge is crossed
						House: Blue
						Enabled: false
						Difficulties: medium, hard
						Events:
							0: EnteredBy
								House: Red Base
							1: LocalClear
								Variable: 2
						Actions:
							0: SetLocal
								Variable: 2
							1: ReinforceAt
								Team: 01000010
								Waypoint: 7
							2: PlaySoundAt
								Sound: THorn
								Waypoint: 7
							3: PlaySpeech
								Speech: TReady
	MissionTeams:
		Scripts:
			01000020:
				Name: To the bridge
				Steps:
					0: MoveTo
						Waypoint: 7
					1: AttackBuilding
						Type: gapowr
						Which: Nearest
		Types:
			01000010:
				Name: Relief
				House: Blue
				Members: mtnk, mtnk, e1
				Script: 01000020
				Waypoint: 7
				Max: 5
				Priority: 4
				IsAggressive: true
	MissionHouses:
		Houses:
			Blue:
				Cash: 2500
				TechLevel: 10
				Edge: South
			Red Base:
				Cash: 5000
				TechLevel: 9
				Edge: East
				Base:
					0: gapowr
						Cell: 60,44
				Produces: true
		AITriggers:
			03000001:
				Name: Rush
				House: Red Base
				Teams: 01000010
				TechLevel: 3
				Condition: EnemyOwns
				Type: gapowr
				Comparison: AtLeast
				Amount: 2
				Weight: 50
				LeastWeight: 20
				MostWeight: 70
	MissionSounds:
		Sounds:
			THorn:
				Files: thorna.wav, thornb.wav
				Volume: 70
		Speeches:
			TReady: tall01.wav
```

**Names.** The name of an event, action or step becomes its class's by joining its words, each with a capital:
`time-elapsed` is `TimeElapsed`. The same goes for a word of one of the dump's tables, such as `most-threat`, and for
the field of a value, whose name is its kind, such as `Seconds`. `ai` is written `AI`. A test holds each of our
classes to the fields that the import writes for it: it loads them all, and needs no other.

**Values.** An event, action or step has a field for each of its values, whatever they are. A list is joined by commas,
each with a blank after it; a cell's two numbers are joined by a comma alone. These don't follow the rule above, in
their names or in what they hold:

| Kind | Field | Holds |
| --- | --- | --- |
| `house` | `House` | the house of the map that has this country, by its name; `Anyone` for `anyone` |
| `building`, `unit`, `infantry`, `aircraft`, `type` | `Type` | the type in lower case, as our rules name it |
| `local`, `global` | `Variable` | the number |
| `superweapon` | `Power` | the name as it is |
| `animation` | `Animation` | the name in lower case, as our sequences name it |
| `theme` | `Music` | the track's key in our list of music, `mission_sounds.music_keys` |
| `text` | `Text` | the key of the player's text, `csf_to_fluent.fluent_key` |
| `frames` | `Ticks` | the number |
| `time` | `Tenths` | the number |
| `tech-level` | `Level` | the number |
| `mission` | `Posture` | the word, if it is one of our six ("Postures"), and `Sleep` for `stop` and `wait` |
| `facing` | `Facing` | the angle: 896 for `north`, and 128 less for each step from there by way of `east`. The original's north is the screen's upper right; the engine's, at 0, its top |
| `cell` | `Cell` | the cell, converted |
| `rectangle` | `Bounds` | the part of our map, as its own `Bounds`: with the border of the cells, two rows for each of the file's, and two more at the bottom |
| `tab` | `Tab` | the group of our production queues that the original's tab of this number holds |
| `weapon` | none | a number that no file explains (see "An explosion's weapon") |

**Cells** are the engine's: `x + 8`, and `y - width + 7` with the width of the dump's `size`. That is what the engine's
importer makes of them, whose border is one cell on the left and sixteen at the top.

**A field is left out** where it would hold what its class has without it: a number 0, or the one named below; an empty
list; a wish that isn't there. `true` is the only value of a yes-or-no field but `Enabled`.

| Of | Field | Holds |
| --- | --- | --- |
| the variables | `Locals` | the numbers of those that start set |
| a tag | `Repeat` | `OnceAll` or `Always`, without it `Once` |
| | `Cells`, `Actors` | the cells; the names of the objects |
| | `Triggers` | its trigger, then the one that links to, and so on, by ID |
| a trigger | `Name`, `House` | its name; its house |
| | `Enabled` | `false` where it starts disabled |
| | `Difficulties` | `easy`, `medium`, `hard`: those it exists in, unless it exists in all |
| | `Events`, `Actions` | numbered from 0; always there, even if empty |
| a script | `Name`, `Steps` | its name; its steps, numbered from 0 |
| a team | `Name`, `House` | as in the dump, the house by its name |
| | `Members` | one type for each member: a type as often as the dump counts it |
| | `Script` | as in the dump. One without a script only gathers, or arrives |
| | `Waypoint`, `TransportWaypoint` | the numbers; the second only if it has the flag `UseTransportOrigin` |
| | `Tag` | as in the dump |
| | `Max`, `Priority` | as in the dump; without the first, -1, for any number |
| | `Group` | its group, without it -1 for none. For -2, which is any, `TakesAnyGroup` instead |
| | `Level` | its `veterancy` less 1 |
| | `MindControlled` | what becomes of those it takes over: `Recruit`, `Grind`, `BioReactor`, `Hunt` for 1 to 4; without it they are kept, as for 0 and 5 |
| | the fields of its flags | `true`, in the order of their table below |
| a house | `Cash` | its credits times 100 |
| | `TechLevel`, `Edge` | as in the dump; without the second, `North` |
| | `Base` | its buildings, numbered from 0: the type in lower case, with its `Cell` |
| | the fields of its habits | `true`, in the order of their table below |
| an AI trigger | `Name` | as in the dump |
| | `House` | its house's name; left out for `anyone` |
| | `Teams`, `TechLevel` | as in the dump |
| | `Condition` | the word; without it, `Always` |
| | `Type` | its object in lower case, if the condition asks who owns one |
| | `Comparison` | `Less`, `AtMost`, `Exactly`, `AtLeast`, `More`, `Not`, for the dump's signs; without it, `Less` |
| | `Amount` | as in the dump |
| | `Weight`, `LeastWeight`, `MostWeight` | its weights, which must be whole |
| | `Side` | the word; without it, `Any` |
| | `DefendsBase`, `Difficulties` | as a team's flag; as a trigger's |
| a sound | `Files` | its `Sounds`, each in lower case and with the ending `.wav`, without the `$` that may stand before it |
| | `Volume` | its own, or that of the list's `[Defaults]`; without it, 100 |
| | `IsLooped` | whether `loop` is a word of its `Control` |
| | `Pause` | of one that loops: its `Delay` in ticks of 40 ms, one number, or two to draw between |
| | `IsHeardEverywhere` | whether `global` is a word of its `Type`, its own or the list's |
| a speech | | the file of the mission's side, as a sound's |

The rest of what the list says of a sound has no counterpart in the engine: how far it carries, how often it may sound
at once, which goes first, its changes of pitch and loudness, and a silence before it.

A team's flags, and the things that a house does by itself, each give a yes-or-no field or nothing:

| Flag of a team | Field |
| --- | --- |
| `Aggressive` | `IsAggressive` |
| `AreTeamMembersRecruitable` | `LetsMembersGo` |
| `Droppod` | `ArrivesByPlane` |
| `Full` | `ArrivesLoaded` |
| `IsBaseDefense` | `DefendsBase` |
| `Recruiter` | `TakesAnyGroup` |
| `Reinforce` | `ReplacesLosses` |
| `Suicide` | `IgnoresAttacks` |
| `TransportsReturnOnUnload` | `TransportsReturn` |
| `Annoyance`, `Autocreate`, `AvoidThreats`, `GuardSlower`, `LooseRecruit`, `OnlyTargetHouseEnemy`, `OnTransOnly`, `Whiner` | nothing: those that Yuri's Revenge reads change how a house's own teams are picked or which way they drive, and ours differ there anyway |

| By itself, a house | Field |
| --- | --- |
| `GuardArea` | `GuardsArea` |
| `Harvester` | `ReplacesMiners` |
| `Production` | `Produces` |
| `RepairSell` | `RepairsBuildings` |
| `SellBack` | `SellsBuildings` |
| `SuperWeapons` | `FiresSuperweapons` |
| `Aircraft`, `AutoCrush`, `ContentScan`, `Scatter` | nothing |

**What can't play is left out**, and the tool prints what and why, a line for each:

- a trigger that no tag leads to, one that exists in no difficulty, and, unless another forces it, one that waits for
  nothing and does nothing or for a house to have a building which only the game's list names: nobody ever has one;
- a tag without a trigger, also as the `Tag` of a team;
- an action that names a trigger, tag, team or waypoint which the map doesn't hold or which was left out. A team without
  members counts as one that the map doesn't hold;
- an action that names a sound, a speech or a track which the player's lists don't hold or have no file for, or a type
  by a number and not by its name;
- a team that no action and no AI trigger names, since nothing makes it: ours doesn't make those that the original's
  computer makes by itself (`Autocreate`);
- an AI trigger that has no team or no house, or whose condition asks who owns a type and names none.

Two things that are missing take nothing else with them, and are printed as well: a trigger that another links to,
and one of an AI trigger's two teams. A trigger that waits for something and does nothing stays, since its springing
ends the tag and what else that holds. A step to a waypoint that the map doesn't hold becomes a `JumpToLine` to the
line after it, so that the lines keep their numbers; that is printed too.

What nothing could ever use is left out without a word: an AI trigger that is switched off or that no difficulty has,
the teams that only such ones name, and a script that no team follows which anything makes, not even by way of another.

**Whose.** Triggers and teams name a country, and it is its house that is meant. A house whose section names none is of
the country that it is called after. A trigger may name none, or one that no house has. Then it has no `House`: it acts
for no one, and a team that it makes belongs to the house of the team's type. Everything else that names a house must
find it.

**An error**, and no file, is: a trigger that waits for nothing but does something, and that no other forces; one that
two tags lead to, or that links back to itself; an event that names a type by a number; a country of two houses;
a team's script, tag or waypoint that the map doesn't hold; a step that asks for a posture that none of our six stands
for; an edge of the map other than the four; a flag or a habit in neither table; a weight that isn't whole;
whatever YAML can't hold. The message names the trigger, team, script or house, and of a script the step. A name loses
its outer blanks, and one that is empty then is left out.

**Not played yet.** Without more, the tool writes every event, action and step under its name, and the rules don't load
while no class plays one. With `--allow-missing` it looks up in our sources which classes there are and writes any
other as `NotPlayed`, with the class's name as its `Name`; the player prints each the first time it comes up. A posture
that we don't have counts as a class of its own there, `TakePosture` with its name behind. That list is the mission's
remaining work. So is what stands on the map without an actor of ours: `make missions` leaves it out and takes it from
the carriers of its tag, and says so.

## The lint

`CheckMissionTriggers` runs with the other checks of a map, for each whose world has `MissionTriggers`. An error is

- a name that the mission doesn't have, in any field marked `[MissionReference]`: a house, trigger, tag, team, script,
  waypoint, type, animation, sound, speech, music, text, superweapon, crate or difficulty (but see below for buildings);
- a tag on a cell that the map doesn't have, or on an actor without `MissionActor`; a trigger of two tags;
- a waypoint that lies elsewhere than the map's own, since two importers convert it;
- a team without a waypoint that arrives at its own, one without a house that a trigger makes for the house of its type,
  and a jump to a line that the script doesn't have;
- a blast without a `BlastWeapon`, an `Explosion` without an `ExplosionWeapon`, a building turned off without an
  `UnpoweredCondition`, a storm or a bolt of lightning without a `StormDevice`, the chronosphere's screen without
  `ChronoScreen`, and an AI trigger for a side that `Sides` doesn't name;
- a view (`ResizeView`) that is no part of the map, or too narrow to look at;
- whatever is `NotPlayed`.

What can't come about but stops nothing is a warning: a tag on a cell in the map's border, one that waits for a bridge
to fall where none can, a member that can't jump of a team that arrives by plane, a step that sends a team
to a kind of building that our rules don't have, and a team that only AI triggers make
and that asks for what no house builds.

`CheckMissionRadars`, for the same maps, refuses a building on which a spy darkens its owner's map, by the engine's
`InfiltrateForExploration`, without a `MissionRadar` for the same spies, and a `MissionRadar` where no spy does so. The
engine keeps that trait's info to itself, so the lint finds it by its name, and fails loudly if the engine renames it.

## Importing a map

How a mission's map, its rules, its players and its ground come from the player's files is in
[mission-maps.md](mission-maps.md).

## Rejected

- *A Lua script for each mission, translated from its dump*, as PLAN's step 5 has it. Thirty-eight translations hold the
  original's team sizes, times and places, which are his files' content and can't be in git, and each makes its own
  mistakes.
- *An interpreter in Lua.* A Lua script can't be unit-tested here, every check of it is a game, and games run one at a
  time. It also can't reach what some events and actions need: the selection, the sidebar's tabs, a cameo's flash.
- *The engine's own bots for the houses.* They don't know a planned base, a team's script or an AI trigger's weight, and
  they would play the house their own way.
- *Reading the dump itself at run time.* The engine's lint can't check JSON, and the map's identity, which saved games
  and replays carry, covers YAML only.
- *One state machine for a whole team, as Red Alert's source has.* It moves its units itself, tick by tick. Ours has the
  engine's own activities do that, and only asks whether they are through.
- *Asking the engine whether the player sees a thing, for its discovery.* The engine shows the player what is an ally's
  and what allies see. *The distance from the player's things as they stand* misses what the mission shows and what the
  player explored before. *A hidden player whose shroud gets only the player's sight* would show in the game's lists,
  and its relationships change the game. *A record of each source in the engine's shroud* is an engine patch for what
  the mod measures with the engine's own functions. *A sight trait of the mod's in place of the engine's, which would
  tell the record what it reveals,* would have to replace the engine's on every actor of the rules, of each mission's
  rules and of what the import writes, which gives most actors a range of their own (D-223).

## Edge cases

| Case | What happens | Checked by |
| --- | --- | --- |
| A carrier dies and something waits for "destroyed" and a variable | the death is remembered only if the variable was already set | unit test |
| Another side takes a carrier, by an engineer, mind control or the dominator | it is lost, and keeps its tag, but for a team's | unit test, test map |
| A controller takes a carrier over | its house has attacked it, as its first owner's, before the loss; that is no damage (D-228) | unit test, test map |
| Another side takes a transport | whoever is aboard and isn't that side's is lost too | test map, for mind control |
| What another side takes brings something else along: a refinery the miner at its dock, a miner its slaves, a transport that is freed whom the other side had loaded into it | that changes sides as in any game, and isn't counted as lost | the code of the engine and of upstream's mod |
| An engineer captures what a member of a team has become | the team's tag is told that he came in and that the building is lost, before that leaves the team; the triggers spring in the next tick, when, unless the player commands the team's house, it no longer carries the tag | test map |
| Another side takes a house in the street that soldiers hold | they are lost, and the house isn't, for theirs or for whose it was | test map |
| A vehicle becomes a building in the tick in which a controller takes it over | it isn't lost, and the building is its house's. The dominator's take, a tick after its blast, counts it as lost in that tick, though the building stays its house's | test map, for a controller |
| A trigger or a script gives a carrier to another house, or it is freed from control | it isn't lost, and keeps its tag, but for a team's | test map |
| It gives away one whose mind somebody controls, or a transport with such a one aboard | that one stays under control, isn't lost once more, and goes back to its first owner once it is free | test maps |
| It gives away all that a house has, its controllers among it | those free whom they control, who go back to their first owners (D-058) | test map |
| A carrier goes into a building for good | only `Destroyed` counts it as lost, once | unit test, test map |
| A carrier vanishes by a script, though it is about to go into a building, or with the transport that it is in, its team being the player's own or not | it isn't lost, and carries the tag no more | test map |
| A carrier dies in the tick in which it is hit | the events are met by what it was as it was hit | unit test |
| A trigger destroys the tag it belongs to | its actions run to the end | unit test |
| A trigger forces itself, or two force each other | the second spring is left out | unit test |
| A trigger or an action names something the mission hasn't got | the import leaves it out and says so; `CheckMissionTriggers`, a lint, refuses a name that nothing has | unit test |
| A team's last member dies while a step begins | the team is gone with its next look, a tick later | unit test |
| A team is brought in | its script begins once its members are in the world, so that each gets its part in the first step | test map |
| A member dies, is captured or is mind-controlled on the way | the team goes on without it | test map |
| The leader of a team that follows it dies or leaves on the way | the others still go where it stood as the step began | test map, for a death |
| A slave is in a team that harvests | it is never sent: it works for its miner if it has one, and stands if it hasn't | test map |
| A member of a team that harvests can reach no ore | it waits where it is, and so does the script | test map |
| A slave miner of a house that guards its area goes to other ore | it works there, and neither it nor its slaves, which it lets out there, walk back to where they first stood idle | test map |
| Such a miner changes hands with its slaves, and back | they work on; a slave takes no post from the change while it works, so once freed it guards where it is freed | test map |
| An enemy passes such a miner at its work | it follows the enemy no farther from there than any guard would, comes back, and works on | test map |
| Such a miner is sold, and frees its slaves to its own house | they guard where they are freed: one that a script walks off goes back there | test map |
| A miner of a house that guards its area harvests far from where it first stood idle | it isn't called back, as it is never idle while it works | test map |
| A soldier dies as it jumps, or its plane is shot down | the team starts once the others have landed, and is over if there are none | test map |
| The cells beneath a plane are all taken | it comes back up to ten times, and takes home who couldn't jump | test map |
| No way leads an empty transport to the map's edge | it stays where it is | test map |
| The controller of a member that joined by mind control dies | that goes back to its owner, and nothing replaces it | unit test, test map |
| A bunker is taken while a member is on its way there | it counts as through with its part | test map |
| A house in the street is full, or badly damaged | the soldiers go to the next one; with none, they have no part | test map |
| A house in the street is held by a side's soldiers | the triggers count it as whose it was before: a side is out of buildings although its soldiers still hold houses | test map |
| A house is taken by another side while a soldier is on his way | he stays outside, and counts as through with his part | test map `garrison`, for one soldier |
| A member turns into something else | that takes its place, with its tag | test map |
| A unit that the player has ordered about turns into something else, or is taken over and freed | a team takes it as any other | test map, where a yard can pack up |
| A member is ordered elsewhere, or its way is cut short | it counts as through with its part | test map |
| A member rides in another as a step begins | it goes where that goes, and the step doesn't wait for it | test map |
| A member is deployed as a step sends it on | it packs up first, also out of a deployment that has only begun | test map |
| A trigger waits until the player discovers something of an ally's, which the engine shows them wherever it is | it is met once the player's own sight comes to it, as a camera's of theirs does | test map |
| An ally's unit sees something of a house's, and the player sees it by that | the player hasn't discovered it | test map |
| Something comes where the player explored before, or where the mission showed them, and nothing of theirs sees it now | the player discovers it | test maps `mission-triggers`, `mission-later-triggers` |
| The map goes dark where an ally's unit sees what the player explored before, and somebody comes there | the player doesn't discover him, though the engine shows him to them | test map |
| A unit of the player's goes over to an ally, and back after the map has gone dark | it sees for the player only while it is theirs; back, it looks around anew and they discover what it sees | test map |
| A soldier, on his way, comes from where the player explored to where only an ally sees | he isn't discovered, as the engine finds him by the cell ahead | unit test, for the cells that a unit takes up; no map can time it |
| Something comes where a unit of the player's saw only on its way past | they discover it: the record keeps all that their sights revealed on the way | test map |
| A unit of a house that the player commands sees something | they discover it, as by their own sight; not what it shows only others | test map |
| A unit of the player's stops between the places where its sight was measured, and maybe sets out again a tick later | the record marks what it sees from where it stopped, as the engine does in the unit's own tick | unit test, for when the record looks in the unit's own tick; by hand, for the place that it looks from, which no map tells apart |
| A sight of the player's grows, or comes back, where its unit or building stands, as once a building has power | the record marks what it reveals then, from where the unit stood as the engine looked | test map, for a soldier's sight that the script opens |
| A unit of the player's comes onto the map with its sight closed | it reveals nothing, as the engine takes the state of a sight only as it adds the unit | test map |
| The map goes dark while a unit of the player's moves on within a cell | the record keeps what it revealed at its last look, as the engine keeps what its sight covers | by hand, against the engine's code |
| A thing that the rules have the shroud find by its centre, as an aircraft, is in the air | it stands where its centre is, as the engine finds it, not on the cell beneath | test map, for a helicopter that hovers |
| A building that freezes under the fog stands where the player has explored only cells of its footprint that it doesn't take up | it is discovered, as the engine finds it by its whole footprint | test map, for a service depot |
| What the player's spy plane, psychic reveal or carrier launches sees something, as a camera or a plane | they discover it: it reveals the map to them as all that they command does, though none of these is a mission's | test map, for a camera |
| A spy satellite of the player's has power, or has none | with power they discover all that is on the map and nothing hides, after a darkening too; without, nothing of it counts | test map |
| A spy of another house's gets into a radar of the player's | the map goes dark for them as after a trigger's darkening: they no longer discover anything where they explored before and see nothing now | test map |
| A spy of the player's gets into another house's radar, and the engine shows them what that house had explored | they discover nothing by that, but still what their spy saw on his way, as their own map didn't go dark | test map |
| A spy gets into a radar of the player's while the engine's GPS keeps their map, which nothing in the rules launches | the map stays as it is for them, and so does the record, as the engine asks the same | by hand, against the engine's code |
| A spy gets into a radar that has changed hands, or one of a house that the player commands | the map goes dark for whoever owns it as he gets in, as the engine has it: for the player only if it is theirs then | by hand, against the engine's code |
| The map goes dark after a teleport in the same tick, as a teleport has a darkening done again | the record measures what the player's things reveal from where they stand then, as the engine does | test map, for an ally's soldier where the scout jumped from |
| The map goes dark at the end of a tick, as a script's delayed action darkens it, after a sight of the player's has closed in its unit's own tick, or a unit of theirs has stopped | the record leaves what the sight covers as the engine left it in that tick | test map, for a soldier whose eyes close |
| A unit of the player's jumps, and its sight changes in its own tick right after | the record measures the change from where the unit landed, as it looks as soon as the unit has jumped | test map, for a soldier whose eyes open as he jumps |
| Something other than a mission's teleport moves a unit of the player's at once between the mission's tick and the unit's own, which nothing in the rules or the missions does: a script's teleport, too, is the unit's activity, which comes before the mission's tick | the record takes in the move at its next look, so what the unit's own tick changed in between counts from where it stood before | by hand, against the engine's code |
| A sight's range changes by a multiplier, which no rule has | the record takes the new range as it reads it, maybe a tick before the engine's sight looks with it | by hand, against the engine's code |
| A thing of the player's that reveals the whole map leaves it without dying, which none in the rules does | its reveal counts no more, though the engine's goes on; what it revealed stays explored until the map goes dark | by hand, against the engine's code |
| A superweapon of the player's, as a nuke, shows them where it strikes | it doesn't count: the engine reveals that by an effect, which is no thing of theirs that the record could follow | by hand, against the engine's code |
| Another house's superweapon, which everybody sees, sees something | the player hasn't discovered it, as by an ally's sight, though the engine shows it to them | test map, for an ally's sight |
| Something stands outside the map's bounds | nobody discovers it, as the engine never explores there, though it shows a lamp anywhere | test map, for a lamp in a soldier's sight |
| Every house that a trigger waits for has been discovered, and another trigger waits for a carrier | the record is kept: the carrier is discovered where the player explored before | test map |
| A spy in another's guise, or a mirage tank as a tree, of a house's comes into the player's sight | the house is discovered by it: what counts is whose it is, not what it looks like | test map, for a spy |
| Something becomes a house's in the player's sight, as what the dominator takes does | the player has seen something of the house's, though nothing of what it had before | test map |
| A soldier sits in a transport in the player's sight, and a trigger waits for his house or for him | he isn't seen, though he seems to stand where he got in | test map |
| A lamp of a house's stands in the player's sight | it isn't something of the house's: everyone sees a lamp from the start, and a map gives one to any house | test map |
| A lamp carries a tag whose trigger waits for its discovery, and stands in the player's sight | it is discovered, though it takes no room | test map |
| A trigger that waits for a house is enabled after the player discovered something of it that is gone since | it is met at once, as that was looked out for from the start | test map |
| A cloning vat copies a soldier that its house trained | the copy isn't a soldier that the house trained | test map |
| Radiation, a virus's gas or a trigger's blast hurts a carrier | it isn't somebody's fire, as the world fires them (D-122) | unit test; test map, for a blast |
| Something blows up as it is destroyed, and its blast hurts a carrier | it is its fire: the engine names it as the one who fired, as for a shot, unless its rules name the killer | unit test |
| A shot of the carrier's own house hurts it | it is somebody's fire | unit test |
| No way leads a member to its part, or it is blocked for good on its way | it has no part; it is let off its part after 500 ticks | unit test, test map |
| A carrier is to put its passengers down where none can get off, as on the water | it goes to the nearest place where one can, or keeps them if there is none | test map |
| The player gives an order to a member of a team of theirs | it leaves the team, but for an order how to stand | test map |
| They send off a unit of a second house that they command | the same as with their own: it leaves its team, which doesn't take it back, and keeps the team's tag | test map `mission-second-house` |
| They select a unit of a friend's whom they don't command, and click | nothing | the same |
| A member's transport dies with it aboard | it dies too, as everywhere | test map |
| A script gives its team to another house, some of it aboard a transport | everybody stays in the team, with its tag and as it has them stand; it isn't lost; what it lacks it takes from the new house, unless the player commands that | unit test, test map |
| A house of the computer's gives away a team that it made by itself | it may make another in its place, unless there are as many of the type by then as there may be, whosever they are; how the team ends counts for the trigger that had it made | test map |
| A team's target changes hands or dies | the step looks for another, or is done | test map |
| `TeleportAll` moves a team on its way | its members go on from there to where the script sent them, once all of them are there | test map |
| It moves a unit that guards the area around its post, or a miner | the unit's post is where it stands then; the miner looks for ore around that, not around its refinery | test map |
| It moves a unit in the middle of what can't be broken off, such as the way out of a transport | the unit jumps once that is over, and its team's script waits as long | test map |
| Such a unit changes hands before that, or dies | it jumps all the same, as in the original it would be there already; it is let be | test map |
| What it does takes longer than `TeleportPatience` | it stays where it is, and a miner goes back to work there; its team goes on without waiting for it; what the player has explored meanwhile stays so | test map, for a miner and a tank of no team |
| It is told to jump again before it has | it goes to the later place, and a miner to work there | test map |
| It lands on a soldier and crushes him, and a script that is told so teleports more units at once | those go too | test map |
| It finds no room at the waypoint | the unit stays where it is and stops; a team's member goes on with its part | test map, for units of no team |
| It is for a house of which a unit is aboard something, a slave, or leaving the map | that goes where its carrier goes; goes if its miner does; leaves | test map |
| Two actions show or darken the map in one tick, or one does so while a unit of the player's has yet to jump, which may change hands, be sent on by its new house or die before that | each place is as the last that was for it left it | test map |
| A team's target is hidden, or passes itself off as a friend | the team leaves it alone | test map |
| A team is sent for bare ground | each who can fires one salvo at it, and its turret lets go | test map |
| A script jumps in circles without a step that takes time | one step a tick | unit test |
| A script hands its team to another in its last step, or two hand it to each other | the team isn't over; it comes to the other's first step a tick later | unit test, test map |
| The view or the chronosphere is to come to a team of which nobody is on the map, as all ride in a transport that isn't one of them | neither does, and the superweapon keeps its charge | test map |
| Two teams ask for the same unit | the one with the higher priority gets it, if the other's type lets it go | test map |
| A trigger that springs once has its own team made again | the new team has its tag anew, and is lost to it as the first was | unit test, test map |
| Two teams that are there at once have a tag that springs once | it springs for the first that something happens to, and for a team that is made after that; one that springs once for all of its carriers waits for the members of both | unit test |
| A trigger enables, disables or destroys a trigger of a team's tag, or destroys the tag, be it before the tag springs, once it has, or as it does | that holds for whatever team is made later | unit test |
| An action breaks up a team in the tick that brought it in | its members arrive all the same, in no team | test map |
| The house of a team is defeated | its teams play on | — |
| Something stands for long where a house's plan has a wall | the house pays for no wall there, goes on with the rest of the plan, and puts that one up once there is room | test map |
| A house's plan has a building past the map's edge | it goes up at the nearest cell with room on the map, or not at all if none is near, and the house pays for none it doesn't put up | test map |
| A trigger destroys a lamp | it is gone, with its light, and what waits for its end springs | test map |
| A waypoint lies outside the map | its units arrive on the nearest cell inside | test map |
| The unit of a crate fits on no cell around it | the crate gives nothing, and is gone, as the engine's own | — |
| Another house's unit stands beside a crate as it is taken | it gets what the crate gives, as the taker does | test map |
| A helicopter hovers above a crate as it is taken | it gets nothing | test map |
| A building stands beside a crate that gives a rank | it stands as it stood | test map |
| Time is added to a countdown that ran out | it stands with that time until a trigger starts it, and then runs out once more | unit test, test map |
| A house prefers a kind of thing that its enemy has none of | its superweapons aim at the enemy's dearest building | test map |
| A building that a trigger turned off changes hands | it stays off, as an actor keeps its conditions when it changes hands | test map |
| The mission ends while a trigger runs | the rest of its actions still run; nothing springs after, and the clock and the countdown stand still | unit test |
| The last required goal is reached before the win | it stays open until the win, or until another is given | unit test |
| A trigger wins a mission that the player has just given up, or that is lost | nothing: a mission ends once | test map |
| A saved game is loaded | the same triggers have sprung at the same tick, and what the engine selects as it loads springs nothing | by hand |
| The input is locked while the player draws a frame, holds a key or has an order's cursor | the frame may finish; the key counts as let go of; the cursor is put away | by hand |
| The mission ends, or is given up, with the input locked | the player has it back | by hand |
| The camera is sent on while it still glides | it goes on from where it is | by hand |

## Tests

The logic that asks the engine for nothing (the order of events, what is remembered, repeats, clocks, the countdown, the
goals, the choice of an AI trigger, a script's lines) has unit tests on made-up missions, and so have the engine's rules
that the record of what the player explores copies, also when a sight looks anew. The record's own rules (the map's
bounds, what a darkening forgets, a cell that the edge of the map cuts) have none, as a `Map` needs the mod's data.
Breaks in `mission-discovery` catch the first two: the bounds are one rule for what the record marks and what it
answers, either of which alone keeps a cell beyond them unexplored, so a break takes out both. The third needs a raised
cell at the edge of a map, which no test map has, and is checked by hand against the engine's `Map.Contains`. Twelve
test maps with made-up data play the rest, each with breaks that its cases must catch: `mission-triggers`,
`mission-teams`, `mission-later-triggers`, `mission-later-events`, `mission-later-steps`, `mission-later-errands` and
`mission-later-houses` (what only the later campaigns have of triggers, events, steps and actions), `mission-arrivals` (planes, transports that leave,
tank bunkers and mind control), `mission-houses` and `mission-second-house` (one that the player commands),
`mission-guarding-miners` (the miners of a house that guards its area) and `mission-discovery` (what the player
discovers by their own means). None has a case for `FlashTeam`, a line that calls what other cases check, nor for
`AnnounceLose`, which ends one of the missions. What is only seen or heard is sprung there, and looked at in the
missions. Each of those is played to a win and to a loss.

## Open questions

Each is checked in play against the original, with what we do until then:

1. Does a failed variable check hold a trigger's clock back as well? Ours does.
2. Does enabling an enabled trigger start its clock again? Ours doesn't.
3. Where exactly does a reinforcement without a transport enter? Ours stands at its waypoint at once.
4. Does a team whose type ignores attacks fire while it stands? Ours fires at what is in its range.
5. How fast are the camera's speeds? They count from 0, and no source gives their unit. Each of ours is faster than the
   one before by an eighth of a cell a tick, and 0 is that fast itself.
6. What does a looped sound's pause do? ModEnc gives it a meaning only before a sound that plays once. Ours pauses so
   long between two files of the loop.
7. May a construction yard pack up in a mission? The original has the option among its rules for skirmishes alone
   (`MCVRedeploys` of `[MultiplayerDialogSettings]`), so ours doesn't allow it.
8. How long does a team keep at something that it can't get to? Ours lets a member off after 500 ticks without a step
   or a shot.
9. Do the game's own AI triggers play in a mission that doesn't list them? Ours do, unless the map switches them off
   (D-201). We know that from ModEnc alone.
10. What does a unit see whose sight is larger than ten cells? Ours sees ten (D-204).
11. Whose is a team that comes by chronosphere, if its type names another house than the trigger? Ours is the type's
    (D-205).
12. Does a house in the street that a side's soldiers hold count among the side's buildings, for the triggers that wait
    for the last of them, for one of its type or for its loss? Ours counts it as whose it was before (D-206).
13. What do those do whom `TeleportAll` moves, and does it move everybody? Ours drop their orders, unless a script or
    the ore calls them; aircraft, deployed slave miners with their slaves, and transports on their way out don't go.
14. How long does the panic last that a script causes, and what does infantry do in it that isn't easily frightened?
    By ModEnc the one sort runs about and the other lies down until `CalmDown`; ours each runs from its cell once.
