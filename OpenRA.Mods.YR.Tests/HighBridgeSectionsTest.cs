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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A section lies across its deck, so that the hut finds it from any of the deck's three rows, and the deck's cells
	// that fall with it are its own.
	[TestFixture]
	public class HighBridgeSectionsTest
	{
		[Test]
		public void ASectionOfADeckAlongXLiesAcrossY()
		{
			Assert.That(HighBridgeSections.Cells(new CPos(10, 5), HighBridgeWay.X),
				Is.EqualTo(new[] { new CPos(10, 4), new CPos(10, 5), new CPos(10, 6) }));
		}

		[Test]
		public void ASectionOfADeckAlongYLiesAcrossX()
		{
			Assert.That(HighBridgeSections.Cells(new CPos(10, 5), HighBridgeWay.Y),
				Is.EqualTo(new[] { new CPos(9, 5), new CPos(10, 5), new CPos(11, 5) }));
		}

		[TestCase(HighBridgeWay.X, 1, 0)]
		[TestCase(HighBridgeWay.Y, 0, 1)]
		public void ASectionsNeighboursLieBeforeAndAfterItAlongTheDeck(HighBridgeWay way, int x, int y)
		{
			Assert.That(HighBridgeSections.NeighbourOffsets(way), Is.EqualTo(new[] { new CVec(-x, -y), new CVec(x, y) }));
		}

		[Test]
		public void TheHutKnowsHighBridgesByTheirType()
		{
			Assert.That(new HighBridgeSectionInfo().Type, Is.EqualTo(HighBridgeSections.Type));
			Assert.That(new DeadHighBridgeSectionInfo().Type, Is.EqualTo(HighBridgeSections.Type));
		}
	}
}
