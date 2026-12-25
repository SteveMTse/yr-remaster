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
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// Where the buttons that place a building or cancel its placing stand beside its outline on the screen
	/// (docs/design/ios-layouts.md): under its lowest point, or above its highest where the screen ends below.
	/// </summary>
	public static class PlacementButtonLayout
	{
		/// <summary>
		/// The lowest and the highest of an outline's points on the screen. Where several share the lowest or the highest
		/// height, as a row of square cells' corners do, the point is the middle of them across.
		/// </summary>
		public static (int2 Lowest, int2 Highest) Extremes(IReadOnlyList<int2> points)
		{
			if (points.Count == 0)
				throw new ArgumentException("An outline has at least one point.", nameof(points));

			var top = int.MaxValue;
			var bottom = int.MinValue;
			foreach (var point in points)
			{
				top = Math.Min(top, point.Y);
				bottom = Math.Max(bottom, point.Y);
			}

			return (MiddleAcross(points, bottom), MiddleAcross(points, top));
		}

		/// <summary>
		/// The rectangles of the X and the check mark: squares of <paramref name="size"/>, <paramref name="gap"/> apart, the X
		/// at the left. They hang <paramref name="spacing"/> below the lowest point, centred under it, or where that would
		/// leave the area at its bottom they stand as far above the highest point, centred over it; and they are moved
		/// inside the area, so that they can always be tapped, even with the outline off the screen.
		/// </summary>
		public static (Rectangle Cancel, Rectangle Confirm) Place(int2 lowest, int2 highest, Rectangle area, int size, int gap, int spacing)
		{
			var width = 2 * size + gap;
			var below = lowest.Y + spacing;
			var (top, centre) = below + size <= area.Bottom ? (below, lowest.X) : (highest.Y - spacing - size, highest.X);
			top = Math.Max(area.Top, Math.Min(top, area.Bottom - size));
			var left = Math.Max(area.Left, Math.Min(centre - width / 2, area.Right - width));
			return (new Rectangle(left, top, size, size), new Rectangle(left + size + gap, top, size, size));
		}

		static int2 MiddleAcross(IReadOnlyList<int2> points, int height)
		{
			var left = int.MaxValue;
			var right = int.MinValue;
			foreach (var point in points)
			{
				if (point.Y != height)
					continue;

				left = Math.Min(left, point.X);
				right = Math.Max(right, point.X);
			}

			return new int2((left + right) / 2, height);
		}
	}
}
