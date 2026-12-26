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
	}
}
