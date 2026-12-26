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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// The original's low power rule: the speed loses the share of power missing times the penalty, within two bounds.
	[TestFixture]
	public class LowPowerProductionTest
	{
		[Test]
		public void APlayerNotShortOfPowerBuildsAtTheNormalSpeed()
		{
			Assert.That(LowPowerProduction.Speed(100, 100, 100, 50, 90), Is.EqualTo(100));
			Assert.That(LowPowerProduction.Speed(150, 100, 100, 50, 90), Is.EqualTo(100));
			Assert.That(LowPowerProduction.Speed(0, 0, 100, 50, 90), Is.EqualTo(100));
		}

		[Test]
		public void TheSpeedFallsWithTheShareOfPowerMissing()
		{
			Assert.That(LowPowerProduction.Speed(80, 100, 100, 10, 100), Is.EqualTo(80));
			Assert.That(LowPowerProduction.Speed(60, 100, 100, 10, 100), Is.EqualTo(60));
		}

		[Test]
		public void ThePenaltyScalesTheShare()
		{
			Assert.That(LowPowerProduction.Speed(80, 100, 200, 10, 100), Is.EqualTo(60));
			Assert.That(LowPowerProduction.Speed(80, 100, 50, 10, 100), Is.EqualTo(90));
			Assert.That(LowPowerProduction.Speed(80, 100, 0, 10, 100), Is.EqualTo(100));
		}

		[Test]
		public void TheSpeedStaysWithinItsBounds()
		{
			Assert.That(LowPowerProduction.Speed(99, 100, 100, 50, 90), Is.EqualTo(90), "a little short is no faster than the maximum");
			Assert.That(LowPowerProduction.Speed(10, 100, 100, 50, 90), Is.EqualTo(50), "far short is no slower than the minimum");
		}

		[Test]
		public void APlayerProvidingNoPowerBuildsAtTheMinimum()
		{
			Assert.That(LowPowerProduction.Speed(0, 100, 100, 30, 90), Is.EqualTo(30));
			Assert.That(LowPowerProduction.Speed(-20, 100, 100, 30, 90), Is.EqualTo(30));
		}

		[Test]
		public void TheShareRoundsDownToWholePercent()
		{
			Assert.That(LowPowerProduction.Speed(2, 3, 100, 10, 100), Is.EqualTo(66));
		}

		[Test]
		public void TheBuildTimeGrowsAsTheSpeedFalls()
		{
			Assert.That(LowPowerProduction.BuildTimeModifier(100), Is.EqualTo(100));
			Assert.That(LowPowerProduction.BuildTimeModifier(50), Is.EqualTo(200));
			Assert.That(LowPowerProduction.BuildTimeModifier(75), Is.EqualTo(133), "rounded down");
			Assert.That(LowPowerProduction.BuildTimeModifier(1), Is.EqualTo(10000), "the slowest speed the rules allow");
		}

		static LowPowerProductionInfo Info(string yaml)
		{
			var info = new LowPowerProductionInfo();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		[TestCase("PenaltyModifier: 0\nMinimumSpeed: 1\nMaximumSpeed: 100")]
		[TestCase("MinimumSpeed: 40\nMaximumSpeed: 40")]
		public void RulesWithinTheBoundsLoad(string yaml)
		{
			Assert.DoesNotThrow(() => Info(yaml).RulesetLoaded(null, null));
		}

		[TestCase("PenaltyModifier: -1", "PenaltyModifier must be at least 0, but was -1")]
		[TestCase("MinimumSpeed: 0", "were 0 and 100")]
		[TestCase("MinimumSpeed: 60\nMaximumSpeed: 50", "were 60 and 50")]
		[TestCase("MaximumSpeed: 101", "were 50 and 101")]
		public void RulesOutsideTheBoundsAreRefused(string yaml, string reported)
		{
			var error = Assert.Throws<YamlException>(() => Info(yaml).RulesetLoaded(null, null));
			Assert.That(error.Message, Does.Contain(reported));
		}
	}
}
