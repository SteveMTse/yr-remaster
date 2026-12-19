# The mission player: the original's triggers, played by the engine

M7 to M10 rebuild 38 missions. What happens in one is data in its map: triggers, teams, scripts, variables and
waypoints, which `triggers_dump.py` reads (`mission-triggers.md`). This note covers what plays them: one interpreter in
C#, the files a mission is made of, and how they are built. The decision to interpret rather than translate is D-190.

Nothing here comes from a map. The rules come from ModEnc, from the mission editor and the Red Alert source that EA
published under the GPL (`docs/CREDITS.md`), and, where those are silent, from what the player's own maps need to make
sense, checked in private.

## What a mission is made of

`make missions` writes one folder for each mission, `mods/yr/maps/campaign/<id>/`, which git ignores:

| File | Holds | Written by |
| --- | --- | --- |
| `map.yaml`, `map.bin` | the terrain, the players, every placed object under its own name | `--import-mission` |
| `triggers.yaml` | waypoints, variables, tags, triggers, teams, scripts, AI triggers and the houses' plans | `mission_data.py` |
| `rules.yaml` | what the map changes of the rules for itself | `rules_from_ini.py`, given the map |
| `mission.yaml`, `<id>.lua` | our part: the goals, by string ID, and what must differ from the original | copied from `mods/yr/missions/<id>/` |

Only the last row is in git. It names strings, triggers and objects by ID and holds no number of the original's. The
texts that a mission shows need no file: the mod loads the player's whole string table.

The map lists its rules in this order: `yr|rules/campaign.yaml`, `rules.yaml`, `triggers.yaml`, `mission.yaml`.
`campaign.yaml` is ours and committed: it puts the traits below on the world, the players and the units, and takes the
skirmish traits away.

## The traits

| Trait | On | Does |
| --- | --- | --- |
| `MissionTriggers` | the world | holds the waypoints, the variables and the tags with their triggers; looks at the triggers every tick and runs their actions; keeps the countdown and a census of what every house has and lost |
| `MissionTeams` | the world | holds the team types and scripts; makes teams, moves them through their scripts and breaks them up |
| `MissionHouses` | the world | holds every house's plan: its base, whether it produces, its AI triggers; builds and replaces what the plan asks for |
| `MissionActor` | every unit and building | says what the actor counts as, keeps its tag and its team, and tells both what happens to it |
| `MissionBridge` | every bridge that can fall | tells the tags on the cells beneath it as it does |
| `MissionPosture` | every unit that moves | what the unit does while nobody orders it about |
| `MissionGoals` | the world | gives the player the mission's goals, notes those that are reached, and ends the mission |
| `MissionView` | the world | does with the player's screen what the mission asks: moves the camera, takes no input, darkens the radar, says what the countdown counts to |
| `MissionSounds` | the world | holds the sounds and speeches that the mission names, and plays them |
| `ChronoScreen` | the world | takes the colour out of the player's view and lets it come back |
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
| `OnceAll` | as `Once`, but what happens to a carrier counts only once it has happened to each of those that still carry the tag |
| `Always` | its actions run, and it forgets its events and starts over; the tag's other triggers go on as they were |

In Red Alert's source a carrier lets go of such a tag as it meets the event, and the actions run once none is left. Ours
keeps the carriers until the actions have run, since some of those are for them: to change hands, to be sold. Whoever is
gone without having met the event isn't waited for, but springs nothing by that either.

**Enabled.** A trigger that is disabled looks at nothing and remembers nothing. Enabling one that is enabled already
changes nothing, and one that is gone can't be enabled. One that is forced runs its actions at once, whatever its events
say and whether it is enabled or not, and then its tag goes the way of its repeat. A trigger that is running its actions
can't spring again inside them.

**Whose.** Every trigger has a house. "Its credits", "no factory left" and the counts of what was lost speak of that
house; an event with a house of its own speaks of that one. Where a house has to bring the event about, as in
`EnteredBy`, -1 is `Anyone`; one that looks at a house, as `AllDestroyed` does, needs its name.

**Difficulty.** A trigger that the mission's difficulty leaves out isn't there at all, and an action on it does nothing.

