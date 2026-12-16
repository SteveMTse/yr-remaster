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

namespace OpenRA.Mods.YR.Graphics
{
	/// <summary>The dashes of a dashed line on the screen (D-094).</summary>
	public static class Dashes
	{
		/// <summary>
		/// Adds to <paramref name="dashes"/> the start and end of each dash along the line from <paramref name="from"/> to
		/// <paramref name="to"/>: the first starts at <paramref name="from"/>, each is <paramref name="dash"/> long, with a
		/// gap of <paramref name="gap"/> before the next, and the last is cut short at <paramref name="to"/>. A line of no
		/// length has no dashes.
		/// </summary>
		/// <exception cref="ArgumentOutOfRangeException">The dash has no length, or the gap is shorter than none.</exception>
		/// <exception cref="ArgumentNullException">There is no list to add to.</exception>
		public static void Along(float2 from, float2 to, float dash, float gap, List<(float2 Start, float2 End)> dashes)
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

			// Each start is derived from its index, so rounding never builds up along the line.
			for (var i = 0; i * period < length; i++)
			{
				var start = i * period;
				var end = start + dash;
				if (end > length)
					end = length;

				var startPoint = i == 0 ? from : from + direction * start;
				var endPoint = end == length ? to : from + direction * end;
				dashes.Add((startPoint, endPoint));
			}
		}
	}
}
