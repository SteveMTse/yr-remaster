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

using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionTagTest
	{
		static readonly MiniYamlNode Off = Node("Enabled", "false");
		static readonly Actor First = Carrier(1);
		static readonly Actor Second = Carrier(2);

		[Test]
		public void OnceSpringsOnlyOnce()
		{
			var mission = Play(Tag("t", "Once", Trigger("a", "Destroyed", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
			Assert.That(mission.Trigger("a").IsGone, Is.True);
		}

		[Test]
		public void AlwaysSpringsForEachTimeItsEventsAreMet()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "Destroyed", "SetLocal Variable=1")));
			mission.Raise(Occurrence.Destroyed);
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(5);
			Assert.That(mission.Springs, Is.EqualTo(2));
		}

		[Test]
		public void AlwaysStartsItsClockOverWithEachSpring()
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tick(3 * MissionTime.TicksPerSecond - 1);
			Assert.That(mission.Springs, Is.EqualTo(2));

			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(3));
		}

		[Test]
		public void OnceAllRunsWhenTheLastCarrierHasMetIt()
		{
			var mission = Play(Tag("t", "OnceAll", Trigger("a", "Destroyed", "SetLocal Variable=1")));
			for (var id = 1u; id <= 3; id++)
				mission.Tags[0].Attach(Carrier(id));

			mission.Raise(Occurrence.Destroyed, Carrier(2));
			mission.Raise(Occurrence.Destroyed, Carrier(1));
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero);

			mission.Raise(Occurrence.Destroyed, Carrier(3));
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
			Assert.That(mission.Trigger("a").IsGone, Is.True);
		}

		[Test]
		public void OnceAllCountsACarrierOnlyOnce()
		{
			var mission = Play(Tag("t", "OnceAll", Trigger("a", "FirstDamaged", "SetLocal Variable=1")));
			mission.Tags[0].Attach(Carrier(1));
			mission.Tags[0].Attach(Carrier(2));
			mission.Raise(Occurrence.Attacked, Carrier(1));
			mission.Raise(Occurrence.Attacked, Carrier(1));
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero);

			mission.Raise(Occurrence.Attacked, Carrier(2));
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OnceAllWaitsForEveryCarrierWhateverElseItWaitsFor()
		{
			var mission = Play(
				Tag("t", "OnceAll", Trigger("a", "Destroyed, TimeElapsed Seconds=1", "SetLocal Variable=1")));
			for (var id = 1u; id <= 3; id++)
				mission.Tags[0].Attach(Carrier(id));

			mission.Raise(Occurrence.Destroyed, mission.Tags[0].Carriers[0]);
			mission.Tick(2 * MissionTime.TicksPerSecond);
			Assert.That(mission.Springs, Is.Zero, "two of them still stand");

			mission.Raise(Occurrence.Destroyed, mission.Tags[0].Carriers[0]);
			mission.Raise(Occurrence.Destroyed, mission.Tags[0].Carriers[1]);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OnceAllWaitsAlsoForWhoComesLater()
		{
			var mission = Play(
				Tag("t", "OnceAll", Trigger("a", "Destroyed, TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tags[0].Attach(First);
			mission.Raise(Occurrence.Destroyed, First);
			mission.Tick();
			mission.Tags[0].Attach(Second);
			mission.Tick(2 * MissionTime.TicksPerSecond);
			Assert.That(mission.Springs, Is.Zero, "the second still stands");

			mission.Raise(Occurrence.Destroyed, Second);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OnceAllTakesWhatHappenedToNoCarrierForAllOfThem()
		{
			var mission = Play(
				Tag("t", "OnceAll", Trigger("a", "BridgeDestroyed, TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			mission.Raise(Occurrence.BridgeDestroyed, First);
			mission.Raise(Occurrence.BridgeDestroyed);
			mission.Tick(2 * MissionTime.TicksPerSecond);
			Assert.That(mission.Springs, Is.EqualTo(1), "it happened on a cell of the tag");
		}

		[Test]
		public void OnceAllDoesNotWaitForOneThatIsGone()
		{
			var mission = Play(Tag("t", "OnceAll", Trigger("a", "FirstDamaged", "SetLocal Variable=1")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			mission.Raise(Occurrence.Attacked, First);
			mission.Raise(Occurrence.Destroyed, Second);
			mission.Tick(2);
			Assert.That(mission.Springs, Is.Zero, "nothing of what it waits for happened to the second");

			mission.Raise(Occurrence.Attacked, First);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OnceAllStillHasItsCarriersAsItsActionsRun()
		{
			var mission = Play(
				Tag("t", "OnceAll", Trigger("a", "FirstDamaged", "ForceTrigger Trigger=b")),
				Tag("u", "Once", Trigger("b", "Never", "Nothing")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			var carriers = 0;
			mission.Sprung += _ => carriers = mission.Tags[0].Carriers.Count;
			mission.Raise(Occurrence.Attacked, First);
			mission.Raise(Occurrence.Attacked, Second);
			mission.Tick();
			Assert.That(mission.Trigger("b").IsGone, Is.True);
			Assert.That(carriers, Is.EqualTo(2), "as many as there were when the first's action ran");
		}

		[Test]
		public void OnceAllForgetsWhoMetItAsItIsEnabledAgain()
		{
			var mission = Play(Tag("t", "OnceAll", Trigger("a", "FirstDamaged", "SetLocal Variable=1")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			mission.Raise(Occurrence.Attacked, First);
			mission.Tick();
			mission.Trigger("a").Disable();
			mission.Trigger("a").Enable();
			mission.Tick();

			mission.Raise(Occurrence.Attacked, Second);
			mission.Tick();
			Assert.That(mission.Springs, Is.Zero, "the first has to meet it once more");

			mission.Raise(Occurrence.Attacked, First);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void OnceAllSpringsLikeOnceForWhatNoCarrierBringsAbout()
		{
			var mission = Play(Tag("t", "OnceAll", Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1")));
			mission.Tags[0].Attach(Carrier(1));
			mission.Tick(3 * MissionTime.TicksPerSecond);
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[TestCase(Occurrence.Destroyed, false)]
		[TestCase(Occurrence.UsedUp, false)]
		[TestCase(Occurrence.Taken, true)]
		public void ACarrierThatIsGoneNoLongerCarriesTheTagButOneThatIsTakenDoes(Occurrence loss, bool carries)
		{
			var mission = Play(Tag("t", "Always", Trigger("a", "Destroyed, LocalSet Variable=2", "SetLocal Variable=1")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			mission.Raise(loss, First);
			mission.Tick();
			Assert.That(mission.Tags[0].Carriers, Is.EqualTo(carries ? new[] { First, Second } : new[] { Second }));
		}

		[Test]
		public void EveryTriggerOfTheTagThatIsDueSpringsBeforeItGoes()
		{
			var mission = Play(
				Tag("t", "Once",
					Trigger("a", "Destroyed", "SetLocal Variable=1"),
					Trigger("b", "Destroyed", "SetLocal Variable=2"),
					Trigger("c", "Destroyed, TimeElapsed Seconds=1", "SetLocal Variable=3")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(MissionTime.TicksPerSecond);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Locals[2], Is.True);
			Assert.That(mission.Locals[3], Is.False, "the tag went before this one was due");
		}

		[Test]
		public void AlwaysTriggersOfOneTagGoOneByOne()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "TimeElapsed Seconds=1", "SetLocal Variable=1"),
					Trigger("b", "TimeElapsed Seconds=2", "SetLocal Variable=2")));
			mission.Tick(2 * MissionTime.TicksPerSecond);
			Assert.That(mission.Locals[2], Is.True, "the first's spring left the second's clock alone");
			Assert.That(mission.Springs, Is.EqualTo(3));
		}

		[Test]
		public void OneThatIsEnabledHasNotSeenWhatHappenedBefore()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "DisableTrigger Trigger=a, EnableTrigger Trigger=b, SetLocal Variable=1"),
					Trigger("b", "Destroyed", "DisableTrigger Trigger=b, SetLocal Variable=2", Off)));
			mission.Raise(Occurrence.Destroyed);
			mission.Raise(Occurrence.Destroyed);
			mission.Tick(2);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Locals[2], Is.False);

			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Locals[2], Is.True);
		}

		[Test]
		public void OneThatDoesNotListenIsNotAskedAboutWhatHappened()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "SetLocal Variable=1"),
					Trigger("b", "MissionTimeElapsed Seconds=0", "SetLocal Variable=2")));
			mission.Raise(Occurrence.Destroyed);
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(3), "the first for each loss, and the second once");
		}

		[Test]
		public void ForcingSpringsEvenADisabledOneAndThenTheTagGoesItsWay()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "Destroyed", "SetLocal Variable=1", Off)),
				Tag("u", "Once", Trigger("b", "MissionTimeElapsed Seconds=0", "ForceTrigger Trigger=a")));
			mission.Tick();
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Trigger("a").IsGone, Is.True);

			mission.Tags[0].Force(mission.Trigger("a"));
			Assert.That(mission.Springs, Is.EqualTo(2));
		}

		[TestCase("Always", false, 2)]
		[TestCase("Once", true, 1)]
		[TestCase("OnceAll", true, 1)]
		public void ForcingIsASpringLikeAnyOther(string repeat, bool isGone, int springs)
		{
			var mission = Play(Tag("t", repeat, Trigger("a", "Never", "SetLocal Variable=1"), Trigger("b", "Never", "Nothing")));
			mission.Tags[0].Attach(First);
			mission.Tags[0].Attach(Second);
			mission.Tags[0].Force(mission.Trigger("a"));
			Assert.That(mission.Trigger("a").IsGone, Is.EqualTo(isGone));
			Assert.That(mission.Trigger("b").IsGone, Is.EqualTo(isGone));

			mission.Tags[0].Force(mission.Trigger("a"));
			Assert.That(mission.Springs, Is.EqualTo(springs));
		}

		[Test]
		public void DestroyingATriggerLeavesTheOthersOfItsTag()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "SetLocal Variable=1"),
					Trigger("b", "MissionTimeElapsed Seconds=0", "DestroyTrigger Trigger=a")));
			mission.Tick();
			Assert.That(mission.Trigger("a").IsGone, Is.True);
			Assert.That(mission.Trigger("b").IsGone, Is.False);
		}

		[Test]
		public void OneThatIsDestroyedByItsOwnTriggerLetsThatRunToTheEndAndNoOtherSpring()
		{
			var mission = Play(Tag(
				"t", "Always",
				Trigger("a", "Destroyed", "DestroyTag Tag=t, SetLocal Variable=1"),
				Trigger("b", "Destroyed", "SetLocal Variable=2")));

			mission.Raise(Occurrence.Destroyed);
			mission.Tick(2);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Locals[2], Is.False);
			Assert.That(mission.Springs, Is.EqualTo(1));
		}

		[Test]
		public void DestroyingOneThatIsGoneChangesNothing()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "AtOnce", "")),
				Tag("u", "Once", Trigger("b", "TimeElapsed Seconds=1", "DestroyTag Tag=t, DestroyTag Tag=t, SetLocal Variable=1")));

			mission.Tick(MissionTime.TicksPerSecond);
			Assert.That(mission.Locals[1], Is.True);
			Assert.That(mission.Trigger("a").IsGone, Is.True);
		}

		[Test]
		public void ATagListensForWhatAnyOfItsTriggersWaitsFor()
		{
			var mission = Play(
				Tag("t", "Once", Trigger("a", "SpiedOn", "Nothing"), Trigger("b", "Never, FirstDamaged", "Nothing")));
			Assert.That(mission.Tags[0].ListensTo, Is.EqualTo(Occurrence.SpiedOn | Occurrence.Attacked));
		}

		[Test]
		public void TwoThatForceEachOtherSpringOnceEach()
		{
			var mission = Play(
				Tag("t", "Always",
					Trigger("a", "Destroyed", "ForceTrigger Trigger=b, ForceTrigger Trigger=a"),
					Trigger("b", "Never", "ForceTrigger Trigger=a, SetLocal Variable=2")));
			mission.Raise(Occurrence.Destroyed);
			mission.Tick();
			Assert.That(mission.Springs, Is.EqualTo(2));
			Assert.That(mission.Locals[2], Is.True);
		}
	}
}
