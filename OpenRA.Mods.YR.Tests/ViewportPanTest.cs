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

namespace OpenRA.Mods.YR.Tests
{
	// The game's view, moved by the small distances a trackpad gives: every distance moves it in the end, and the view
	// scrolls exactly the whole world pixels asked of it at any zoom.
	[TestFixture]
	public class ViewportPanTest
	{
		// What the engine's view moves by for a scroll: it divides by its zoom and drops what is left of a world pixel.
		static int2 Scrolled(float2 scroll, float zoom) => (1f / zoom * scroll).ToInt2();

		// A move at a UI scale of one, where a unit of the UI is a point of the window.
		static float2 Take(ViewportPan pan, float2 units, float zoom) => pan.Take(units, 1, zoom);

		static int2 PanAll(ViewportPan pan, float2 move, int times, float zoom)
		{
			var moved = int2.Zero;
			for (var i = 0; i < times; i++)
				moved += Scrolled(Take(pan, move, zoom), zoom);

			return moved;
		}

		[Test]
		public void MovesSmallerThanAPixelAddUp()
		{
			Assert.That(PanAll(new ViewportPan(), new float2(0.3f, -0.3f), 10, 1), Is.EqualTo(new int2(3, -3)));
		}

		[Test]
		public void NoMoveScrollsNothing()
		{
			Assert.That(Take(new ViewportPan(), float2.Zero, 1.5f), Is.EqualTo(float2.Zero));
		}

		// A zoomed-in view shows fewer world pixels for the same distance across the window, a zoomed-out one more.
		[TestCase(2f, 10, 5)]
		[TestCase(0.5f, 3, 6)]
		[TestCase(1f, -7, -7)]
		public void AMoveIsInWorldPixelsAtTheZoom(float zoom, int units, int pixels)
		{
			Assert.That(Scrolled(Take(new ViewportPan(), new float2(units, 0), zoom), zoom), Is.EqualTo(new int2(pixels, 0)));
		}

		// A bigger UI has fewer units across the window, each spanning more of it: the fingers' 10 points are 8 units at
		// a scale of 1.25 and 5 at a scale of 2, and the view still moves by those 10 points.
		[TestCase(1.25f, 8f, 1f, 10)]
		[TestCase(2f, 5f, 1f, 10)]
		[TestCase(1.25f, 8f, 2f, 5)]
		[TestCase(1.75f, 4f, 0.5f, 14)]
		public void AMoveSpansTheUIsScaleInPoints(float uiScale, float units, float zoom, int pixels)
		{
			var scroll = new ViewportPan().Take(new float2(units, -units), uiScale, zoom);
			Assert.That(Scrolled(scroll, zoom), Is.EqualTo(new int2(pixels, -pixels)));
		}

		// In floats, 11.4 units at a tenth of the zoom come to a hair under 114 pixels, which must not leave the view a
		// pixel behind until the next move.
		[Test]
		public void AMoveAHairShortOfWholePixelsMovesThemAll()
		{
			var scroll = Take(new ViewportPan(), new float2(11.4f, -11.4f), 0.1f);
			Assert.That(Scrolled(scroll, 0.1f), Is.EqualTo(new int2(114, -114)));
		}

		// The view drops what is left of a pixel after dividing by a zoom that floats can't hold exactly; whatever the
		// zoom, the view moves by the whole pixels of the distance, and no pixel is lost or added on the way.
		[TestCase(0.75f)]
		[TestCase(1f / 3)]
		[TestCase(1.3333334f)]
		[TestCase(2.5f)]
		[TestCase(0.1f)]
		public void TheViewMovesByTheDistanceAtAnyZoom(float zoom)
		{
			var pan = new ViewportPan();
			var moves = new[] { 0.7f, 3f, -1.2f, 11.4f, 0.05f, -6f, 2.25f, 9.9f };
			var units = 0f;
			var moved = int2.Zero;
			foreach (var move in moves)
			{
				units += move;
				moved += Scrolled(Take(pan, new float2(move, -move), zoom), zoom);
				var pixels = units / zoom;
				Assert.That(System.Math.Abs(moved.X - pixels), Is.LessThan(1), $"across, after {units} units");
				Assert.That(System.Math.Abs(moved.Y + pixels), Is.LessThan(1), $"down, after {units} units");
			}
		}
	}
}
