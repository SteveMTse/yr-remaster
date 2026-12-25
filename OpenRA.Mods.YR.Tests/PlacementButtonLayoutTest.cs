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

using System;
using NUnit.Framework;
using OpenRA.Mods.YR.Widgets;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	// The buttons beside a building's outline while it is placed by drag, then confirm (docs/design/ios-layouts.md), on
	// the iPhone 17 Pro Max's safe area, with the touch HUD's buttons of 44 points, 8 apart and 8 from the outline.
	[TestFixture]
	public class PlacementButtonLayoutTest
	{
		const int Size = 44;
		const int Gap = 8;
		const int Spacing = 8;
		static readonly Rectangle Phone = new(0, 0, 832, 419);

		static (Rectangle Cancel, Rectangle Confirm) Place(int2 lowest, int2 highest, Rectangle? area = null)
		{
			return PlacementButtonLayout.Place(lowest, highest, area ?? Phone, Size, Gap, Spacing);
		}

		[Test]
		public void AnIsometricOutlinesLowestAndHighestPointsAreItsCorners()
		{
			// A footprint of two by two cells, each 60 by 30: the corners of its cells' tops and bottoms.
			var points = new[]
			{
				new int2(400, 100), new int2(400, 130), new int2(430, 115), new int2(430, 145),
				new int2(370, 115), new int2(370, 145), new int2(400, 130), new int2(400, 160),
			};

			var (lowest, highest) = PlacementButtonLayout.Extremes(points);

			Assert.That(lowest, Is.EqualTo(new int2(400, 160)));
			Assert.That(highest, Is.EqualTo(new int2(400, 100)));
		}

		[Test]
		public void PointsThatShareTheLowestOrHighestHeightGiveTheMiddleOfThemAcross()
		{
			// A row of square cells: their bottoms' and tops' middles all at one height.
			var points = new[] { new int2(40, 60), new int2(40, 100), new int2(80, 60), new int2(80, 100), new int2(120, 60), new int2(120, 100) };

			var (lowest, highest) = PlacementButtonLayout.Extremes(points);

			Assert.That(lowest, Is.EqualTo(new int2(80, 100)));
			Assert.That(highest, Is.EqualTo(new int2(80, 60)));
		}

		[Test]
		public void AnOutlineWithoutPointsIsRefused()
		{
			Assert.That(() => PlacementButtonLayout.Extremes(Array.Empty<int2>()), Throws.ArgumentException);
		}

		[Test]
		public void TheButtonsHangBelowTheLowestPointCentredUnderIt()
		{
			var (cancel, confirm) = Place(new int2(400, 200), new int2(400, 110));

			Assert.That(cancel, Is.EqualTo(new Rectangle(352, 208, Size, Size)));
			Assert.That(confirm, Is.EqualTo(new Rectangle(404, 208, Size, Size)));
		}

		[Test]
		public void TheCheckMarkStandsWhereTheDeviceTestsTapIt()
		{
			// The device tests tap a cell's centre at the first zoom, where a cell's bottom corner is 15 points below its
			// centre, and then tap the check mark at 26 right of and 45 below that centre (DeviceTests.swift).
			var tapped = new int2(500, 180);

			var (_, confirm) = Place(tapped + new int2(0, 15), tapped - new int2(0, 45));

			Assert.That(confirm.Contains(tapped + new int2(26, 45)), Is.True);
			Assert.That(new int2(confirm.Left + Size / 2, confirm.Top + Size / 2), Is.EqualTo(tapped + new int2(26, 45)));
		}

		[Test]
		public void WhereBelowWouldLeaveTheScreenTheyStandAboveTheHighestPoint()
		{
			var (cancel, confirm) = Place(new int2(300, 380), new int2(320, 300));

			Assert.That(cancel, Is.EqualTo(new Rectangle(272, 248, Size, Size)));
			Assert.That(confirm, Is.EqualTo(new Rectangle(324, 248, Size, Size)));
		}

		[Test]
		public void TheyFitBelowRightToTheScreensBottomEdge()
		{
			var (cancel, _) = Place(new int2(400, 419 - Size - Spacing), new int2(400, 300));

			Assert.That(cancel.Bottom, Is.EqualTo(419));
		}

		[TestCase(10, 0)]
		[TestCase(48, 0)]
		[TestCase(830, 832 - (2 * Size + Gap))]
		public void TheyStayInsideTheScreenAtTheSides(int x, int left)
		{
			var (cancel, confirm) = Place(new int2(x, 200), new int2(x, 100));

			Assert.That(cancel.Left, Is.EqualTo(left));
			Assert.That(confirm.Right, Is.EqualTo(left + 2 * Size + Gap));
		}

		[Test]
		public void AnOutlineBelowTheScreenLeavesThemAtItsBottomEdge()
		{
			var (cancel, _) = Place(new int2(400, 900), new int2(400, 800));

			Assert.That(cancel.Bottom, Is.EqualTo(419));
		}

		[Test]
		public void AnOutlineAboveTheScreenLeavesThemAtItsTopEdge()
		{
			var (cancel, _) = Place(new int2(400, -100), new int2(400, -190));

			Assert.That(cancel.Top, Is.EqualTo(0));
		}

		[Test]
		public void TheyStayInsideAnAreaThatDoesntStartAtTheWindowsCorner()
		{
			// A safe area right of an iPhone's camera, in the window's points.
			var safeArea = new Rectangle(62, 0, 832, 419);

			var (cancel, _) = Place(new int2(70, 200), new int2(70, 100), safeArea);

			Assert.That(cancel.Left, Is.EqualTo(62));
		}
	}
}