**The countdown** runs from the moment its time is set. The timer's own actions stop it and have it run on. It runs out
once, and then stands, whatever starts it, until it is set again.

**As it was then.** By the time that a trigger looks at an occurrence, the carrier may be dead, and have neither health
nor owner. So whoever raises one says with it whose the carrier was, what health it had and whether a spy or an engineer
had got in.

## The events

Each is a class `<Name>Event` in `OpenRA.Mods.YR/Missions/Events/`, named as `trigger_types.toml` names its number, and
its fields are its values in `triggers.yaml`. M7 plays these; each later campaign adds its own.

| Names | Kind | Met when |
| --- | --- | --- |
| `Never` | state | never: such a trigger is there to be forced |
| `TimeElapsed`, `RandomDelay` | state | the trigger's clock shows `Seconds`; about `Ticks` |
| `MissionTimeElapsed` | state | the mission has lasted `Seconds` |
| `MissionTimerExpired` | occurrence | the countdown reached zero |
| `LocalSet`, `LocalClear`, `GlobalSet`, `GlobalClear` | variable check | `Variable` is set; isn't |
| `EnteredBy`, `EnteredOrOverflownBy` | occurrence | a unit of `House` enters a cell with the tag, or a building with it: as passenger, captor, spy or occupant. The second counts aircraft over the cell |
| `CrossesVerticalLine`, `CrossesHorizontalLine` | occurrence | a unit of `House` enters a cell on the column of the tagged one; on its row |
| `SpiedOn` | occurrence | a spy gets into a carrier |
| `DiscoveredByPlayer` | occurrence | the player sees a carrier for the first time |
| `SelectedByPlayer` | occurrence | the player selects a carrier. The selection is local, so it travels as an order |
| `AttackedBy`, `AttackedByAnyone` | occurrence | `House` hits a carrier; someone who is no friend of its owner's does |
| `FirstDamaged`, `QuarterHealth` | occurrence | a carrier is damaged, by whatever it was; and has a quarter of its health left or less |
| `Destroyed`, `DestroyedByAnyone`, `DestroyedNotInfiltrated` | occurrence | a carrier is gone for good, and a sale counts; killed by someone who is no friend of its owner's; without a spy or an engineer ever having got in |
| `AllDestroyed`, `AllUnitsDestroyed`, `AllLandUnitsDestroyed`, `AllNavalUnitsDestroyed`, `AllBuildingsDestroyed` | state | `House` has none left: of anything; of infantry, vehicles and ships; of infantry and vehicles; of ships; of buildings. Aircraft never count |
| `BuildingsDestroyed`, `UnitsDestroyed` | state | the trigger's house has lost `Count` to others: buildings; infantry, vehicles and ships |
| `NoFactoriesLeft`, `CreditsBelow` | state | the trigger's house has no building that produces; has less than `Credits` |
| `LowPower`, `FullPower` | state | `House` uses more power than it makes; doesn't |
| `BuildingBuilt` | occurrence | the trigger's house finished a building of `Type` |
| `BuildingExists`, `BuildingGone` | state | the trigger's house has one of `Type`; has none |
| `TypeExists`, `TypeGone` | state | at least `Count` of `Type` are in the world, whoever's; none is |
| `BridgeDestroyed` | occurrence | the part of a bridge that lies over a cell with the tag falls |

An event that passes in a moment says in `ListensTo` what it is told of, and only then is the world asked: no cell is
watched, and no actor awaited, that no trigger asks about.

A bridge falls part by part, and what happens at its other end is nothing to the tag. The engine's high bridges belong
to the terrain, so nothing can bring one down, and a trigger that waits for it never springs; the lint warns of it. A
cell beneath one counts as entered by what drives over the bridge, too.

## The actions

Each is a class `<Name>Action` in `OpenRA.Mods.YR/Missions/Actions/`, one file for each group. "Its house" is the
trigger's.

