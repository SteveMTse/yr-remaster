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

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.YR.Orders;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class FootprintDragTest
	{
		// A power plant's two by two footprint, whose lowest cell on the screen is its bottom right one.
		static readonly CPos Start = new(80, 40);
		static readonly CVec ToLowestCell = new(1, 1);

		static IEnumerable<CPos> FootprintAt(CPos topLeft)
		{
			for (var y = 0; y < 2; y++)
				for (var x = 0; x < 2; x++)
					yield return topLeft + new CVec(x, y);
		}

		static void Up(FootprintDrag drag, CPos cell, int2 spot) => drag.Up(cell, spot, FootprintAt(drag.TopLeft), ToLowestCell);

		[Test]
		public void ADragMovesTheFootprintByTheCellsThatTheFingerCrosses()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50), new int2(300, 200));
			drag.Move(new CPos(91, 50), new int2(330, 215), new int2(30, 15));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(81, 40)));

			drag.Move(new CPos(92, 48), new int2(360, 170), new int2(30, -45));
			Up(drag, new CPos(92, 48), new int2(360, 170));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(82, 38)));
		}

		[Test]
		public void ATapOutsideTheFootprintPutsItsLowestCellUnderTheFinger()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(84, 38), new int2(420, 120));
			Up(drag, new CPos(84, 38), new int2(420, 120));

			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(83, 37)));
		}

		[Test]
		public void ATapInsideTheFootprintLeavesIt()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(81, 41), new int2(300, 200));
			Up(drag, new CPos(81, 41), new int2(300, 200));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void ADragThatComesBackToItsFirstCellIsNoTap()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50), new int2(300, 200));
			drag.Move(new CPos(91, 50), new int2(330, 215), new int2(30, 15));
			drag.Move(new CPos(90, 50), new int2(300, 200), new int2(-30, -15));
			Up(drag, new CPos(90, 50), new int2(300, 200));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void AFingerThatWentDownElsewhereMovesNothing()
		{
			var drag = new FootprintDrag(Start);
			drag.Move(new CPos(91, 50), new int2(330, 215), new int2(30, 15));
			Up(drag, new CPos(95, 45), new int2(330, 215));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		// A drag lifted over a build card, which takes the lift: a later finger that goes down on the HUD and slides onto
		// the map is no longer the drag's.
		[Test]
		public void AMoveThatDoesntGoOnFromWhereTheFingerWasLastSeenEndsTheDrag()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50), new int2(300, 200));
			drag.Move(new CPos(91, 50), new int2(330, 215), new int2(30, 15));

			drag.Move(new CPos(85, 45), new int2(200, 120), new int2(0, -20));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(81, 40)));

			drag.Move(new CPos(86, 45), new int2(230, 135), new int2(30, 15));
			Up(drag, new CPos(86, 45), new int2(230, 135));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(81, 40)));
		}

		[Test]
		public void ALiftAwayFromWhereTheFingerWasLastSeenEndsTheDragWithoutATap()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(84, 38), new int2(420, 120));
			Up(drag, new CPos(70, 30), new int2(100, 60));
			Assert.That(drag.TopLeft, Is.EqualTo(Start));

			Up(drag, new CPos(84, 38), new int2(420, 120));
			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void EachPressStartsFromWhereTheFootprintStands()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50), new int2(300, 200));
			drag.Move(new CPos(92, 50), new int2(360, 230), new int2(60, 30));
			Up(drag, new CPos(92, 50), new int2(360, 230));

			drag.Down(new CPos(60, 20), new int2(100, 100));
			drag.Move(new CPos(60, 21), new int2(85, 115), new int2(-15, 15));
			Up(drag, new CPos(60, 21), new int2(85, 115));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(82, 41)));
		}
	}
}
