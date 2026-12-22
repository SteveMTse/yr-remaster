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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a gattling that would run backwards, or whose elite stages its armaments couldn't follow.
	// GattlingRateTests covers what makes stage ends valid.
	[TestFixture]
	public class GattlingInfoTest
	{
		static readonly (string Key, string Value)[] Required =
		{
			("Condition", "gattling"), ("Stages", "10, 20, 30")
		};

		// Checks an actor named "spinner" whose Gattling has the fields given, and the two it needs unless the fields name
		// them.
		static void Check(params (string Key, string Value)[] fields)
		{
			var required = Required.Where(r => fields.All(f => f.Key != r.Key));
			var info = TraitYaml.Load<GattlingInfo>(required.Concat(fields).ToArray());
			info.RulesetLoaded(null, new ActorInfo("spinner", info));
		}

		static void AssertRefused(string named, params (string Key, string Value)[] fields)
		{
			var error = Assert.Throws<YamlException>(() => Check(fields));
			Assert.That(error.Message, Does.Contain("spinner").And.Contain(named));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[Test]
		public void AGattlingThatNeverSpinsUpOrDownIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(("RateUp", "0"), ("RateDown", "0")));
		}

		[Test]
		public void AsManyEliteStagesWithTheirConditionAreAccepted()
		{
			Assert.DoesNotThrow(() => Check(("EliteStages", "5, 10, 15"), ("EliteCondition", "rank-elite")));
		}

		[TestCase("RateUp")]
		[TestCase("RateDown")]
		public void ARateBelowZeroIsRefused(string field)
		{
			AssertRefused(field, (field, "-1"));
		}

		[Test]
		public void StagesThatDontRiseAreRefused()
		{
			AssertRefused("Stages", ("Stages", "10, 10, 30"));
		}

		[Test]
		public void EliteStagesWithoutTheirConditionAreRefused()
		{
			AssertRefused("EliteCondition", ("EliteStages", "5, 10, 15"));
		}

		[TestCase("5, 10")]
		[TestCase("5, 10, 15, 20")]
		public void MoreOrFewerEliteStagesAreRefused(string eliteStages)
		{
			AssertRefused("EliteStages", ("EliteStages", eliteStages), ("EliteCondition", "rank-elite"));
		}

		[Test]
		public void EliteStagesThatDontRiseAreRefused()
		{
			AssertRefused("EliteStages", ("EliteStages", "5, 15, 10"), ("EliteCondition", "rank-elite"));
		}
	}
}