| File | Action | Does |
| --- | --- | --- |
| `TriggerActions.cs` | `Nothing`; `EnableTrigger`, `DisableTrigger`, `DestroyTrigger`, `ForceTrigger` (`Trigger`) | as named |
| `VariableActions.cs` | `SetLocal`, `ClearLocal`, `SetGlobal` (`Variable`) | as named |
| `CountdownActions.cs` | `SetTimer` (`Seconds`), `StartTimer`, `StopTimer`, `TimerText` (`Text`) | setting it starts it; the text stands beside it on the screen |
| `OutcomeActions.cs` | `Win`, `Lose` (`House`) | the player wins when `Win` names the player's house or `Lose` another, and loses otherwise |
| | `AnnounceLose` | the player loses |
| `TeamActions.cs` | `CreateTeam` (`Team`) | its house makes a team, of the units it has first |
| | `DestroyTeam` (`Team`) | every team of the type breaks up; its members stay |
| | `Reinforce` (`Team`), `ReinforceAt`, `ReinforceByChronosphere` (`Team`, `Waypoint`) | a whole team arrives: at its own waypoint, for its own house; at the one named, for the trigger's; there with the chronosphere's flash |
| | `FlashTeam` (`Team`, `Ticks`) | its members flash |
| `HouseActions.cs` | `AllHunt` (`House`) | every unit of the house's hunts |
| | `FireSale` (`House`) | the house sells its buildings, and its units hunt |
| | `AllChangeHouse` (`House`) | everything of its house's becomes the one named's |
| | `MakeEnemy` (`House`) | its house and the one named are enemies |
| | `ProductionBegins`, `AITriggersBegin`, `AITriggersStop` (`House`) | the house's plan (below) starts or stops |
| | `DestroyAllOf`, `DestroyBuildingsOf`, `DestroyLandUnitsOf`, `DestroyNavalUnitsOf` (`House`) | kills them; aircraft go with all |
| | `CreateBuilding` (`Type`, `Waypoint`) | its house gets the building there, at once, unless another stands there |
| | `RestoreStartingBuildingsOf` (`House`) | each building that the map gave the house is whole again, or stands again |
| | `SetBaseCenter`, `SetPreferredTarget` (`Waypoint`), `ClearPreferredTarget` | where its base counts as being; where its superweapons aim |
| | `SetSuperweaponCharge` (`Power`, `Percent`), `SetSuperweaponRecharge` (`Power`, `Ticks`) | of its house's superweapon |
| | `SetTechLevelOf` (`Type`, `Level`) | the type can be built, or no longer |
| | `Cheer` (`House`) | those of its infantry cheer who have nothing to do |
| `CarrierActions.cs` | `ChangeHouse` (`House`), `DestroyAttached`, `SellBuilding`, `EvictOccupiers`, `WakeSelf` | done to every carrier of the trigger's tag |
| `ViewActions.cs` | `RevealMap`, `ReshroudMap`, `RevealAround`, `RevealZoneOf` (`Waypoint`) | of the player's shroud |
| | `MoveCamera` (`Speed`, `Waypoint`), `JumpCamera` (`Waypoint`), `LockInput`, `UnlockInput`, `ResizeView` (`Bounds`) | what the player sees and may do |
| | `FlashBuildings`, `FlashCameo` (`Type`, `Ticks`), `OpenSidebarTab` (`Tab`), `RadarEvent` (`Waypoint`), `BlackoutRadar` (`Ticks`), `ChronoScreen` (`Ticks`) | to the player alone |
| `MediaActions.cs` | `ShowText` (`Text`), `PlaySpeech` (`Speech`), `PlaySound` (`Sound`), `PlaySoundAt` (`Sound`, `Waypoint`), `StopSoundsAt` (`Waypoint`) | to the player alone |
| | `PlayMovie`, `PlayMovieInGame`, `PlayMoviePaused` (`Movie`) | nothing until M14 decides about movies |
| `EffectActions.cs` | `PlayAnimation` (`Animation`, `Waypoint`), `Explosion` (`Weapon`, `Waypoint`), `Damage100` (`Waypoint`), `CreateCrate` (`Crate`, `Waypoint`), `ClearSmudges` | in the world |

`SetTechLevelOf`, `ResizeView`, `FlashCameo`, `OpenSidebarTab`, `Explosion` and `ClearSmudges` have no class yet, and
neither has the step `OccupyTankBunker`: a mission that asks for one isn't done (see "Not played yet").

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

