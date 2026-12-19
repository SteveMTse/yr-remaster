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

namespace OpenRA.Mods.YR.Graphics
{
	/// <summary>The dashes of a dashed line on the screen (D-094).</summary>
	public static class Dashes
	{
		/// <summary>
		/// Adds to <paramref name="dashes"/> the start and end of each dash along the line from <paramref name="from"/> to
		/// <paramref name="to"/>: the first starts at <paramref name="from"/>, each is <paramref name="dash"/> long, with a
		/// gap of <paramref name="gap"/> before the next, and the last is cut short at <paramref name="to"/>. A line of no
		/// length has no dashes. With <paramref name="bounds"/>, only those of these dashes that touch the rectangle are
		/// added, each whole, as it is without bounds, so that the dashes stay where they are as the view scrolls.
		/// </summary>
		/// <exception cref="ArgumentOutOfRangeException">The dash has no length, or the gap is shorter than none.</exception>
		/// <exception cref="ArgumentNullException">There is no list to add to.</exception>
		public static void Along(float2 from, float2 to, float dash, float gap, List<(float2 Start, float2 End)> dashes,
			Rectangle? bounds = null)
		{
			if (!(dash > 0))
				throw new ArgumentOutOfRangeException(nameof(dash), dash, "A dash is longer than nothing.");

			if (!(gap >= 0))
				throw new ArgumentOutOfRangeException(nameof(gap), gap, "A gap is no shorter than nothing.");

			if (dashes == null)
				throw new ArgumentNullException(nameof(dashes));

			var length = (to - from).Length;
			if (length == 0)
				return;

			var direction = (to - from) / length;
			var period = dash + gap;

			// Without bounds the whole line is in play, so every dash of it touches.
			var near = 0f;
			var far = length;
			if (bounds != null && !Clip(from, to, bounds.Value, out near, out far))
				return;

			// Each start is derived from its index, so rounding never builds up along the line. The dashes before the
			// first index end before the line reaches the bounds.
			for (var i = Math.Max(0, (int)Math.Floor((near - dash) / period)); i * period < length; i++)
			{
				var start = i * period;
				if (start > far)
					break;

				var end = start + dash;
				if (end > length)
					end = length;

				if (end < near)
					continue;

				var startPoint = i == 0 ? from : from + direction * start;
				var endPoint = end == length ? to : from + direction * end;
				dashes.Add((startPoint, endPoint));
			}
		}

		/// <summary>
		/// The distances along the line from where it enters the rectangle to where it leaves it (Liang-Barsky), or false
		/// when it misses the rectangle altogether.
		/// </summary>
		static bool Clip(float2 from, float2 to, Rectangle bounds, out float near, out float far)
		{
			var d = to - from;
			var t0 = 0f;
			var t1 = 1f;
			var meets = Edge(-d.X, from.X - bounds.Left, ref t0, ref t1)
				&& Edge(d.X, bounds.Right - from.X, ref t0, ref t1)
				&& Edge(-d.Y, from.Y - bounds.Top, ref t0, ref t1)
				&& Edge(d.Y, bounds.Bottom - from.Y, ref t0, ref t1)
				&& t0 <= t1;

			var length = d.Length;
			near = t0 * length;
			far = t1 * length;
			return meets;
		}

		/// <summary>
		/// Narrows the part of the line within the rectangle, from <paramref name="t0"/> to <paramref name="t1"/> of its
		/// length, by one edge: <paramref name="p"/> is the line's step towards the outside of the edge and
		/// <paramref name="q"/> how far inside the edge its start lies. A line that runs along the edge, outside it,
		/// misses the rectangle.
		/// </summary>
		static bool Edge(float p, float q, ref float t0, ref float t1)
		{
			if (p == 0)
				return q >= 0;

			if (p < 0)
				t0 = Math.Max(t0, q / p);
			else
				t1 = Math.Min(t1, q / p);

			return true;
		}
	}
}
