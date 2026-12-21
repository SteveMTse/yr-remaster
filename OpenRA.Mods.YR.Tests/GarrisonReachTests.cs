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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GarrisonReachTests
	{
		// Two cells beyond the walls, which stand half the mean of the width and the height from the centre.
		[TestCase(2, 2, 3072)]
		[TestCase(4, 2, 3584)]
		[TestCase(1, 1, 2560)]
		[TestCase(1, 2, 2816)]
		public void TheReachIsMeasuredFromTheWalls(int width, int height, int fromCentre)
		{
			// With a weapon that reaches 100 units, a percent is one unit.
			var percent = GarrisonReach.PercentOf(new WDist(100), WDist.FromCells(2), new CVec(width, height));
			Assert.That(percent, Is.EqualTo(fromCentre));
		}

		[TestCase(3072, 100)]
		[TestCase(6144, 50)]
		[TestCase(1536, 200)]
		[TestCase(3073, 100)]
		[TestCase(3071, 101)]
		public void EveryWeaponReachesEquallyFarOrAFractionFarther(int weaponRange, int percent)
		{
			Assert.That(GarrisonReach.PercentOf(new WDist(weaponRange), WDist.FromCells(2), new CVec(2, 2)), Is.EqualTo(percent));
		}

		[Test]
		public void AWeaponWithoutARangeKeepsIt()
		{
			Assert.That(GarrisonReach.PercentOf(WDist.Zero, WDist.FromCells(2), new CVec(2, 2)), Is.EqualTo(100));
		}

		[TestCase(1000, 500, 50)]
		[TestCase(1000, 501, 51, Description = "Rounded up")]
		[TestCase(1000, 0, 0)]
		[TestCase(0, 500, 0, Description = "A weapon without a range")]
		public void APortAddsItsDistanceToTheReach(int weaponRange, int distance, int percent)
		{
			Assert.That(GarrisonReach.PercentToAdd(weaponRange, new WDist(distance)), Is.EqualTo(percent));
		}
	}
}