- `Text` is the key of a text: the player's own, or one of ours where the original has none.
- A goal comes with the first of the triggers in `GivenBy` that springs, and without any at the start. One that is
  required must be there from the start, or the engine would know nothing by which to lose the mission.
- It is reached with the first in `ReachedBy`, and without any with the win.
- **The last required goal that is open is never closed before the win**, as the engine would end the game there and
  then. It is looked at again whenever a trigger springs, since the next goal may have come by then.
- **Winning** closes every goal that the player has, but for an optional one that no trigger showed to be reached.
  **Losing** fails the first required one that is open, which is enough for the engine.
- Then nothing springs any more, and no time goes by for the mission. The action's trigger still runs the rest of its
  actions, which may show a last text. The engine plays on for a moment and shows the outcome, as after any game.

## The player's screen

What a mission does with the screen is the player's own: it never reaches the simulation, and a replay shows it without
keeping its viewer from anything.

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

A **team type** is a list of members, a script and a few wishes; a **team** is one made from it, and belongs to a house.

- **Made** by `CreateTeam`, or by a house that makes its own. It takes the nearest units of its house that it lacks:
  those that are in no team, or in one of a lower priority whose type lets its members go, of the group that it asks
  for, and that may be recruited at all. A team that still lacks some looks again every second, and takes what its
  house produces meanwhile. It starts its script once it is full.
- **Brought in** by `Reinforce` and its kin: every member is created on a free cell as near the waypoint as there is
  one, with the rank that the type asks for. Where the type wants it, the members that can carry others arrive with
  those that fit in them aboard. The team starts its script at once, whatever it lacks.
- **Members** leave a team as they die, change hands or are taken by another. One that becomes something else, as a
  vehicle that deploys into a building does, stays in it as that. A team that replaces its losses recruits again; a team
  without members is gone.
- **At the end of its script** a team breaks up. Its members stay where they are, on guard, and may join another.
- **Its tag**, if the type has one, is carried by every member.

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
may jump in circles. A step that can't be done, such as an attack on a kind of building that nobody has, is done at
once.

| File | Step | What the members do | Done when |
| --- | --- | --- | --- |
| `MoveSteps.cs` | `MoveTo` (`Waypoint`) | go there as the team goes | each has stopped, or is within the stray distance of it |
| | `PatrolTo` (`Waypoint`) | go there, always stopping to fight | the same |
| | `MoveToOwnBuilding` (`Type`, `Which`) | go to the building of their house's | the same |
| | `RegroupAtOwnBase`, `GatherAtEnemyBase` | go to the middle of their base; to the safe distance from the enemy's | the same |
| | `Scatter`, `Face` (`Facing`) | leave their cells; turn | each has |
| `AttackSteps.cs` | `Attack` (`Target`) | go for the enemy of that kind that is nearest to the team, all for the same, then for the next | none is left that one of them could hit |
| | `AttackAt` (`Waypoint`) | each does to the building there what a click of a player's on it would: capture, plant, garrison, fire; without one, fires at the ground | it is gone or changed hands, or nobody is at it |
| | `AttackBuildingAt` (`Waypoint`), `AttackBuilding` (`Type`, `Which`) | the same, to the building there; to the one that `Which` picks of those that aren't their side's | the same |
| | `TakePosture` (`Posture`) | take up the posture | never, unless it is `Guard` |
| `WaitSteps.cs` | `Guard` (`Tenths`) | stand guard | so many tenths of a minute have gone by |
| | `Flash` (`Ticks`), `Panic` | flash; the infantry runs apart | at once |
| | `JumpToLine` (`Line`) | — | at once; the next is that line, of which the first is 1 |
| | `SetLocal`, `ClearLocal` (`Variable`), `RegisterSuccess` | — | at once |
| | `DeleteTeam` | vanish | at once |
| | `ChangeHouse` (`House`) | change hands | at once; the team is over |
| `TransportSteps.cs` | `LoadOntoTransport` | board those of the members that can carry them | nobody is on the way aboard |
| | `Unload` (`Keep`) | those that carry others put them down where they are | each has; then the team lets go whom `Keep` doesn't name |
| | `Deploy` | each that can deploys | each has |
| `EnterSteps.cs` | `GarrisonBuilding`, `EnterBioReactor`, `OccupyTankBunker`, `EnterGrinder` | each that can enters the nearest of the kind: a neutral one that takes soldiers; one of their own side's | nobody is on the way in |

