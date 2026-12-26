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
using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class TouchTargetWidgetsTest
	{
		// A compact screen's checkbox, 44 high, and the Mac's, 20 high, which draws as common's.
		[TestCase(10, 20, 120, 44, 24, 10, 30, 24)]
		[TestCase(10, 20, 85, 20, 24, 10, 20, 20)]
		[TestCase(0, 0, 100, 25, 24, 0, 0, 24)]
		[TestCase(5, 7, 60, 24, 24, 5, 7, 24)]
		public void ACheckboxsBoxStandsAtItsLeftCentredInItsHeight(int x, int y, int width, int height, int boxSize,
			int boxX, int boxY, int side)
		{
			Assert.That(TouchCheckboxWidget.Box(new Rectangle(x, y, width, height), boxSize),
				Is.EqualTo(new Rectangle(boxX, boxY, side, side)));
		}

		// The music player's slider on a compact screen, 44 high, and on the Mac, 20 high, whose thumb common's slider
		// puts at the same place; and one of an odd height, whose thumb common's slider rounds down from its middle.
		[TestCase(0, 100, 300, 44, 22, 24, 10, 110, 24)]
		[TestCase(5, 0, 200, 20, 10, 24, 5, 0, 20)]
		[TestCase(0, 0, 200, 21, 50, 24, 39, 0, 21)]
		[TestCase(20, 40, 400, 44, 378, 24, 386, 50, 24)]
		public void ASlidersThumbStandsAtItsValueCentredInItsHeight(int x, int y, int width, int height, int middle,
			int thumbSize, int thumbX, int thumbY, int side)
		{
			Assert.That(TouchSliderWidget.ThumbAt(new Rectangle(x, y, width, height), middle, thumbSize),
				Is.EqualTo(new Rectangle(thumbX, thumbY, side, side)));
		}
	}
}
