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
	/// Where the main menu's list and its preview's buttons stand (docs/design/ios-layouts.md, "Main menu 2"), as pure
	/// sums of their sizes.
	/// </summary>
	public static class PreviewMenuLayout
	{
		/// <summary>
		/// The tops of rows of <paramref name="heights"/> stacked from <paramref name="top"/>, <paramref name="spacing"/>
		/// apart: the list's entries, which close up where one isn't shown.
		/// </summary>
		public static int[] Stack(int top, int spacing, IReadOnlyList<int> heights)
		{
			var tops = new int[heights.Count];
			for (var i = 0; i < tops.Length; i++)
			{
				tops[i] = top;
				top += heights[i] + spacing;
			}

			return tops;
		}

		/// <summary>
		/// The corners of buttons of <paramref name="widths"/>, all <paramref name="height"/> high, set in rows from the
		/// left and from the top of an area <paramref name="width"/> wide, <paramref name="gap"/> apart in both
		/// directions. A button wider than the area has a row of its own.
		/// </summary>
		public static int2[] Flow(IReadOnlyList<int> widths, int width, int height, int gap)
		{
			var corners = new int2[widths.Count];
			var x = 0;
			var y = 0;
			for (var i = 0; i < corners.Length; i++)
			{
				if (x > 0 && x + widths[i] > width)
				{
					x = 0;
					y += height + gap;
				}

				corners[i] = new int2(x, y);
				x += widths[i] + gap;
			}

			return corners;
		}

		/// <summary>
		/// Whether the preview's button stands beside its text, at the right of a row <paramref name="width"/> wide,
		/// rather than below it: where that leaves the text at least <paramref name="minTextWidth"/>.
		/// </summary>
		public static bool ButtonBesideText(int width, int buttonWidth, int gap, int minTextWidth)
		{
			return width - buttonWidth - gap >= minTextWidth;
		}

		/// <summary>
		/// The entry chosen once the entry at <paramref name="removed"/> leaves a list of <paramref name="count"/>, as
		/// Continue does when its save goes: the entry that was chosen, wherever it now stands, or where the one that
		/// left was chosen, the entry that takes its place, or the new last one where it was the last.
		/// </summary>
		public static int ChosenAfterRemoval(int chosen, int removed, int count)
		{
			if (chosen != removed)
				return chosen < removed ? chosen : chosen - 1;

			return Math.Min(removed, count - 2);
		}

		/// <summary>
		/// How far the middle of the <paramref name="open"/> part of the preview, above its caption, stands from the
		/// middle of a <paramref name="screen"/> whose top left is the origin: the view moves the other way, so that the
		/// menu's base shows where the preview leaves the map in sight.
		/// </summary>
		public static int2 ViewOffset(Rectangle open, Size screen)
		{
			var middle = new int2(open.X + open.Width / 2, open.Y + open.Height / 2);
			return middle - new int2(screen.Width / 2, screen.Height / 2);
		}
	}
}