**What a click would do.** An engineer captures, a SEAL plants a charge, a spy slips in and a tank fires: the original
decides by each unit's abilities, as ours does when a player clicks. So these steps ask the unit's own traits for the
order that a click would give, and give that (`ClickOrders`). Which order a click picks depends on the world alone,
never on who sits at the machine.

### Postures

What a unit does when nobody orders it about is its **posture** (`MissionPosture`, on every unit that moves). The map
gives each placed unit one, a script's `TakePosture` step sets it, and a change of hands sets it back to `Guard`.

| Posture | The unit |
| --- | --- |
| `Guard` | fires at what comes into its range, and stays |
| `Sticky` | the same, and no team takes it |
| `AreaGuard` | goes for enemies that come near where it stands, and walks back once it is too far from there |
| `Hunt` | looks for enemies wherever they are |
| `Sleep` | does nothing, even under fire, until it is woken |
| `Harmless` | the same, and nobody fires at it unless told to |

## Houses

Every house of the map is a player, named as in the map; `MissionHouses` holds their plans. The one that a person plays
is marked, and nothing here acts for it. The others see the whole map, as the original's computer does, and look about
once a second, each in a tick of its own.

- **Units.** Once its production begins, a house builds what its teams lack, the team that has waited longest first: one
  unit at a time for each kind of factory, at the type's cost and in the time that a skirmish would take. Before that it
  builds a miner for each refinery that came with one and has none any more, if it replaces them (`ReplacesMiners`). It
  needs the factory, and not what the type asks for beside it: the original's computer can build what it needs. What
  nobody is to build (`~disabled` in our rules, a `TechLevel` of -1 in the original's) it doesn't build either.
- **Base.** The plan lists buildings with their places, in order. One is there while a building of its type stands in
  its place, whoever has it. While its production is on and it has a construction yard, a house puts up the first that
  is missing, at its cost and in its time, whatever the type asks for beside it. The house's own units step aside for
  the building. If something else is in its place, or they stay, it goes up at the nearest cell with room, as the
  original's does; without one within ten cells, the house goes on with the next of its plan.
- **Repairs and sales.** A house that repairs (`RepairsBuildings`) does so to each damaged building as long as it has
  money. One that sells (`SellsBuildings`) sells a building with less than a quarter of its health that it doesn't
  repair, but not its construction yard, nor one with a tag. The map says of each building whether either may happen to
  it. A trigger that sells (`FireSale`, `SellBuilding`) doesn't ask.
- **AI triggers** make teams once `AITriggersBegin` names the house: at each look, so many ticks apart, one whose
  condition holds is drawn by its weight, which rises when its team registers a success and falls when the team ends
  without one. It has to be for the house and its side, and for no more technology than the house has. The rules say for
  each difficulty how long it is between two looks, how many teams of this kind a house has at one time, and how many
  that are there to defend its base.
- **Superweapons** are fired as they are ready, at the preferred target if a trigger has set one, and else at the
  dearest of the enemy's buildings.
- **Money** comes from the plan's credits and from its own miners, as a skirmish house's does.
- **The enemy** of a house is the player's house if they are enemies, and else the first in the map's order that is.

What the plan leaves unsaid or the original does otherwise:

- The dump's `percent-built` says how much of the base stands as the mission begins. The map places those buildings by
  itself, so nothing reads the number. No source says whether a house whose base stood whole puts up again what it lost
  (ModEnc: such a house typically doesn't build from its plan); ours does, as Red Alert's source does.
- Slave miners come with no refinery, so a house of Yuri's doesn't replace those that it lost. The original counts them
  apart (`AISlaveMinerNumber`).
- The original also sells what draws power while its house is short of it (`PowerEmergency`), and sells by chance, where
  ours does so at the next look.
- A team's own `tech-level` and an AI trigger's `skirmish` are read by nothing.

## Saved games and replays

The engine saves a mission by playing its orders again, so all of this must give the same result twice: whole numbers
only, `World.SharedRandom`, and lists in the file's order. What a person does outside orders (selecting, moving the
camera) is never read by a trigger except as an order. `MissionTriggers` adds the number of springs, the variables and
the countdown to the sync hash. What the engine selects by itself, as it loads a game or as a unit turns into another, is
no selection of the player's, and no order goes out for it.

## Interfaces

Namespace `OpenRA.Mods.YR.Missions`; the traits are in `OpenRA.Mods.YR.Traits`.

- `MissionState`: the mission apart from the world. `Now`, `Random`, `Locals`, `Globals`, `Countdown`, `Tag(id)`,
  `Trigger(id)` (null where the difficulty lacks it), `Raise(tag, moment)`, `RaiseAt(cells, moment)` with the tags on
  those cells, `RaiseWithAll(moment)`, `Tick()`; `Sprung`, an event raised before a trigger's actions run; `End()`,
  `IsOver`.
- `MissionGoals`: `End(isWon)`. `MissionGoalBook` is its logic apart from the world: `Note(trigger)`, `Win()`,
  `FirstOpen`.
- `MissionMoment`, a read-only structure: `Occurrence`, `Carrier` (the actor, or null for a cell), `Source` (who did it,
  or null), and what each of them was then: `SourceOwner`, `CarrierOwner`, `CarrierHP`, `CarrierMaxHP`,
  `WasInfiltrated`. The tick's look is `Occurrence.None`.
- `MissionEvent`: `ListensTo`, `IsCondition` (a variable check), `StartClock(state)`, `IsMet(trigger, in moment)`.
- `MissionAction`: `Run(trigger)`.
- `MissionTrigger`: `Info`, `Tag`, `State`, `Mission` (the trait), `Enable()`, `Disable()`, `Destroy()`, `Run()`.
- `MissionTag`: `Info`, its triggers, its carriers; `Attach(actor)`, `Detach(actor)`, `Force(trigger)`.
- `MissionTriggers`: `State`, `Census`, `Human` (the player's house), `House(name)`, `Means(name, player)`,
  `Waypoint(number)`; the traits beside it, `Teams`, `Houses`, `Goals`, `View` and `Sounds`, for the actions.
- `MissionView`: `JumpTo(cell)`, `GlideTo(cell, speed)`, `LockInput()`, `UnlockInput()`, `BlackOutRadar(ticks)`,
  `CountdownText`. `CameraGlide` is a move of the camera apart from the world: `Tick()`, `PositionAfter(part)`,
  `IsOver`. `ChronoScreen`: `Play(ticks)`.
- `MissionSounds`: `Say(speech)`, `Play(sound)`, `PlayAt(sound, cell)`, `StopAt(cell)`. `SpeechQueue` is the order of the
  speeches apart from the world: `Add(speech)`, `Next()`.
- `MissionHouses`: `Of(player)`, `BaseCenter(player)` (null without a base), `Enemy(player)` (null without one).
- `MissionHouse`, what `Of` gives: `Player`, `Info`, and what the triggers change: `Produces`, `MakesTeams`,
  `BaseCenter`, `PreferredTarget`.
- `MissionStep`: `Begin(team)`, `IsDone(team)`, `OnJoined(team, member)`, `OnAttacked(team, member, attacker)`.
  `MemberStep` gives each member a part, in `Act(team, member)`, and is done once nobody is at one any more.
- `MissionTeam`: `Info`, `Owner`, `State`, `Teams` (the trait), `Members`, `Lacking`, `JumpTo(line)`, `Succeed()`,
  `End()`.
- `MissionTeams`: `Create(type, owner)`, `Reinforce(type, owner, cell)`, `Destroy(type)`, `Teams`, `IsNear(actor,
  cell)`.
- `MissionActor`: `Tag`, `Carry(tag)`, `Team`, `CanJoin(team)`, `Join(team, type)`, `LeaveTeam()`.
- `MissionPosture`: `Take(posture)`, `TakeDefault()`.
- `ClickOrders.Give(actor, target)`: the order that a player's click would give.
- `MissionUnit`, an actor's init in the map: its first `Posture`, its `Group` and whether it `IsRecruited`.
- For scripts, a global `Mission`: `OnSprung(trigger, func)`, `Force(trigger)`, `Enable`, `Disable`, `Local(n)`,
  `SetLocal(n, value)`, `Waypoint(n)`.

## From the dump to `triggers.yaml`

`mission_data.py --side SIDE DUMP OUTPUT` turns a mission's `triggers.json` (`mission-triggers.md`) into the rules that
the traits load, with the sounds and the speeches that it names from the player's own lists, which `make import`
extracts. Everything stands in the dump's order, in which tags and AI triggers are looked at, and a thing's fields in
the order of the table below. The classes refuse a key that they don't know, so a misspelled one fails the lint. A whole
file, made up:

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
				IsPlayed: true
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
the field of a value, whose name is its kind, such as `Seconds`. `ai` is written `AI`.

**Values.** An event, action or step has a field for each of its values, whatever they are. A list is joined by commas,
each with a blank after it; a cell's two numbers are joined by a comma alone. These don't follow the rule above, in
their names or in what they hold:

| Kind | Field | Holds |
| --- | --- | --- |
| `house` | `House` | the house of the map that has this country, by its name; `Anyone` for `anyone` |
| `building`, `unit`, `infantry`, `aircraft`, `type` | `Type` | the type in lower case, as our rules name it; a number as it is |
| `local`, `global` | `Variable` | the number |
| `superweapon` | `Power` | the name as it is |
| `animation` | `Animation` | the name in lower case, as our sequences name it |
| `text` | `Text` | the key of the player's text, `csf_to_fluent.fluent_key` |
| `frames` | `Ticks` | the number |
| `time` | `Tenths` | the number |
| `tech-level` | `Level` | the number |
| `mission` | `Posture` | the word |
| `facing` | `Facing` | the angle: 896 for `north`, and 128 less for each step from there by way of `east` |
| `cell` | `Cell` | the cell, converted |
| `rectangle` | `Bounds` | the four numbers: left, top, width and height, as a map's `LocalSize` has them |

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
| | `IsPlayed` | whether a person may play it |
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

- a trigger that no tag leads to, one that exists in no difficulty, and one that waits for nothing and does nothing;
- a tag without a trigger, also as the `Tag` of a team;
- an action that names a trigger, tag, team or waypoint which the map doesn't hold or which was left out. A team without
  members counts as one that the map doesn't hold;
- an action that names a sound or a speech which the player's lists don't hold or have no file for;
- an AI trigger that has no team, or whose condition asks who owns a type and names none.

A trigger that waits for something and does nothing stays, since its springing ends the tag and what else that holds. A
step to a waypoint that the map doesn't hold becomes a `JumpToLine` to the line after it, so that the lines keep their
numbers; that is printed too.

Some things are left out without a word, as the original never uses them either: a team that no action and no AI trigger
names, a script that no such team follows, and an AI trigger that is switched off or that no difficulty has.

**Whose.** A trigger's house may be missing from the map. Then it has no `House`: it acts for no one, and a team that it
makes belongs to the house of the team's type. Everything else that names a house must find it.

**An error**, and no file, is: a trigger that waits for nothing but does something; one that two tags lead to, or that
links back to itself; a country of two houses; a team's script, tag or waypoint that the map doesn't hold; a flag or a
habit in neither table; a weight that isn't whole; whatever YAML can't hold. A name loses its `#` and its outer blanks,
and one that is empty then is left out.

**Not played yet.** Without more, the tool writes every event, action and step under its name, and the rules don't load
while no class plays one. With `--allow-missing` it looks up in our sources which classes there are and writes any other
as `NotPlayed`, with the class's name as its `Name`; the player prints each the first time it comes up. That list is the
mission's remaining work.

## The lint

`CheckMissionTriggers` runs with the other checks of a map, for each whose world has `MissionTriggers`. An error is

- a name that the mission doesn't have, in any field marked `[MissionReference]`: a house, trigger, tag, team, script,
  waypoint, type, animation, sound, speech, text, superweapon, crate or difficulty;
- a tag on a cell that the map doesn't have, or on an actor without `MissionActor`; a trigger of two tags;
- a waypoint that lies elsewhere than the map's own, since two importers convert it;
- a team without a waypoint that arrives at its own, and a jump to a line that the script doesn't have;
- a blast without a `BlastWeapon`, the chronosphere's screen without `ChronoScreen`, and an AI trigger for a side that
  `Sides` doesn't name;
- whatever is `NotPlayed`.

What can't come about but stops nothing is a warning: a tag on a cell in the map's border, and one that waits for a
bridge to fall where none can.

## Importing a map

`--import-mission MAP OUTPUT` is a subclass of the engine's importer for Tiberian Sun and Red Alert 2 maps, with a
`Run` of its own, since the engine's isn't virtual and makes skirmish players. Beyond the engine's it

- gives every object its owner, and every house a player;
- names every object after its key in the map: `Waypoint7`, `Structure12`, `Unit3`, `Infantry40`, `Aircraft1`;
- reads `[Aircraft]`;
- lists every type the rules don't have and stops, unless told to leave them out;
- converts cells with the same formula as `mission_data.py`, which a check compares waypoint by waypoint.

The tables that say what an overlay is stay upstream's: its `ImportRA2MapCommand` becomes a subclass of the engine's
importer, as its own comment asks, and ours a subclass of that.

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

## Edge cases

| Case | What happens | Checked by |
| --- | --- | --- |
| A carrier dies and something waits for "destroyed" and a variable | the death is remembered only if the variable was already set | unit test |
| A carrier changes hands | it keeps its tag; `Destroyed` doesn't count it | test map |
| A carrier dies in the tick in which it is hit | the events are met by what it was as it was hit | unit test |
| A trigger destroys the tag it belongs to | its actions run to the end | unit test |
| A trigger forces itself, or two force each other | the second spring is left out | unit test |
| A trigger or an action names something the mission hasn't got | the import leaves it out and says so; `CheckMissionTriggers`, a lint, refuses a name that nothing has | unit test |
| A team's last member dies while a step begins | the team is gone in the same tick | unit test, test map |
| A member dies, is captured or is mind-controlled on the way | the team goes on without it | test map |
| A member turns into something else | that takes its place, with its tag | test map |
| A member is ordered elsewhere, or its way is cut short | it counts as through with its part | test map |
| A member rides in another as a step begins | it goes where that goes, and the step doesn't wait for it | test map |
| A member's transport dies with it aboard | it dies too, as everywhere | test map |
| A team's target changes hands or dies | the step looks for another, or is done | test map |
| A script jumps in circles without a step that takes time | one step a tick | unit test |
| Two teams ask for the same unit | the one with the higher priority gets it, if the other's type lets it go | test map |
| An action breaks up a team in the tick that brought it in | its members arrive all the same, in no team | test map |
| The house of a team is defeated | its teams play on | — |
| A waypoint lies outside the map | its units arrive on the nearest cell inside | test map |
| The mission ends while a trigger runs | the rest of its actions still run; nothing springs after, and the clock and the countdown stand still | unit test |
| The last required goal is reached before the win | it stays open until the win, or until another is given | unit test |
| A trigger wins a mission that the player has just given up, or that is lost | nothing: a mission ends once | test map |
| A saved game is loaded | the same triggers have sprung at the same tick | test map |
| The input is locked while the player draws a frame, holds a key or has an order's cursor | the frame may finish; the key counts as let go of; the cursor is put away | by hand |
| The mission ends with the input locked | the player has it back | by hand |
| The camera is sent on while it still glides | it goes on from where it is | by hand |

## Tests

The logic that asks the engine for nothing (the order of events, what is remembered, repeats, clocks, the countdown, the
goals, the choice of an AI trigger, a script's lines) has unit tests on made-up missions. Three test maps with made-up
data play the rest, `mission-triggers`, `mission-teams` and `mission-houses`, each with breaks that its
cases must catch. Then every mission is played to a win and to a loss.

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
