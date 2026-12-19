#region Copyright & License Information
/*
 * Copyright (c) The OpenRA Developers and Contributors
 * This file is part of OpenRA, which is free software. It is made
 * available to you under the terms of the GNU General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. For more information, see COPYING.
 */
#endregion

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;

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

		static ActorInfo Tank(string pauseOnCondition, string liftedCondition = "lifted", string name = "tank")
		{
			var tractable = TraitYaml.Load<TractableInfo>(
				("StoppingCondition", "stopping"), ("LiftedCondition", liftedCondition));
			var mobile = pauseOnCondition != null
				? TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"), ("PauseOnCondition", pauseOnCondition))
				: TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"));
			return new ActorInfo(name, tractable, mobile);
		}

		static string Report(string actor, string pausesOn)
		{
			return $"{actor}'s Mobile must pause while its Tractable's LiftedCondition, lifted, is granted, "
				+ $"so that only the beam moves it, but pauses on {pausesOn}.";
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
	}
}
