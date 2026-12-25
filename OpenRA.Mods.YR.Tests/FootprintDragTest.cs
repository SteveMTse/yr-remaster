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

		static void Up(FootprintDrag drag, CPos cell) => drag.Up(cell, FootprintAt(drag.TopLeft), ToLowestCell);

		[Test]
		public void ADragMovesTheFootprintByTheCellsThatThePressCrosses()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50));
			drag.Move(new CPos(91, 50));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(81, 40)));

			drag.Move(new CPos(92, 48));
			Up(drag, new CPos(92, 48));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(82, 38)));
		}

		[Test]
		public void ATapOutsideTheFootprintPutsItsLowestCellUnderThePress()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(84, 38));
			Up(drag, new CPos(84, 38));

			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(83, 37)));
		}

		[Test]
		public void ATapInsideTheFootprintLeavesIt()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(81, 41));
			Up(drag, new CPos(81, 41));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void ADragThatComesBackToItsFirstCellIsNoTap()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50));
			drag.Move(new CPos(91, 50));
			drag.Move(new CPos(90, 50));
			Up(drag, new CPos(90, 50));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void AMoveOrAReleaseWithoutAPressMovesNothing()
		{
			var drag = new FootprintDrag(Start);
			drag.Move(new CPos(91, 50));
			Up(drag, new CPos(95, 45));

			Assert.That(drag.TopLeft, Is.EqualTo(Start));
		}

		[Test]
		public void AReleaseEndsThePress()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(84, 38));
			Up(drag, new CPos(84, 38));
			drag.Move(new CPos(70, 30));
			Up(drag, new CPos(70, 30));

			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(83, 37)));
		}

		// A mouse gives its moves by the frame, and lets go where the last of them may not have reached.
		[Test]
		public void AReleaseBeyondThePressesLastMoveTakesTheFootprintThere()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50));
			drag.Move(new CPos(91, 50));
			Up(drag, new CPos(93, 51));

			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(83, 41)));
		}

		[Test]
		public void AReleaseInAnotherCellThanThePressIsADragWithoutAnyMove()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(84, 38));
			Up(drag, new CPos(86, 39));

			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(82, 41)));
		}

		[Test]
		public void EachPressStartsFromWhereTheFootprintStands()
		{
			var drag = new FootprintDrag(Start);
			drag.Down(new CPos(90, 50));
			drag.Move(new CPos(92, 50));
			Up(drag, new CPos(92, 50));

			drag.Down(new CPos(60, 20));
			drag.Move(new CPos(60, 21));
			Up(drag, new CPos(60, 21));
			Assert.That(drag.TopLeft, Is.EqualTo(new CPos(82, 41)));
		}
	}
}
