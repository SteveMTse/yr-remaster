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
using System.Runtime.CompilerServices;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionTeamTest
	{
		// Writes down whenever the team has it do something, and whether its members would obey it or a person then.
		sealed class Obeyed : MissionStep
		{
			public readonly List<string> Log = new();

			public override void Begin(MissionTeam team) { Log.Add($"begin {team.IsCommanding}"); }

			public override bool IsDone(MissionTeam team)
			{
				Log.Add($"look {team.IsCommanding}");
				return false;
			}

			public override void OnJoined(MissionTeam team, Actor member) { Log.Add($"joined {team.IsCommanding}"); }

			public override void OnAttacked(MissionTeam team, Actor member, Actor attacker) { Log.Add($"hit {team.IsCommanding}"); }
		}

		// Writes down what it is told, and is done when the test says so. The teams' copies share the list.
		sealed class Told : MissionStep
		{
			public readonly List<string> Log = new();
			public readonly HashSet<MissionTeam> Finished = new();

			public override void Begin(MissionTeam team) { Log.Add("begin"); }
			public override bool IsDone(MissionTeam team) { return Finished.Contains(team); }
			public override void OnJoined(MissionTeam team, Actor member) { Log.Add($"joined {member.ActorID}"); }

			public override void OnAttacked(MissionTeam team, Actor member, Actor attacker)
			{
				Log.Add($"{member.ActorID} hit by {attacker.ActorID}");
			}
		}

		// Hands its team to a script. The teams' copies share the list.
		sealed class HandsOver : MissionStep
		{
			public readonly List<string> Log = new();
			public MissionScriptInfo Script;

			public override void Begin(MissionTeam team)
			{
				Log.Add("begin");
				team.Follow(Script);
			}
		}

		static readonly Actor First = MissionRules.Carrier(1);
		static readonly Actor Second = MissionRules.Carrier(2);
		static readonly Actor Third = MissionRules.Carrier(3);

		MissionState mission;

		[SetUp]
		public void SetUp()
		{
			mission = MissionRules.Play();
		}

		MissionTeam Team(string steps, string members = "e1, dog", string flag = null)
		{
			return Team(MissionRules.Script(steps), members, flag);
		}

		MissionTeam Team(MissionScriptInfo script, string members = "e1, dog", string flag = null)
		{
			return new MissionTeam(MissionRules.TeamType(members, flag), script, mission, null, null);
		}

		static MissionTeam Started(MissionTeam team)
		{
			team.Join(First, "e1");
			team.Join(Second, "dog");
			team.Tick();
			return team;
		}

		void Tick(MissionTeam team, int ticks)
		{
			for (var i = 0; i < ticks; i++)
			{
				mission.Tick();
				team.Tick();
			}
		}

		[Test]
		public void ItStartsOnceItIsFull()
		{
			var team = Team("SetLocal Variable=1");
			team.Join(First, "e1");
			team.Tick();
			Assert.That(team.HasStarted, Is.False);
			Assert.That(team.Lacking, Is.EqualTo(new[] { "dog" }));
			Assert.That(mission.Locals[1], Is.False);

			team.Join(Second, "dog");
			team.Tick();
			Assert.That(team.HasStarted, Is.True);
			Assert.That(team.Lacking, Is.Empty);
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ItLacksAsManyOfATypeAsItsTypeAsksFor()
		{
			var team = Team("SetLocal Variable=1", "e1, e1, dog");
			team.Join(First, "e1");
			Assert.That(team.Lacking, Is.EquivalentTo(new[] { "e1", "dog" }));
		}

		[Test]
		public void ItGoesOnWithWhomItHasWhenItIsStarted()
		{
			var team = Team("SetLocal Variable=1");
			team.Join(First, "e1");
			team.Start();
			team.Tick();
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(team.IsOver, Is.False);
		}

		[Test]
		public void ATeamThatIsBroughtInWaitsUntilItHasCome()
		{
			var script = MissionRules.Script("SetLocal Variable=1");
			var team = new MissionTeam(MissionRules.TeamType("e1"), script, mission, null, null, startsWhenFull: false);
			team.Join(First, "e1");
			Tick(team, 3);
			Assert.That(team.HasStarted, Is.False);
			Assert.That(mission.Locals[1], Is.False);

			team.Start();
			Tick(team, 1);
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ItIsOverAfterItsLastStep()
		{
			var team = Started(Team("SetLocal Variable=1, ClearLocal Variable=1"));
			Assert.That(mission.Locals[1], Is.True);
			Tick(team, 1);
			Assert.That(mission.Locals[1], Is.False);
			Assert.That(team.IsOver, Is.False);
			Tick(team, 1);
			Assert.That(team.IsOver, Is.True);
			Assert.That(team.Members, Is.EqualTo(new[] { First, Second }), "its members are let go by whoever breaks it up");
		}

		[Test]
		public void ItIsOverOnceItIsFullIfItHasNoScript()
		{
			var team = Team((MissionScriptInfo)null);
			team.Join(First, "e1");
			Tick(team, 2);
			Assert.That(team.IsOver, Is.False);
			team.Join(Second, "dog");
			Tick(team, 1);
			Assert.That(team.IsOver, Is.True);
		}

		[Test]
		public void ItTakesOneStepATickWhenItsScriptGoesInCircles()
		{
			var team = Started(Team("SetLocal Variable=1, ClearLocal Variable=1, JumpToLine Line=1"));
			for (var round = 0; round < 3; round++)
			{
				Assert.That(mission.Locals[1], Is.True);
				Tick(team, 1);
				Assert.That(mission.Locals[1], Is.False);
				Tick(team, 2);
			}

			Assert.That(team.IsOver, Is.False);
		}

		[Test]
		public void ItGoesOnWithTheFirstStepOfAnotherScriptAndNotWithItsOwn()
		{
			var handsOver = new HandsOver { Script = MissionRules.Script("SetLocal Variable=2, SetLocal Variable=3") };
			var team = Started(Team(MissionRules.Script(handsOver, MissionRules.Script("SetLocal Variable=1").Steps[0])));
			Assert.That(mission.Locals[2], Is.False);

			Tick(team, 1);
			Assert.That(mission.Locals[2], Is.True);
			Assert.That(mission.Locals[3], Is.False);

			Tick(team, 1);
			Assert.That(mission.Locals[3], Is.True);
			Assert.That(team.IsOver, Is.False);

			Tick(team, 1);
			Assert.That(team.IsOver, Is.True);
			Assert.That(mission.Locals[1], Is.False);
		}

		[Test]
		public void ItTakesOneStepATickWhenAScriptHandsItToItselfInItsLastStep()
		{
			var handsOver = new HandsOver();
			handsOver.Script = MissionRules.Script(handsOver);
			var team = Started(Team(handsOver.Script));
			Assert.That(handsOver.Log, Has.Count.EqualTo(1));

			Tick(team, 3);
			Assert.That(handsOver.Log, Has.Count.EqualTo(4));
			Assert.That(team.IsOver, Is.False);
		}

		[Test]
		public void ItIsOverWhenItsScriptJumpsPastItsEnd()
		{
			var team = Started(Team("JumpToLine Line=4, SetLocal Variable=1"));
			Tick(team, 1);
			Assert.That(team.IsOver, Is.True);
			Assert.That(mission.Locals[1], Is.False);
		}

		[Test]
		public void ItIsNotOverOnceItIsAnotherHouses()
		{
			var house = (Player)RuntimeHelpers.GetUninitializedObject(typeof(Player));
			var team = Team("Guard Tenths=1");
			team.GoOverTo(house);
			Assert.That(team.Owner, Is.SameAs(house));
			Assert.That(team.IsOver, Is.False);
		}

		[Test]
		public void ItGuardsForTheTenthsOfAMinuteThatItsScriptSays()
		{
			var team = Started(Team("Guard Tenths=2, SetLocal Variable=1"));
			Tick(team, 12 * MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Locals[1], Is.False);
			Tick(team, 1);
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void TwoTeamsOfOneTypeKeepTheirOwnTime()
		{
			var script = MissionRules.Script("Guard Tenths=1, RegisterSuccess");
			var early = Started(Team(script));
			Tick(early, 10);

			var late = Started(Team(script));
			for (var i = 10; i < 6 * MissionTime.TicksPerSecond; i++)
			{
				Assert.That(early.HasSucceeded, Is.False);
				mission.Tick();
				early.Tick();
				late.Tick();
			}

			Assert.That(early.HasSucceeded, Is.True);
			Assert.That(late.HasSucceeded, Is.False);
			Tick(late, 10);
			Assert.That(late.HasSucceeded, Is.True);
		}

		[TestCase(null)]
		[TestCase("ReplacesLosses")]
		public void ItIsOverWhenNobodyIsLeft(string flag)
		{
			var team = Started(Team("Guard Tenths=10, SetLocal Variable=1", flag: flag));
			team.Leave(First);
			Tick(team, 1);
			Assert.That(team.IsOver, Is.False);
			team.Leave(Second);
			Tick(team, 1);
			Assert.That(team.IsOver, Is.True);
			Assert.That(mission.Locals[1], Is.False, "there is nobody to take the next step");
		}

		[Test]
		public void ItDoesNothingMoreOnceItIsOver()
		{
			var team = Started(Team("Guard Tenths=0, SetLocal Variable=1"));
			team.End();
			Tick(team, 2);
			Assert.That(mission.Locals[1], Is.False);
		}

		[TestCase(null, false)]
		[TestCase("ReplacesLosses", true)]
		public void ItReplacesWhomItLosesOnTheWayOnlyIfItsTypeSaysSo(string flag, bool replaces)
		{
			var team = Started(Team("Guard Tenths=10", flag: flag));
			team.Leave(Second);
			Assert.That(team.Lacking, Is.EqualTo(replaces ? new[] { "dog" } : Array.Empty<string>()));
		}

		[Test]
		public void ItKeepsTheTagThatItWasMadeWith()
		{
			mission = MissionRules.Play(MissionRules.Tag("t", "Once", MissionRules.Trigger("a", "Destroyed", "Nothing")));
			var type = MissionRules.TeamType("e1", "Tag", "t");
			var first = new MissionTeam(type, null, mission, null, null);
			Assert.That(first.Tag, Is.SameAs(mission.Tags[0]));

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			var second = new MissionTeam(type, null, mission, null, null);
			Assert.That(second.Tag, Is.SameAs(mission.Tags[0]));
			Assert.That(first.Tag, Is.Not.SameAs(second.Tag));
			Assert.That(Team("Guard Tenths=1").Tag, Is.Null);
		}

		[Test]
		public void ItAsksAgainForWhomItLosesBeforeItStarts()
		{
			var team = Team("Guard Tenths=10", "e1, dog, dog");
			team.Join(First, "e1");
			team.Join(Second, "dog");
			team.Leave(First);
			Assert.That(team.Members, Is.EqualTo(new[] { Second }));
			Assert.That(team.Lacking, Is.EquivalentTo(new[] { "dog", "e1" }));
		}

		[Test]
		public void WhoIsNotInItCannotLeaveIt()
		{
			var team = Team("Guard Tenths=10");
			team.Leave(Third);
			Assert.That(team.Lacking, Is.EqualTo(new[] { "e1", "dog" }));
		}

		[Test]
		public void WhatAMemberTurnsIntoTakesItsPlace()
		{
			var team = Started(Team("Guard Tenths=10", flag: "ReplacesLosses"));
			team.Replace(First, Third);
			Assert.That(team.Members, Is.EqualTo(new[] { Third, Second }));
			team.Leave(Third);
			Assert.That(team.Lacking, Is.EqualTo(new[] { "e1" }), "it was taken as that");
		}

		[Test]
		public void WhoJoinsBesideThoseItAsksForIsNeitherMissedNorReplaced()
		{
			var team = Started(Team("Guard Tenths=9", flag: "ReplacesLosses"));
			team.Join(Third, null);
			Assert.That(team.Members, Is.EqualTo(new[] { First, Second, Third }));

			team.Leave(Third);
			Assert.That(team.Members, Is.EqualTo(new[] { First, Second }));
			Assert.That(team.Lacking, Is.Empty);
		}

		[Test]
		public void ItsStepHearsOfWhoJoinsAndOfWhoIsHit()
		{
			var step = new Told();
			var team = Started(Team(MissionRules.Script(step), flag: "ReplacesLosses"));
			team.Leave(Second);
			team.Join(Third, "dog");
			team.OnAttacked(Third, First);
			Assert.That(step.Log, Is.EqualTo(new[] { "begin", "joined 3", "3 hit by 1" }));
		}

		[Test]
		public void AMemberThatIsSetToWorkBeginsItsPartAgain()
		{
			var step = new Told();
			var team = Started(Team(MissionRules.Script(step)));
			team.SetToWork(Second);
			Assert.That(step.Log, Is.EqualTo(new[] { "begin", "joined 2" }));
			Assert.That(team.Members, Is.EqualTo(new[] { First, Second }));
		}

		[Test]
		public void AMemberOfATeamThatIsOverHasNoPartAnyMore()
		{
			var step = new Told();
			var team = Started(Team(MissionRules.Script(step)));
			team.End();
			team.SetToWork(Second);
			Assert.That(step.Log, Is.EqualTo(new[] { "begin" }));
		}

		[Test]
		public void ATypeThatIgnoresAttacksKeepsThemFromItsStep()
		{
			var step = new Told();
			var team = Started(Team(MissionRules.Script(step), flag: "IgnoresAttacks"));
			team.OnAttacked(First, Third);
			Assert.That(step.Log, Is.EqualTo(new[] { "begin" }));
		}

		[Test]
		public void ItCommandsItsMembersOnlyWhileItsStepDoesSomething()
		{
			var step = new Obeyed();
			var team = Started(Team(MissionRules.Script(step), flag: "ReplacesLosses"));
			Assert.That(team.IsCommanding, Is.False);
			Tick(team, 1);
			Assert.That(team.IsCommanding, Is.False);
			team.Leave(Second);
			team.Join(Third, "dog");
			Assert.That(team.IsCommanding, Is.False);
			team.OnAttacked(First, Second);
			Assert.That(team.IsCommanding, Is.False);
			Assert.That(step.Log, Is.EqualTo(new[] { "begin True", "look True", "joined True", "hit True" }));
		}

		[Test]
		public void ItWaitsForItsStepToBeDone()
		{
			var step = new Told();
			var team = Started(Team(MissionRules.Script(step, step)));
			Tick(team, 5);
			Assert.That(step.Log, Has.Count.EqualTo(1));
			step.Finished.Add(team);
			Tick(team, 1);
			Assert.That(step.Log, Has.Count.EqualTo(2));
			Assert.That(team.IsOver, Is.False);
		}

		[Test]
		public void AStepThatNothingPlaysIsRefused()
		{
			var refusal = Assert.Throws<YamlException>(() => MissionRules.Script("SetLocal Variable=1, Dance")).Message;
			Assert.That(refusal, Does.Contain("nothing plays Dance"));
		}

		[Test]
		public void ATypeOfTeamNamesNoPlaceUnlessItHasOne()
		{
			Assert.That(MissionRules.TeamType("e1").Waypoint, Is.Null);
			Assert.That(MissionRules.TeamType("e1", "Waypoint", "0").Waypoint, Is.Zero);
		}
	}
}
