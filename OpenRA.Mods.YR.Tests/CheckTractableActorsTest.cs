#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. For more information, see COPYING.
 */
#endregion

using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckTractableActorsTest
	{
		static List<string> Check(params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckTractableActors.Check(errors.Add, actors);
			return errors;
		}

		static TractableInfo Tractable(string liftedCondition = "lifted")
		{
			return TraitYaml.Load<TractableInfo>(
				("StoppingCondition", "stopping"), ("LiftedCondition", liftedCondition));
		}

		static ActorInfo Tank(string pauseOnCondition, string liftedCondition = "lifted", string name = "tank")
		{
			var mobile = pauseOnCondition != null
				? TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"), ("PauseOnCondition", pauseOnCondition))
				: TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"));
			return new ActorInfo(name, Tractable(liftedCondition), mobile);
		}

		static MobileInfo StaysPutWhileLifted()
		{
			return TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"), ("PauseOnCondition", "lifted"));
		}

		// A vehicle that stays put while it is lifted, but for what it leaps at.
		static ActorInfo Drone(params (string Key, string Value)[] leapFields)
		{
			return new ActorInfo("drone", StaysPutWhileLifted(), Tractable(), TraitYaml.Load<AttackLeapInfo>(leapFields));
		}

		// A vehicle that stays put while it is lifted, with the trait named, which lets something in or out of it.
		static ActorInfo Transport(string traitName, string requiresCondition)
		{
			return new ActorInfo("apc", StaysPutWhileLifted(), Tractable(), LetsInOrOut(traitName, requiresCondition));
		}

		static TraitInfo LetsInOrOut(string traitName, string requiresCondition)
		{
			return traitName switch
			{
				"Cargo" => Load<CargoInfo>(requiresCondition),
				"SlaveMinerParent" => Load<SlaveMinerParentInfo>(requiresCondition, ("Actors", "slave")),
				"SlaveDock" => Load<SlaveDockInfo>(requiresCondition, ("Type", "Slave")),
				_ => throw new ArgumentOutOfRangeException(nameof(traitName), traitName, "No such trait here.")
			};
		}

		static T Load<T>(string requiresCondition, params (string Key, string Value)[] fields) where T : new()
		{
			if (requiresCondition != null)
				fields = fields.Append(("RequiresCondition", requiresCondition)).ToArray();

			return TraitYaml.Load<T>(fields);
		}

		static string Report(string actor, string pausesOn, string traitName = "Mobile")
		{
			return $"{actor}'s {traitName} must pause while its Tractable's LiftedCondition, lifted, is granted, "
				+ $"so that only the beam moves it, but pauses on {pausesOn}.";
		}

		static string ReportOn(string traitName, string requires)
		{
			return $"apc's {traitName} must be off while its Tractable's LiftedCondition, lifted, is granted, "
				+ $"so that nothing goes in or out of it in the air, but its RequiresCondition is {requires}.";
		}

		[Test]
		public void PausingOnLiftedPasses()
		{
			Assert.That(Check(Tank("lifted")), Is.Empty);
		}

		[Test]
		public void PausingOnAnyOfSeveralWithLiftedAmongThemPasses()
		{
			Assert.That(Check(Tank("chronodisable || lifted"), Tank("lifted || launching || chronodisable")), Is.Empty);
		}

		[Test]
		public void PausingOnlyWhileFrozenIsReported()
		{
			Assert.That(Check(Tank("chronodisable")), Is.EqualTo(new[] { Report("tank", "'chronodisable'") }));
		}

		[Test]
		public void PausingOnNothingIsReported()
		{
			Assert.That(Check(Tank(null)), Is.EqualTo(new[] { Report("tank", "empty") }));
		}

		[Test]
		public void PausingOnlyWhileLiftedAndLaunchingIsReported()
		{
			var report = Report("tank", "'lifted && launching'");
			Assert.That(Check(Tank("lifted && launching")), Is.EqualTo(new[] { report }));
		}

		[Test]
		public void PausingWhileNotLiftedIsReported()
		{
			Assert.That(Check(Tank("!lifted")), Is.EqualTo(new[] { Report("tank", "'!lifted'") }));
		}

		[Test]
		public void AnActorWithoutTractableIsLeftAlone()
		{
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"));
			Assert.That(Check(new ActorInfo("e1", mobile)), Is.Empty);
		}

		[Test]
		public void AnEmptyLiftedConditionIsLeftAlone()
		{
			Assert.That(Check(Tank("something", "")), Is.Empty);
		}

		[Test]
		public void OnlyTheActorThatMovesWhileLiftedIsReported()
		{
			var actors = new[] { Tank("lifted"), Tank("launching", "lifted", "v3") };
			Assert.That(Check(actors), Is.EqualTo(new[] { Report("v3", "'launching'") }));
		}

		[TestCase("lifted")]
		[TestCase("attacking || lifted")]
		public void LeapingAtNothingWhileLiftedPasses(string pauseOnCondition)
		{
			Assert.That(Check(Drone(("PauseOnCondition", pauseOnCondition))), Is.Empty);
		}

		[Test]
		public void LeapingAtAllTimesIsReported()
		{
			Assert.That(Check(Drone()), Is.EqualTo(new[] { Report("drone", "empty", "AttackLeap") }));
		}

		[Test]
		public void LeapingAtNothingOnlyWhileFrozenIsReported()
		{
			var report = Report("drone", "'attacking || chronodisable'", "AttackLeap");
			Assert.That(Check(Drone(("PauseOnCondition", "attacking || chronodisable"))), Is.EqualTo(new[] { report }));
		}

		[Test]
		public void ALeaperThatNoBeamLiftsIsLeftAlone()
		{
			Assert.That(Check(new ActorInfo("drone", TraitYaml.Load<AttackLeapInfo>())), Is.Empty);
		}

		[TestCase("Cargo", "!lifted")]
		[TestCase("Cargo", "!chronodisable && !lifted")]
		[TestCase("SlaveMinerParent", "!lifted")]
		[TestCase("SlaveMinerParent", "!chronodisable && !lifted")]
		[TestCase("SlaveDock", "!lifted")]
		[TestCase("SlaveDock", "!chronodisable && !lifted")]
		public void LettingNothingInOrOutWhileLiftedPasses(string traitName, string requiresCondition)
		{
			Assert.That(Check(Transport(traitName, requiresCondition)), Is.Empty);
		}

		[TestCase("Cargo")]
		[TestCase("SlaveMinerParent")]
		[TestCase("SlaveDock")]
		public void LettingSomethingInOrOutAtAllTimesIsReported(string traitName)
		{
			Assert.That(Check(Transport(traitName, null)), Is.EqualTo(new[] { ReportOn(traitName, "empty") }));
		}

		[TestCase("Cargo")]
		[TestCase("SlaveMinerParent")]
		[TestCase("SlaveDock")]
		public void LettingNothingInOrOutOnlyWhileFrozenIsReported(string traitName)
		{
			var report = ReportOn(traitName, "'!chronodisable'");
			Assert.That(Check(Transport(traitName, "!chronodisable")), Is.EqualTo(new[] { report }));
		}

		[Test]
		public void LettingSomethingInOrOutOnlyWhileLiftedIsReported()
		{
			Assert.That(Check(Transport("Cargo", "lifted")), Is.EqualTo(new[] { ReportOn("Cargo", "'lifted'") }));
		}

		[Test]
		public void ATransportWithoutTractableIsLeftAlone()
		{
			Assert.That(Check(new ActorInfo("apc", TraitYaml.Load<CargoInfo>())), Is.Empty);
		}

		[Test]
		public void ATransportWithAnEmptyLiftedConditionIsLeftAlone()
		{
			Assert.That(Check(new ActorInfo("apc", Tractable(""), TraitYaml.Load<CargoInfo>())), Is.Empty);
		}

		[Test]
		public void EachTraitThatLetsSomethingInOrOutIsReported()
		{
			var actor = new ActorInfo("apc", Tractable(), LetsInOrOut("SlaveDock", null),
				LetsInOrOut("SlaveMinerParent", null), LetsInOrOut("Cargo", null));

			Assert.That(Check(actor), Is.EqualTo(new[]
			{
				ReportOn("Cargo", "empty"), ReportOn("SlaveMinerParent", "empty"), ReportOn("SlaveDock", "empty")
			}));
		}
	}
}
