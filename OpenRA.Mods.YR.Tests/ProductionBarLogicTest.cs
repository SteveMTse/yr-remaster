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
using OpenRA.Mods.YR.Widgets.Logic;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ProductionBarLogicTest
	{
		// The touch HUD's cards: ra2's icons, 60 points wide, with 4 between two (ingame-touch-hud.yaml).
		const int IconWidth = 60;
		const int Margin = 4;

		[TestCase(124, ExpectedResult = 2, Description = "two icons and the margin between them, exactly")]
		[TestCase(123, ExpectedResult = 1, Description = "a point short of the second icon")]
		[TestCase(60, ExpectedResult = 1, Description = "one icon, exactly")]
		[TestCase(30, ExpectedResult = 1, Description = "narrower than an icon: one, shown cut")]
		[TestCase(0, ExpectedResult = 1, Description = "no width at all, as before the layout")]
		public int ColumnsThatFitCountsTheMarginsBetweenIconsOnly(int width)
		{
			return ProductionBarLogic.ColumnsThatFit(width, IconWidth, Margin);
		}

		[Test]
		public void IconsWithoutMarginsFillTheRow()
		{
			Assert.That(ProductionBarLogic.ColumnsThatFit(180, IconWidth, 0), Is.EqualTo(3));
		}

		// The palette's width on each of Wenbo's screens, by ingame-touch-hud.yaml's bounds: the bar is the safe area's
		// width less 70 points on a compact screen, 74 on a narrow one and 86 on a regular one, and the palette the
		// bar's less 216, 216 and 492.
		[TestCase(832 - 70 - 216, ExpectedResult = 8, Description = "the iPhone 17 Pro Max")]
		[TestCase(750 - 70 - 216, ExpectedResult = 7, Description = "the iPhone 18 Pro")]
		[TestCase(594 - 74 - 216, ExpectedResult = 4, Description = "the closed iPhone Duo")]
		[TestCase(951 - 86 - 492, ExpectedResult = 5, Description = "the open iPhone Duo")]
		[TestCase(1210 - 86 - 492, ExpectedResult = 9, Description = "the iPad Pro 11-inch")]
		public int EachScreenShowsARowOfCards(int paletteWidth)
		{
			return ProductionBarLogic.ColumnsThatFit(paletteWidth, IconWidth, Margin);
		}
	}
}
