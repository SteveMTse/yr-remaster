#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of
 * the License, or (at your option) any later version. For more
 * information, see COPYING.
 */
#endregion

using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckMissionTriggersTest
	{
		const string Triggers = @"
Crates:
	Money: crate
Waypoints:
	4: 10,12
	5: 20,14
	6: 30,16
Tags:
	T1:
		Cells: 10,12
		Actors: Unit0
		Triggers:
			A:
				House: Blue
				Events:
					0: EnteredBy
						House: Red
				Actions:
					0: EnableTrigger
						Trigger: A
";

		const string Teams = @"
StrayDistance: 2c0
Plane: plane
Scripts:
	S:
		Steps:
			0: MoveTo
				Waypoint: 4
			1: JumpToLine
				Line: 1
Types:
	G:
		House: Gold
		Members: tank, tank
		Script: S
		Waypoint: 5
		TransportWaypoint: 6
		Tag: T1
";

		const string Houses = @"
Superweapons:
	Storm: StormPowerInfoOrder
FiredSuperweapons: Storm
Sides:
	Soviet: Reds
Houses:
	Red:
		Base:
			0: plant
				Cell: 3,4
AITriggers:
	W:
		House: Grey
		Teams: G
		Condition: EnemyOwns
		Type: plant
		Side: Soviet
";

		const string Goals = @"
Goals:
	Win:
		Text: goal-win
	Help:
		Text: goal-help
		IsRequired: false
		GivenBy: A
		ReachedBy: A
";

		const string Sounds = @"
Sounds:
	Bell:
		Files: bell.wav
Speeches:
	Hello: hello.wav
";

		static readonly MissionMap Map = MapOf(false, "Blue", "Red", "Gold", "Grey");

		/// <summary>A map of 100 by 100 cells with a border around it, up to its cell 199,199.</summary>
		static MissionMap MapOf(bool hasChronoScreen, params string[] players)
		{
			return MapOf(hasChronoScreen, null, players);
		}

		static MissionMap MapOf(bool hasChronoScreen, int? homeWaypoint, params string[] players)
		{
			return new MissionMap
			{
				Players = players,
				Actors = new Dictionary<string, (string Type, CPos Cell)>
				{
					{ "Unit0", ("tank", new CPos(10, 12)) },
					{ "Tree0", ("tree", new CPos(11, 12)) },
					{ "Lamp0", ("lamp", new CPos(13, 12)) },
					{ "Waypoint4", ("waypoint", new CPos(10, 12)) }
				},
				HasCell = cell => cell.X < 200 && cell.Y < 200,
				Contains = cell => cell.X < 100 && cell.Y < 100,
				HasBridge = cell => cell == new CPos(10, 12),
				ForcesOf = type => type switch
				{
					"tank" => MissionForces.Vehicles,
					"soldier" => MissionForces.Infantry,
					"plant" => MissionForces.Buildings,
					"lamp" => MissionForces.None,
					_ => null
				},
				IsStructure = type => type is "plant" or "wall" or "tree",
				HasType = type => type is "tank" or "soldier" or "plant" or "tree" or "lamp" or "wall",
				CanJump = type => type == "soldier",
				HasText = key => key == "goal-win" || key == "goal-help",
				HasAnimation = name => name == "boom",
				HasMusic = name => name == "Quiet",
				Difficulties = new[] { "easy", "hard" },
				TechLevels = new[] { "tank" },
				HasChronoScreen = hasChronoScreen,
				Area = new Rectangle(0, 0, 200, 200),
				HomeWaypoint = homeWaypoint
			};
		}

		/// <summary>What the lint says of a mission: each error, and each warning with a word before it.</summary>
		static string[] Errors(MissionMap map, string triggers, string teams, string houses, string goals)
		{
			var said = new List<string>();
			CheckMissionTriggers.Check(said.Add, warning => said.Add("Warning: " + warning), map,
				Load<MissionTriggersInfo>(triggers), Load<MissionTeamsInfo>(teams), Load<MissionHousesInfo>(houses),
				Load<MissionGoalsInfo>(goals), Load<MissionSoundsInfo>(Sounds));
			return said.ToArray();
		}

		/// <summary>What it says once the one place in the mission's data that holds <paramref name="old"/> is changed.</summary>
		static string[] ErrorsWith(string old, string changed)
		{
			var texts = new[] { Triggers, Teams, Houses, Goals };
			Assert.That(texts.Sum(text => text.Split(old).Length - 1), Is.EqualTo(1));

			var changedTexts = texts.Select(text => text.Replace(old, changed)).ToArray();
			return Errors(Map, changedTexts[0], changedTexts[1], changedTexts[2], changedTexts[3]);
		}

		[Test]
		public void NothingIsSaidOfAMissionThatHasWhatItNames()
		{
			Assert.That(Errors(Map, Triggers, Teams, Houses, Goals), Is.Empty);
		}

		[Test]
		public void TheViewStartsAtAWaypointOfTheMission()
		{
			static string[] At(int waypoint) => Errors(
				MapOf(false, waypoint, "Blue", "Red", "Gold", "Grey"), Triggers, Teams, Houses, Goals);

			Assert.That(At(4), Is.Empty);
			Assert.That(At(9), Is.EqualTo(new[] { "The view starts at waypoint 9, which the mission doesn't have." }));
		}

		[TestCase("Cells: 10,12", "Cells: 10,12, 250,3", "Tag T1 is carried by the cell 250,3, which lies outside the map.")]
		[TestCase("Cells: 10,12", "Cells: 10,12, 150,3",
			"Warning: Tag T1 is carried by the cell 150,3, which lies in the map's border.")]
		[TestCase("Actors: Unit0", "Actors: Unit0, Unit7", "Tag T1 is carried by the actor Unit7, which the map doesn't have.")]
		[TestCase("Actors: Unit0", "Actors: Unit0, Tree0",
			"Tag T1 is carried by the actor Tree0, a tree, which has no MissionActor.")]
		[TestCase("4: 10,12", "4: 11,12", "Waypoint 4 lies at 11,12, but the map's actor Waypoint4 stands at 10,12.")]
		[TestCase("Red:", "Green:", "The house Green isn't a player of the map.")]
		public void WhatTheMapDoesNotHaveIsReported(string old, string changed, string error)
		{
			Assert.That(ErrorsWith(old, changed), Is.EqualTo(new[] { error }));
		}

		[TestCase("Actors: Unit0", "Actors: Unit0, Lamp0")]
		[TestCase("0: plant", "0: wall")]
		public void WhatNothingCountsMayCarryATagAndAWallMayBePlanned(string old, string changed)
		{
			Assert.That(ErrorsWith(old, changed), Is.Empty);
		}

		[TestCase("House: Blue", "House: Green", "Trigger A names the house Green in House, which the mission doesn't have.")]
		[TestCase("House: Red", "House: Green",
			"Trigger A's event 0, EnteredBy, names the house Green in House, which the mission doesn't have.")]
		[TestCase("Trigger: A", "Trigger: B",
			"Trigger A's action 0, EnableTrigger, names the trigger B in Trigger, which the mission doesn't have.")]
		[TestCase("Waypoint: 4", "Waypoint: 9",
			"Script S's step 0, MoveTo, names the waypoint 9 in Waypoint, which the mission doesn't have.")]
		[TestCase("House: Gold", "House: Green", "Team G names the house Green in House, which the mission doesn't have.")]
		[TestCase("Script: S", "Script: X", "Team G names the script X in Script, which the mission doesn't have.")]
		[TestCase("Waypoint: 5", "Waypoint: 9", "Team G names the waypoint 9 in Waypoint, which the mission doesn't have.")]
		[TestCase("Waypoint: 6", "Waypoint: 9",
			"Team G names the waypoint 9 in TransportWaypoint, which the mission doesn't have.")]
		[TestCase("Tag: T1", "Tag: T9", "Team G names the tag T9 in Tag, which the mission doesn't have.")]
		[TestCase("tank, tank", "tank, ghost", "Team G names the unit ghost in Members, which the mission doesn't have.")]
		[TestCase("tank, tank", "plant, plant", "Warning: Team G is never full, since no house builds its member plant.")]
		[TestCase("FiredSuperweapons: Storm", "FiredSuperweapons: Storm, Quake",
			"MissionHouses names the superweapon Quake in FiredSuperweapons, which the mission doesn't have.")]
		[TestCase("0: plant", "0: tank",
			"House Red's planned building 0 names the structure tank in Type, which the mission doesn't have.")]
		[TestCase("0: plant", "0: ghost",
			"House Red's planned building 0 names the structure ghost in Type, which the mission doesn't have.")]
		[TestCase("Type: plant", "Type: tree", "AI trigger W names the actor tree in Type, which the mission doesn't have.")]
		[TestCase("Type: plant", "Type: lamp", "AI trigger W names the actor lamp in Type, which the mission doesn't have.")]
		[TestCase("Type: plant", "Type: Plant", "AI trigger W names the actor Plant in Type, which the mission doesn't have.")]
		[TestCase("House: Grey", "House: Green", "AI trigger W names the house Green in House, which the mission doesn't have.")]
		[TestCase("Teams: G", "Teams: G, X", "AI trigger W names the team X in Teams, which the mission doesn't have.")]
		[TestCase("Text: goal-win", "Text: goal-x", "Goal Win names the text goal-x in Text, which the mission doesn't have.")]
		[TestCase("House: Blue", "Difficulties: easy, normal",
			"Trigger A names the difficulty normal in Difficulties, which the mission doesn't have.")]
		[TestCase("House: Grey", "Difficulties: hard, normal",
			"AI trigger W names the difficulty normal in Difficulties, which the mission doesn't have.")]
		[TestCase("GivenBy: A", "GivenBy: A, B", "Goal Help names the trigger B in GivenBy, which the mission doesn't have.")]
		[TestCase("ReachedBy: A", "ReachedBy: B",
			"Goal Help names the trigger B in ReachedBy, which the mission doesn't have.")]
		public void APartThatTheMissionDoesNotHaveIsReported(string old, string changed, string error)
		{
			Assert.That(ErrorsWith(old, changed), Is.EqualTo(new[] { error }));
		}

		[TestCase("SetSuperweaponCharge", "Power: Storm", "Power: Quake", "Percent: 5", "superweapon Quake in Power")]
		[TestCase("CreateCrate", "Crate: Money", "Crate: Gold", "Waypoint: 4", "crate Gold in Crate")]
		[TestCase("PlaySoundAt", "Sound: Bell", "Sound: Gong", "Waypoint: 4", "sound Gong in Sound")]
		[TestCase("PlayMusic", "Music: Quiet", "Music: Loud", null, "music Loud in Music")]
		[TestCase("PlaySpeech", "Speech: Hello", "Speech: Bye", null, "speech Bye in Speech")]
		[TestCase("CreateBuilding", "Type: plant", "Type: tank", "Waypoint: 4", "building tank in Type")]
		[TestCase("FlashBuildings", "Type: plant", "Type: tank", "Ticks: 5", "building tank in Type")]
		[TestCase("FlashCameo", "Type: tank", "Type: tree", "Ticks: 5", "actor tree in Type")]
		[TestCase("SetTechLevelOf", "Type: tank", "Type: plant", "Level: 5", "techlevel plant in Type")]
		[TestCase("PlayAnimation", "Animation: boom", "Animation: Boom", "Waypoint: 4", "animation Boom in Animation")]
		public void WhatAnActionNamesMustBeThere(string action, string known, string unknown, string more, string named)
		{
			const string Place = "EnableTrigger\n\t\t\t\t\t\tTrigger: A";
			string With(string name) => action + "\n\t\t\t\t\t\t" + name + (more == null ? "" : "\n\t\t\t\t\t\t" + more);

			Assert.That(ErrorsWith(Place, With(known)), Is.Empty);
			Assert.That(ErrorsWith(Place, With(unknown)), Is.EqualTo(new[]
			{
				$"Trigger A's action 0, {action}, names the {named}, which the mission doesn't have."
			}));
		}

		[TestCase("Damage100", "a BlastWeapon")]
		[TestCase("Explosion", "an ExplosionWeapon")]
		public void ABlastNeedsItsWeapon(string action, string weapon)
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", $"{action}\n\t\t\t\t\t\tWaypoint: 4");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals),
				Is.EqualTo(new[] { $"Trigger A's action 0, {action}, needs {weapon} in MissionTriggers." }));
			Assert.That(Errors(Map, weapon.Split(' ')[1] + ": Blast" + triggers, Teams, Houses, Goals), Is.Empty);
		}

		[TestCase("LightningStorm")]
		[TestCase("StartStorm")]
		[TestCase("LightningStrike")]
		public void AStormNeedsAStormDevice(string action)
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A",
				action + (action == "StartStorm" ? "\n\t\t\t\t\t\tTicks: 30" : "\n\t\t\t\t\t\tWaypoint: 4"));
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals),
				Is.EqualTo(new[] { $"Trigger A's action 0, {action}, needs a StormDevice in MissionTriggers." }));
			Assert.That(Errors(Map, "StormDevice: gaweat" + triggers, Teams, Houses, Goals), Is.Empty);
		}

		[Test]
		public void ATurnOffNeedsTheConditionOfABuildingWithoutPower()
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "TurnOffBuilding");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals),
				Is.EqualTo(new[] { "Trigger A's action 0, TurnOffBuilding, needs an UnpoweredCondition in MissionTriggers." }));
			Assert.That(Errors(Map, "UnpoweredCondition: lowpower" + triggers, Teams, Houses, Goals), Is.Empty);
		}

		[Test]
		public void ATeamThatATriggerMakesHasOnlyMembersThatAMissionKnows()
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "CreateTeam\n\t\t\t\t\t\tTeam: G");
			Assert.That(Errors(Map, triggers, Teams.Replace("tank, tank", "tank, plant"), Houses, Goals),
				Is.EqualTo(new[] { "Team G names the unit plant in Members, which the mission doesn't have." }));
		}

		[Test]
		public void ATeamThatATriggerOnlyBreaksUpMayAskForWhatNoHouseBuilds()
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "DestroyTeam\n\t\t\t\t\t\tTeam: G");
			Assert.That(Errors(Map, triggers, Teams.Replace("tank, tank", "tank, plant"), Houses, Goals),
				Is.EqualTo(new[] { "Warning: Team G is never full, since no house builds its member plant." }));
		}

		[Test]
		public void AChronoScreenNeedsTheWorldsTrait()
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "ChronoScreen\n\t\t\t\t\t\tTicks: 4");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals),
				Is.EqualTo(new[] { "Trigger A's action 0, ChronoScreen, needs the world to have ChronoScreen." }));
			Assert.That(Errors(MapOf(true, "Blue", "Red", "Gold", "Grey"), triggers, Teams, Houses, Goals), Is.Empty);
		}

		[TestCase("0, 0, 200, 200", null)]
		[TestCase("10, 20, 2, 1", null)]
		[TestCase("10, 20, 1, 30", "10,20,1,30")]
		[TestCase("10, 20, 30, 0", "10,20,30,0")]
		[TestCase("190, 20, 11, 30", "190,20,11,30")]
		public void AViewIsAPartOfTheMapThatCanBeSeen(string bounds, string refused)
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", $"ResizeView\n\t\t\t\t\t\tBounds: {bounds}");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals), Is.EqualTo(refused == null
				? Array.Empty<string>()
				: new[] { $"Trigger A's action 0, ResizeView, shows {refused}, which is no part of the map." }));
		}

		[Test]
		public void ATagThatWaitsForABridgeToFallNeedsOneThatCan()
		{
			var triggers = Triggers.Replace("EnteredBy\n\t\t\t\t\t\tHouse: Red", "BridgeDestroyed");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals), Is.Empty);
			Assert.That(Errors(Map, triggers.Replace("Cells: 10,12", "Cells: 10,13"), Teams, Houses, Goals),
				Is.EqualTo(new[] { "Warning: Tag T1 waits for a bridge to fall, and over its cells lies none that can." }));
		}

		[TestCase("soldier, soldier", null)]
		[TestCase("soldier, tank, tank", "Warning: Team G arrives by plane, from which its member tank can't jump.")]
		public void WhoCannotJumpArrivesByNoPlane(string members, string warning)
		{
			var expected = warning != null ? new[] { warning } : Array.Empty<string>();
			Assert.That(ErrorsWith("Members: tank, tank", $"Members: {members}\n\t\tArrivesByPlane: true"), Is.EqualTo(expected));
			Assert.That(ErrorsWith("Members: tank, tank", $"Members: {members}"), Is.Empty);
		}

		[TestCase("BuildingExists", "plant", "tank", "building tank")]
		[TestCase("BuildingExists", "plant", "ghost", "building ghost")]
		[TestCase("BuildingGone", "plant", "tank", "building tank")]
		[TestCase("BuildingBuilt", "plant", "tank", "building tank")]
		[TestCase("UnitBuilt", "tank", "plant", "unit plant")]
		[TestCase("InfantryTrained", "soldier", "tree", "unit tree")]
		[TestCase("AircraftBuilt", "tank", "plant", "unit plant")]
		[TestCase("TypeExists", "tank", "tree", "actor tree")]
		[TestCase("TypeGone", "plant", "tree", "actor tree")]
		public void WhatAnEventNamesMustBeThere(string name, string known, string unknown, string named)
		{
			const string Place = "EnteredBy\n\t\t\t\t\t\tHouse: Red";
			string With(string type) => $"{name}\n\t\t\t\t\t\tType: {type}";

			Assert.That(ErrorsWith(Place, With(known)), Is.Empty);
			Assert.That(ErrorsWith(Place, With(unknown)), Is.EqualTo(new[]
			{
				$"Trigger A's event 0, {name}, names the {named} in Type, which the mission doesn't have."
			}));
		}

		[TestCase("AttackBuilding", "tank", "Which: Nearest")]
		[TestCase("MoveToOwnBuilding", "tank", "Which: Nearest")]
		public void WhatAStepNamesMustBeThere(string step, string unknown, string more)
		{
			const string Place = "MoveTo\n\t\t\t\tWaypoint: 4";
			string With(string type) => $"{step}\n\t\t\t\tType: {type}\n\t\t\t\t{more}";

			Assert.That(ErrorsWith(Place, With("plant")), Is.Empty);
			Assert.That(ErrorsWith(Place, With(unknown)), Is.EqualTo(new[]
			{
				$"Script S's step 0, {step}, names the building {unknown} in Type, which the mission doesn't have."
			}));
			Assert.That(ErrorsWith(Place, With("ghost")), Is.EqualTo(new[]
			{
				$"Warning: Script S's step 0, {step}, finds nothing, since there is no ghost."
			}));
		}

		[Test]
		public void ASideOfTheAITriggersNeedsOneOfTheFactions()
		{
			Assert.That(ErrorsWith("Side: Soviet", "Side: Yuri"),
				Is.EqualTo(new[] { "AI trigger W is for the side Yuri, which Sides doesn't name." }));
			Assert.That(ErrorsWith("Side: Soviet", "Side: Any"), Is.Empty);
		}

		[Test]
		public void ATeamThatComesToItsOwnWaypointNeedsOne()
		{
			var triggers = Triggers.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "Reinforce\n\t\t\t\t\t\tTeam: G");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals), Is.Empty);

			var teams = Teams.Replace("\t\tWaypoint: 5\n", "");
			Assert.That(Errors(Map, triggers, teams, Houses, Goals),
				Is.EqualTo(new[] { "Trigger A's action 0, Reinforce, brings in the team G, which has no waypoint." }));
			Assert.That(Errors(Map, Triggers, teams, Houses, Goals), Is.Empty);
		}

		[TestCase("CreateTeam", "", true)]
		[TestCase("CreateTeam", "\t\t\t\tHouse: Blue\n", false)]
		[TestCase("ReinforceAt\n\t\t\t\t\t\tWaypoint: 4", "", true)]
		[TestCase("ReinforceAt\n\t\t\t\t\t\tWaypoint: 4", "\t\t\t\tHouse: Blue\n", false)]
		[TestCase("Reinforce", "", true)]
		[TestCase("Reinforce", "\t\t\t\tHouse: Blue\n", false)]
		[TestCase("DestroyTeam", "", false)]
		public void ATeamIsMadeForTheHouseOfItsTypeOrOfTheTrigger(string action, string house, bool isWrong)
		{
			var triggers = Triggers.Replace("\t\t\t\tHouse: Blue\n", house)
				.Replace("EnableTrigger\n\t\t\t\t\t\tTrigger: A", action + "\n\t\t\t\t\t\tTeam: G");
			Assert.That(Errors(Map, triggers, Teams, Houses, Goals), Is.Empty);
			Assert.That(Errors(Map, triggers, Teams.Replace("\t\tHouse: Gold\n", ""), Houses, Goals), Is.EqualTo(isWrong
				? new[] { "Trigger A's action 0 makes the team G, and neither of them has a house." }
				: Array.Empty<string>()));
		}

		[TestCase("\t\t\t\tHouse: Blue\n", "")]
		[TestCase("\t\tScript: S\n", "")]
		[TestCase("\t\tTransportWaypoint: 6\n", "")]
		public void AFieldMayNameNothing(string old, string changed)
		{
			Assert.That(ErrorsWith(old, changed), Is.Empty);
		}

		[Test]
		public void AnyHouseMayBringAnEventAbout()
		{
			Assert.That(ErrorsWith("House: Red", "House: Anyone"), Is.Empty);
		}

		[TestCase("House: Blue", "Trigger A names the house Anyone in House, which the mission doesn't have.")]
		[TestCase("House: Gold", "Team G names the house Anyone in House, which the mission doesn't have.")]
		public void ATriggerOrATeamIsOfOneHouse(string old, string error)
		{
			Assert.That(ErrorsWith(old, "House: Anyone"), Is.EqualTo(new[] { error }));
		}

		[Test]
		public void ATriggerBelongsToOneTag()
		{
			const string AgainInAnotherTag = "Trigger: A\n\tT2:\n\t\tTriggers:\n\t\t\tA:\n\t\t\t\tEvents:\n\t\t\t\tActions:";
			Assert.That(ErrorsWith("Trigger: A", AgainInAnotherTag),
				Is.EqualTo(new[] { "Trigger A belongs to two tags, T1 and T2." }));
		}

		[TestCase(0)]
		[TestCase(4)]
		public void AJumpOutOfTheScriptIsReported(int line)
		{
			Assert.That(ErrorsWith("Line: 1", $"Line: {line}"),
				Is.EqualTo(new[] { $"Script S's step 1, JumpToLine, goes to line {line}, where 1 to 3 are possible." }));
		}

		[Test]
		public void AJumpToTheLineAfterTheLastEndsTheScript()
		{
			Assert.That(ErrorsWith("Line: 1", "Line: 3"), Is.Empty);
		}

		[TestCase("EnteredBy\n\t\t\t\t\t\tHouse: Red", "NotPlayed\n\t\t\t\t\t\tName: Something",
			"Trigger A's event 0 stands for Something, which nothing plays yet.")]
		[TestCase("EnableTrigger\n\t\t\t\t\t\tTrigger: A", "NotPlayed\n\t\t\t\t\t\tName: Something",
			"Trigger A's action 0 stands for Something, which nothing plays yet.")]
		[TestCase("MoveTo\n\t\t\t\tWaypoint: 4", "NotPlayed\n\t\t\t\tName: Something",
			"Script S's step 0 stands for Something, which nothing plays yet.")]
		public void WhatNothingPlaysYetIsReported(string old, string changed, string error)
		{
			Assert.That(ErrorsWith(old, changed), Is.EqualTo(new[] { error }));
		}

		[Test]
		public void ErrorsComeInTheOrderOfTheRules()
		{
			var goals = Goals.Replace("goal-win", "goal-x");
			Assert.That(Errors(MapOf(false, "Blue", "Gold"), Triggers, Teams, Houses, goals), Is.EqualTo(new[]
			{
				"Trigger A's event 0, EnteredBy, names the house Red in House, which the mission doesn't have.",
				"The house Red isn't a player of the map.",
				"AI trigger W names the house Grey in House, which the mission doesn't have.",
				"Goal Win names the text goal-x in Text, which the mission doesn't have."
			}));
		}
	}
}
