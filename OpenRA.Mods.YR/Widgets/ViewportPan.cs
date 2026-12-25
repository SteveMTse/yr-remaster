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

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// Moves the game's view by distances in the UI's units, which a trackpad gives a few at a time (D-266). A unit of
	/// the UI spans its scale in the window's points, and a point spans a world pixel at a zoom of one. The view moves
	/// by whole world pixels only and drops the rest (<see cref="OpenRA.Graphics.Viewport.Scroll"/>), so what is left
	/// of a pixel waits for the next move here: a slow stroke still moves the view, and as far as the fingers went.
	/// </summary>
	public sealed class ViewportPan
	{
		// How short of a whole pixel a move may fall and still count as whole. Dividing by the zoom can leave a move
		// a hair short, as 11.4 units are at a tenth of the zoom, which would hold the view a pixel behind the fingers
		// until the next move.
		const float Hair = 1f / 1024;

		// World pixels moved but not yet scrolled: less than one either way.
		float2 unscrolled;

		/// <summary>
		/// What to scroll the view by, in the window's points as the view takes them, for a move of
		/// <paramref name="units"/> of the UI at <paramref name="uiScale"/> with the view at <paramref name="zoom"/>:
		/// the whole world pixels of the move and of what waited, each made half a pixel longer, since the view rounds
		/// toward none what it divides by its zoom.
		/// </summary>
		public float2 Take(float2 units, float uiScale, float zoom)
		{
			var pixels = unscrolled + units * uiScale / zoom;
			var whole = new float2(Whole(pixels.X), Whole(pixels.Y));
			unscrolled = pixels - whole;
			return new float2(Lengthened(whole.X), Lengthened(whole.Y)) * zoom;
		}

		static float Whole(float pixels) => MathF.Truncate(pixels + Hair * Math.Sign(pixels));

		static float Lengthened(float whole) => whole + 0.5f * Math.Sign(whole);
	}
}
