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
using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.Mods.YR.Graphics;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	// The psychic sensor's lines are dashed (D-094): each dash starts a dash and a gap after the last, from the
	// line's start, and the last is cut at its end. Within bounds, only the dashes that touch them are kept, each whole.
	[TestFixture]
	public class DashesTest
	{
		const float Tolerance = 1e-3f;

		static List<(float2 Start, float2 End)> Along(float2 from, float2 to, float dash, float gap)
		{
			var dashes = new List<(float2 Start, float2 End)>();
			Dashes.Along(from, to, dash, gap, dashes);
			return dashes;
		}

		// Each expected dash is its start's and end's coordinates, in that order.
		static void AssertDashes(List<(float2 Start, float2 End)> dashes, params (float X1, float Y1, float X2, float Y2)[] expected)
		{
			Assert.That(dashes, Has.Count.EqualTo(expected.Length), "dashes");
			for (var i = 0; i < expected.Length; i++)
			{
				var (start, end) = dashes[i];
				var (x1, y1, x2, y2) = expected[i];
				Assert.That(new[] { start.X, start.Y, end.X, end.Y }, Is.EqualTo(new[] { x1, y1, x2, y2 }).Within(Tolerance),
					$"dash {i}");
			}
		}

		[Test]
		public void ALineOfNoLengthHasNoDashes()
		{
			AssertDashes(Along(new float2(4, 5), new float2(4, 5), 6, 6));
		}

		[Test]
		public void DashesStartAtTheLineStartAndRepeatAfterEachDashAndGap()
		{
			AssertDashes(Along(new float2(0, 0), new float2(30, 0), 6, 6), (0, 0, 6, 0), (12, 0, 18, 0), (24, 0, 30, 0));
		}

		[Test]
		public void TheLastDashIsCutShortAtTheLineEnd()
		{
			AssertDashes(Along(new float2(0, 0), new float2(15, 0), 6, 6), (0, 0, 6, 0), (12, 0, 15, 0));
		}

		[Test]
		public void AGapThatReachesTheLineEndIsFollowedByNoDash()
		{
			AssertDashes(Along(new float2(0, 0), new float2(12, 0), 6, 6), (0, 0, 6, 0));
		}

		[Test]
		public void ALineShorterThanADashIsOneDashFromEndToEnd()
		{
			AssertDashes(Along(new float2(2, 3), new float2(5, 7), 6, 6), (2, 3, 5, 7));
		}

		[Test]
		public void DashesFollowADiagonalLine()
		{
			AssertDashes(Along(new float2(0, 0), new float2(30, 40), 10, 15), (0, 0, 6, 8), (15, 20, 21, 28));
		}

		[Test]
		public void ALineRunningBackwardsIsDashedFromItsStart()
		{
			AssertDashes(Along(new float2(30, 0), new float2(0, 0), 6, 6), (30, 0, 24, 0), (18, 0, 12, 0), (6, 0, 0, 0));
		}

		[Test]
		public void DashesWithNoGapTouch()
		{
			AssertDashes(Along(new float2(0, 0), new float2(10, 0), 4, 0), (0, 0, 4, 0), (4, 0, 8, 0), (8, 0, 10, 0));
		}

		[Test]
		public void TheFirstDashStartsAndTheLastEndsExactlyAtTheLineEnds()
		{
			var from = new float2(0.1f, 0.2f);
			var to = new float2(100.3f, 7.7f);
			var dashes = Along(from, to, 7, 3);

			Assert.That(dashes[0].Start, Is.EqualTo(from));
			Assert.That(dashes[^1].End, Is.EqualTo(to));
		}

		[Test]
		public void DashesAreAddedAfterWhatTheListHolds()
		{
			var earlier = (new float2(-1, -1), new float2(-2, -2));
			var dashes = new List<(float2 Start, float2 End)> { earlier };
			Dashes.Along(new float2(0, 0), new float2(15, 0), 6, 6, dashes);

			Assert.That(dashes, Has.Count.EqualTo(3));
			Assert.That(dashes[0], Is.EqualTo(earlier));
		}

		// Each start counts from the line's start: a total carried from dash to dash would drift by whole dashes
		// over a line this long.
		[Test]
		public void DashesFarAlongALongLineDontDrift()
		{
			var dashes = Along(new float2(0, 0), new float2(10000, 0), 0.1f, 0.2f);

			Assert.That(dashes, Has.Count.EqualTo(33334));
			Assert.That(dashes[^1].Start.X, Is.EqualTo(9999.9f).Within(0.01f));
			Assert.That(dashes[^1].End.X, Is.EqualTo(10000f));
		}

		[TestCase(0f)]
		[TestCase(-1f)]
		[TestCase(float.NaN)]
		public void ADashOfNoLengthIsRefused(float dash)
		{
			var error = Assert.Throws<ArgumentOutOfRangeException>(() => Along(new float2(0, 0), new float2(10, 0), dash, 6));
			Assert.That(error.ParamName, Is.EqualTo("dash"));
		}

		[TestCase(-0.5f)]
		[TestCase(float.NaN)]
		public void AGapShorterThanNoneIsRefused(float gap)
		{
			var error = Assert.Throws<ArgumentOutOfRangeException>(() => Along(new float2(0, 0), new float2(10, 0), 6, gap));
			Assert.That(error.ParamName, Is.EqualTo("gap"));
		}

		[Test]
		public void NoListIsRefused()
		{
			var error = Assert.Throws<ArgumentNullException>(() => Dashes.Along(new float2(0, 0), new float2(10, 0), 6, 6, null));
			Assert.That(error.ParamName, Is.EqualTo("dashes"));
		}

		static List<(float2 Start, float2 End)> AlongWithin(Rectangle bounds, float2 from, float2 to, float dash, float gap)
		{
			var dashes = new List<(float2 Start, float2 End)>();
			Dashes.Along(from, to, dash, gap, dashes, bounds);
			return dashes;
		}

		[Test]
		public void ALineWithinTheBoundsKeepsEveryDash()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(-8, -8, 40, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(0, 0, 4, 0), (8, 0, 12, 0), (16, 0, 20, 0), (24, 0, 28, 0));
		}

		[Test]
		public void ALineWhollyOutsideTheBoundsHasNoDashes()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(64, 64, 128, 128), new float2(0, 0), new float2(32, 0), 4, 4));
		}

		[Test]
		public void OnlyTheDashesBeforeTheRightEdgeAreKept()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(-8, -8, 14, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(0, 0, 4, 0), (8, 0, 12, 0));
		}

		[Test]
		public void OnlyTheDashesAfterTheLeftEdgeAreKept()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(14, -8, 64, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(16, 0, 20, 0), (24, 0, 28, 0));
		}

		[Test]
		public void ADashAcrossAnEdgeIsKeptWhole()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(10, -8, 64, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(8, 0, 12, 0), (16, 0, 20, 0), (24, 0, 28, 0));
		}

		[Test]
		public void ADashThatEndsOnAnEdgeIsKept()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(12, -8, 64, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(8, 0, 12, 0), (16, 0, 20, 0), (24, 0, 28, 0));
		}

		[Test]
		public void ADashThatStartsOnAnEdgeIsKept()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(-8, -8, 16, 8), new float2(0, 0), new float2(32, 0), 4, 4),
				(0, 0, 4, 0), (8, 0, 12, 0), (16, 0, 20, 0));
		}

		[Test]
		public void AGapThatSpansTheBoundsLeavesNoDash()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(5, -8, 7, 8), new float2(0, 0), new float2(32, 0), 4, 4));
		}

		[Test]
		public void AVerticalLineBesideTheBoundsHasNone()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(0, 0, 32, 64), new float2(40, 0), new float2(40, 32), 4, 4));
		}

		[Test]
		public void AVerticalLineThroughTheBoundsKeepsOnlyTheDashesInThem()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(0, 14, 16, 22), new float2(8, 0), new float2(8, 32), 4, 4),
				(8, 16, 8, 20));
		}

		[Test]
		public void ADiagonalLineThatPassesACornerHasNone()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(0, 0, 8, 8), new float2(0, 32), new float2(32, 0), 4, 4));
		}

		[Test]
		public void ADiagonalLineThatMissesACornerByLessThanADashHasNone()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(0, 0, 15, 16), new float2(0, 32), new float2(32, 0), 8, 8));
		}

		[Test]
		public void ADiagonalLineKeepsItsDashesUpToWhereItLeavesTheBounds()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(0, 0, 13, 100), new float2(0, 0), new float2(24, 32), 5, 5),
				(0, 0, 3, 4), (6, 8, 9, 12), (12, 16, 15, 20));
		}

		[Test]
		public void ALineRunningBackwardsKeepsItsDashesFromItsStart()
		{
			AssertDashes(AlongWithin(Rectangle.FromLTRB(-8, -8, 14, 8), new float2(32, 0), new float2(0, 0), 4, 4),
				(16, 0, 12, 0), (8, 0, 4, 0));
		}
	}
}
