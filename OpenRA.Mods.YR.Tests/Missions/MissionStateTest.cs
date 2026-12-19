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

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionStateTest
	{
		[Test]
		public void WhatHappenedIsLookedAtInItsOrderBeforeHowThingsStand()
		{
			var mission = Play(
				Tag("first", "Always", Trigger("a", "MissionTimeElapsed Seconds=0", "ClearLocal Variable=1")),
				Tag("second", "Always", Trigger("b", "Destroyed", "SetLocal Variable=1")),
				Tag("third", "Always", Trigger("c", "Destroyed, LocalSet Variable=1", "SetLocal Variable=2")));
			mission.Raise(mission.Tag("third"), new MissionMoment(Occurrence.Destroyed));
			mission.Raise(mission.Tag("second"), new MissionMoment(Occurrence.Destroyed));
			mission.Tick();
			Assert.That(mission.Locals[2], Is.False, "the third looked before the second");
			Assert.That(mission.Locals[1], Is.False, "the first looked last");

			mission.Raise(mission.Tag("second"), new MissionMoment(Occurrence.Destroyed));
			mission.Raise(mission.Tag("third"), new MissionMoment(Occurrence.Destroyed));
			mission.Tick();
			Assert.That(mission.Locals[2], Is.True);
		}

		[Test]
		public void SomethingThatConcernsNobodyIsForEveryTagThatListens()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "MissionTimerExpired", "SetLocal Variable=1")),
				Tag("u", "Once", Trigger("b", "MissionTimerExpired", "SetLocal Variable=2")),
				Tag("v", "Once", Trigger("c", "Destroyed", "SetLocal Variable=3")));
			mission.RaiseWithAll(new MissionMoment(Occurrence.CountdownOver));
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(2));
			Assert.That(mission.Locals[3], Is.False);
		}

		[Test]
		public void SomethingThatHappensOnCellsIsForTheTagsThatLieThere()
		{
			var mission = Play(
				Tag("on", "Once", Trigger("a", "BridgeDestroyed", "Nothing")).With("Cells", "3,4, 8,9"),
				Tag("off", "Once", Trigger("b", "BridgeDestroyed", "Nothing")).With("Cells", "3,5"),
				Tag("deaf", "Once", Trigger("c", "EnteredBy House=Anyone", "Nothing")).With("Cells", "8,9"));

			mission.RaiseAt(new[] { new CPos(8, 8), new CPos(8, 9) }, new MissionMoment(Occurrence.BridgeDestroyed));
			mission.Tick();
			Assert.That(mission.Trigger("a").IsGone, Is.True);
			Assert.That(mission.Trigger("b").IsGone, Is.False);
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void WhatATriggerBringsAboutIsLookedAtOnTheNextTick()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "Destroyed", "Nothing")),
				Tag("u", "Once", Trigger("b", "FirstDamaged", "Nothing")));
			mission.Sprung += trigger =>
			{
				if (trigger.Info.Id == "a")
					mission.Raise(mission.Tag("u"), new MissionMoment(Occurrence.Attacked));
			};

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));

			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(2));
		}

		[Test]
		public void TheCountdownRunsOutOnce()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "MissionTimeElapsed Seconds=1", "SetTimer Seconds=2")),
				Tag("u", "Always", Trigger("b", "MissionTimerExpired", "SetLocal Variable=1")));
			mission.Tick(3 * MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Springs, Is.EqualTo(1));

			mission.Tick(10);
			Assert.That(mission.Springs, Is.EqualTo(2));
		}

		[Test]
		public void ATriggerCanStopTheCountdownAndHaveItRunOn()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "MissionTimeElapsed Seconds=1", "SetTimer Seconds=2, StopTimer")),
				Tag("u", "Once", Trigger("b", "MissionTimeElapsed Seconds=9", "StartTimer")),
				Tag("v", "Once", Trigger("c", "MissionTimerExpired", "SetLocal Variable=1")));
			mission.Tick(11 * MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Locals[1], Is.False);

			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ATriggerThatTheDifficultyLeavesOutIsNotThere()
		{
			var info = Info(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "SetLocal Variable=1", Node("Difficulties", "easy, normal")),
					Trigger("b", "Destroyed", "SetLocal Variable=2", Node("Difficulties", "hard")),
					Trigger("c", "Destroyed", "ForceTrigger Trigger=b, SetLocal Variable=3")));

			var normal = Play(info, "normal");
			normal.Raise(Occurrence.Destroyed);
			normal.Tick();
			Assert.That(normal.Trigger("b"), Is.Null);
			Assert.That(new[] { normal.Locals[1], normal.Locals[2], normal.Locals[3] }, Is.EqualTo(new[] { true, false, true }));

			var hard = Play(info, "hard");
			hard.Raise(Occurrence.Destroyed);
			hard.Tick();
			Assert.That(new[] { hard.Locals[1], hard.Locals[2], hard.Locals[3] }, Is.EqualTo(new[] { false, true, true }));
		}

		[Test]
		public void GlobalVariablesAreNotLocalOnes()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "GlobalClear Variable=1", "SetGlobal Variable=1")),
				Tag("u", "Once", Trigger("b", "GlobalSet Variable=1, LocalClear Variable=1", "SetLocal Variable=2")));
			mission.Tick();
			Assert.That(mission.Globals[1], Is.True);
			Assert.That(mission.Locals[1], Is.False);
			Assert.That(mission.Locals[2], Is.True);
		}

		[TestCase("GlobalSet", true)]
		[TestCase("GlobalClear", false)]
		public void AnEventAsksForTheGlobalVariableOfItsNumber(string name, bool isOn)
		{
			var mission = Play(Tag("t", "Once", Trigger("a", $"{name} Variable=1", "Nothing")));
			mission.Globals[1] = !isOn;
			mission.Locals[1] = isOn;
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero);

			mission.Globals[1] = isOn;
			mission.Locals[1] = !isOn;
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void TheVariablesOfItsDataAreOnAtTheStart()
		{
			var info = TraitYaml.Load<Traits.MissionTriggersInfo>(("Locals", "2, 5"), ("Globals", "3"));
			var mission = Play(info);
			Assert.That(new[] { mission.Locals[2], mission.Locals[3], mission.Locals[5] }, Is.EqualTo(new[] { true, false, true }));
			Assert.That(new[] { mission.Globals[2], mission.Globals[3] }, Is.EqualTo(new[] { false, true }));
		}

		[Test]
		public void WhatSpringsIsToldBeforeItsActionsRun()
		{
			var mission = Play(
				Tag("t", "Always", Trigger("a", "Destroyed", "SetLocal Variable=1, ForceTrigger Trigger=b")),
				Tag("u", "Once", Trigger("b", "Never", "SetLocal Variable=2")));

			var told = new List<string>();
			mission.Sprung += trigger => told.Add($"{trigger.Info.Id} {mission.Locals[1]} {mission.Locals[2]}");
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(2);
			Assert.That(told, Is.EqualTo(new[] { "a False False", "b True False" }));
		}

		[Test]
		public void NothingSpringsOnceTheMissionIsOver()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "ForceTrigger Trigger=c, SetLocal Variable=1"),
					Trigger("b", "Destroyed", "SetLocal Variable=2")),
				Tag("u", "Once", Trigger("c", "Never", "SetLocal Variable=3")),
				Tag("v", "Once", Trigger("d", "MissionTimeElapsed Seconds=0", "SetLocal Variable=4")));

			// As an action of the first does that wins or loses the mission.
			mission.Sprung += _ => mission.End();
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(2);
			Assert.That(mission.Springs, Is.EqualTo(1));
			Assert.That(mission.Locals[1], Is.True, "the trigger that ended it ran to its last action");
			Assert.That(new[] { mission.Locals[2], mission.Locals[3], mission.Locals[4] }, Has.None.True);
		}

		[Test]
		public void TimeStandsStillOnceTheMissionIsOver()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "MissionTimeElapsed Seconds=0", "SetTimer Seconds=2")));
			mission.Tick(5);
			var ticksLeft = mission.Countdown.TicksLeft;
			mission.End();
			mission.Tick(5);
			Assert.That(mission.IsOver, Is.True);
			Assert.That(mission.Now, Is.EqualTo(5));
			Assert.That(mission.Countdown.TicksLeft, Is.EqualTo(ticksLeft));
		}
	}
}
