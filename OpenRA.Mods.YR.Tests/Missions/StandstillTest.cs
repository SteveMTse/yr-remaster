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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class StandstillTest
	{
		static readonly CPos Here = new(7, 4);

		[Test]
		public void ItCountsTheLooksThatFoundTheUnitAsItWas()
		{
			var standstill = new Standstill();
			Assert.That(standstill.Look(Here, 2), Is.Zero);
			Assert.That(standstill.Look(Here, 2), Is.EqualTo(1));
			Assert.That(standstill.Look(Here, 2), Is.EqualTo(2));
		}

		[Test]
		public void TheFirstLookIsNoneOfThemWhereverTheUnitIs()
		{
			Assert.That(new Standstill().Look(CPos.Zero, 0), Is.Zero);
		}

		[Test]
		public void ItCountsAnewOnceTheUnitHasMovedOrFired()
		{
			var standstill = new Standstill();
			standstill.Look(Here, 2);
			standstill.Look(Here, 2);
			Assert.That(standstill.Look(Here + new CVec(1, 0), 2), Is.Zero);
			Assert.That(standstill.Look(Here + new CVec(1, 0), 2), Is.EqualTo(1));
			Assert.That(standstill.Look(Here + new CVec(1, 0), 3), Is.Zero);
			Assert.That(standstill.Look(Here + new CVec(1, 0), 3), Is.EqualTo(1));
		}
	}
}
