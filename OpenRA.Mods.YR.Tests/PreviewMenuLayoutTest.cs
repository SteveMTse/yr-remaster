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
	// Main menu 2's list and its preview's buttons (docs/design/ios-layouts.md), at the sizes that its chrome gives them
	// on the iPhone (a text row 468 wide inside the preview), the closed Duo (338) and the iPad (706).
	[TestFixture]
	public class PreviewMenuLayoutTest
	{
		[Test]
		public void EntriesStackFromTheTopSpacingApart()
		{
			Assert.That(PreviewMenuLayout.Stack(0, 4, new[] { 52, 52, 52 }), Is.EqualTo(new[] { 0, 56, 112 }));
		}

		[Test]
		public void EntriesOfDifferentHeightsStackByTheirOwn()
		{
			Assert.That(PreviewMenuLayout.Stack(10, 4, new[] { 56, 40, 48 }), Is.EqualTo(new[] { 10, 70, 114 }));
		}

		[Test]
		public void AListWithoutContinueClosesUp()
		{
			// The menu stacks only the entries that it shows, so the first of them stands at the top.
			var withContinue = PreviewMenuLayout.Stack(0, 4, new[] { 48, 48, 48, 48, 48, 48 });
			var without = PreviewMenuLayout.Stack(0, 4, new[] { 48, 48, 48, 48, 48 });
			Assert.That(without, Is.EqualTo(withContinue[..5]));
		}

		[Test]
		public void NoEntriesHaveNoTops()
		{
			Assert.That(PreviewMenuLayout.Stack(0, 4, System.Array.Empty<int>()), Is.Empty);
		}

		[Test]
		public void ButtonsFillARowFromTheLeft()
		{
			Assert.That(PreviewMenuLayout.Flow(new[] { 130, 130, 130 }, 468, 40, 8),
				Is.EqualTo(new[] { new int2(0, 0), new int2(138, 0), new int2(276, 0) }));
		}

		[Test]
		public void AButtonThatDoesntFitStartsTheNextRow()
		{
			// The iPhone's five extras: three in the first row, two below.
			Assert.That(PreviewMenuLayout.Flow(new[] { 130, 130, 130, 130, 130 }, 468, 40, 8), Is.EqualTo(new[]
			{
				new int2(0, 0), new int2(138, 0), new int2(276, 0), new int2(0, 48), new int2(138, 48)
			}));
		}

		[Test]
		public void AButtonThatEndsAtTheEdgeStaysInTheRow()
		{
			// Two buttons and the space between them that end exactly at the closed Duo's row's edge.
			Assert.That(PreviewMenuLayout.Flow(new[] { 165, 165, 165 }, 338, 40, 8),
				Is.EqualTo(new[] { new int2(0, 0), new int2(173, 0), new int2(0, 48) }));
		}

		[Test]
		public void AButtonWiderThanTheAreaHasARowOfItsOwn()
		{
			Assert.That(PreviewMenuLayout.Flow(new[] { 100, 400, 100 }, 300, 40, 8),
				Is.EqualTo(new[] { new int2(0, 0), new int2(0, 48), new int2(0, 96) }));
		}

		[Test]
		public void TheFirstButtonNeverStartsARow()
		{
			Assert.That(PreviewMenuLayout.Flow(new[] { 400 }, 300, 40, 8), Is.EqualTo(new[] { new int2(0, 0) }));
		}

		[Test]
		public void TheButtonStandsBesideTheTextOnTheIPhoneAndTheIPad()
		{
			Assert.That(PreviewMenuLayout.ButtonBesideText(468, 170, 16, 240), Is.True);
			Assert.That(PreviewMenuLayout.ButtonBesideText(706, 200, 16, 240), Is.True);
		}

		[Test]
		public void TheButtonStandsBelowTheTextOnTheClosedDuo()
		{
			Assert.That(PreviewMenuLayout.ButtonBesideText(338, 170, 16, 240), Is.False);
		}

		[TestCase(426, true)]
		[TestCase(425, false)]
		public void TheTextKeepsAtLeastItsLeastWidth(int width, bool beside)
		{
			Assert.That(PreviewMenuLayout.ButtonBesideText(width, 170, 16, 240), Is.EqualTo(beside));
		}

		// The touch list's six entries and the Mac's nine, Continue first in both.
		[TestCase(3, 0, 6, 2, TestName = "An entry below the one that left keeps its choice, a row higher")]
		[TestCase(2, 5, 9, 2, TestName = "An entry above the one that left keeps its place")]
		[TestCase(0, 0, 6, 0, TestName = "Where the one that left was chosen, the entry that takes its place is")]
		[TestCase(8, 8, 9, 7, TestName = "Where the last was chosen and left, the new last is")]
		public void TheChoiceStaysWithItsEntryWhenAnotherLeaves(int chosen, int removed, int count, int expected)
		{
			Assert.That(PreviewMenuLayout.ChosenAfterRemoval(chosen, removed, count), Is.EqualTo(expected));
		}

		// Main menu 2 sets its preview at the right of its list, so the middle of the part above the caption stands right
		// of the screen's middle, and above it by half the caption's height.
		[TestCase(376, 16, 888, 768, 1280, 800, 180, 0, TestName = "A preview at the right stands right of the middle")]
		[TestCase(360, 18, 534, 290, 956, 440, 149, -57, TestName = "The part above a caption stands above the middle")]
		[TestCase(0, 0, 1280, 800, 1280, 800, 0, 0, TestName = "A preview as large as the screen needs no offset")]
		public void TheViewMovesThePreviewsMiddleOntoTheBase(int x, int y, int width, int height, int screenWidth,
			int screenHeight, int offsetX, int offsetY)
		{
			var offset = PreviewMenuLayout.ViewOffset(new Rectangle(x, y, width, height), new Size(screenWidth, screenHeight));
			Assert.That(offset, Is.EqualTo(new int2(offsetX, offsetY)));
		}
	}
}
