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

using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionTriggerTest
	{
		/// <summary>How something stands that the test changes at will.</summary>
		sealed class SwitchedEvent : MissionEvent
		{
			readonly bool[] isOn;

			public SwitchedEvent(bool[] isOn)
			{
				this.isOn = isOn;
			}

			public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
			{
				return isOn[0];
			}
		}

		[Test]
		public void ItSpringsOnceEveryEventIsMet()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed, TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Locals[1], Is.False);

			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ItsEventsCanBeMetInAnyOrder()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed, TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tick(MissionTime.TicksPerSecond + 5);
			Assert.That(mission.Locals[1], Is.False);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void OneWithoutEventsWaitsToBeForced()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "", "SetLocal Variable=1")));
			mission.Tick(100);
			Assert.That(mission.Locals[1], Is.False);

			mission.Tags[0].Force(mission.Trigger("a"));
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void HowThingsStandHasToHoldAsItSprings()
		{
			var isOn = new[] { true };
			var info = Info(Tag("t", "Once", Trigger("a", "Destroyed, FirstDamaged", "SetLocal Variable=1")));
			SetEvents(info.Tags[0].Triggers[0], new SwitchedEvent(isOn), new DestroyedEvent());

			var mission = Play(info);
			mission.Tick();
			isOn[0] = false;
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero, "it held once, but not now");

			isOn[0] = true;
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void NothingCountsWhileAVariableIsNotAsItWants()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed, LocalSet Variable=2", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			mission.Locals[2] = true;
			mission.Tick();
			Assert.That(mission.Locals[1], Is.False, "the loss before the variable was on is forgotten");

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void AVariableThatGoesOffMakesItForget()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "Destroyed, FirstDamaged, LocalClear Variable=2", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			mission.Locals[2] = true;
			mission.Tick();
			mission.Locals[2] = false;
			mission.Raise(Occurrence.Attacked);
			mission.Tick();
			Assert.That(mission.Locals[1], Is.False);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ItsClockStartsOnceTheVariableIsAsItWants()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "TimeElapsed Seconds=1, LocalSet Variable=2", "SetLocal Variable=1")));
			mission.Tick(MissionTime.TicksPerSecond * 2);
			mission.Locals[2] = true;
			mission.Tick(MissionTime.TicksPerSecond);
			Assert.That(mission.Locals[1], Is.False);

			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ItsActionsRunInTheirOrder()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "MissionTimeElapsed Seconds=0", "SetLocal Variable=1, ClearLocal Variable=1")));
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
			Assert.That(mission.Locals[1], Is.False);
		}

		[Test]
		public void ADisabledOneRemembersNothing()
		{
			var off = Node("Enabled", "false");
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed", "SetLocal Variable=1", off)));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			mission.Trigger("a").Enable();
			mission.Tick(2);
			Assert.That(mission.Locals[1], Is.False);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void OneThatIsEnabledAgainHasForgottenWhatItSaw()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed, FirstDamaged", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			mission.Trigger("a").Disable();
			mission.Trigger("a").Enable();
			mission.Raise(Occurrence.Attacked);
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void EnablingStartsItsClock()
		{
			var off = Node("Enabled", "false");
			var mission = Play(Tag("t", "Once", Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1", off)));
			mission.Tick(100);
			mission.Trigger("a").Enable();
			mission.Tick(MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Locals[1], Is.False);

			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void OneThatWaitsForNothingSpringsOnTheTickAfterItIsEnabled()
		{
			var off = Node("Enabled", "false");
			var mission = Play(
				Tag("t", "Once", Trigger("a", "AtOnce", "EnableTrigger Trigger=b")),
				Tag("u", "Once", Trigger("b", "AtOnce", "SetLocal Variable=1", off)));

			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
			Assert.That(mission.Locals[1], Is.False);

			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void WhatIsAlwaysMetLeavesTheOtherEventsToWaitFor()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "AtOnce, Destroyed", "SetLocal Variable=1")));
			mission.Tick(5);
			Assert.That(mission.Springs, Is.Zero);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OneThatWaitsForNothingSpringsOnEveryTickIfItsTagRepeats()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "AtOnce", "")));
			mission.Tick(5);
			Assert.That(mission.Springs, Is.EqualTo(5));
		}

		[Test]
		public void EnablingAnEnabledOneChangesNothing()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tick(MissionTime.TicksPerSecond - 1);
			mission.Trigger("a").Enable();
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
		}

		[Test]
		public void ADestroyedOneCannotBeEnabled()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "MissionTimeElapsed Seconds=0", "SetLocal Variable=1")));
			mission.Trigger("a").Destroy();
			mission.Trigger("a").Enable();
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero);
		}

		[Test]
		public void OneThatDestroysItselfRunsItsActionsToTheEnd()
		{
			var mission = Play(
				Tag("t", "Always", Trigger("a", "MissionTimeElapsed Seconds=0", "DestroyTrigger Trigger=a, SetLocal Variable=1")));
			mission.Tick(3);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void AnotherGameOfTheSameMissionHasItsOwnClock()
		{
			var info = Info(Tag("t", "Once", Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1")));
			var first = Play(info);
			first.Tick(MissionTime.TicksPerSecond - 1);
			var second = Play(info);
			first.Tick();
			second.Tick();
			Assert.That(first.Locals[1], Is.True);
			Assert.That(second.Locals[1], Is.False);
		}

		[Test]
		public void ARandomDelayIsFromHalfToOneAndAHalfTimesItsTicks()
		{
			const int Ticks = 10;
			var delays = Enumerable.Range(0, 200).Select(seed =>
			{
				var rules = Info(Tag("t", "Once", Trigger("a", "RandomDelay Ticks=10", "SetLocal Variable=1")));
				var mission = Play(rules, seed: seed);
				while (mission.Springs == 0)
					mission.Tick();

				return mission.Now;
			}).Distinct().OrderBy(d => d);

			Assert.That(delays, Is.EqualTo(Enumerable.Range(Ticks / 2, Ticks + 1)));
		}

		[Test]
		public void ARandomDelayIsDrawnAnewForEachSpring()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "RandomDelay Ticks=100", "SetLocal Variable=1")));
			var sprangAt = Enumerable.Range(0, 5).Select(i =>
			{
				while (mission.Springs == i)
					mission.Tick();

				return mission.Now;
			}).ToArray();

			var delays = sprangAt.Zip(sprangAt.Prepend(0), (at, before) => at - before);
			Assert.That(delays.Distinct().Count(), Is.GreaterThan(1));
			Assert.That(delays, Is.All.InRange(50, 150));
		}
	}
}
