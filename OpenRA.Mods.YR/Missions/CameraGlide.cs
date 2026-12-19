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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>A steady move of the player's view, straight across the map.</summary>
	public sealed class CameraGlide
	{
		// The parts of a tick that a frame can tell apart.
		const int PartsPerTick = 1024;

		readonly WPos from;
		readonly WPos to;
		readonly int length;

		/// <summary>A move from one place to another, as far in a tick as <paramref name="speed"/> says.</summary>
		public CameraGlide(WPos from, WPos to, WDist speed)
		{
			this.from = from;
			this.to = to;
			length = Math.Max(1, Exts.IntegerDivisionRoundingAwayFromZero((to - from).Length, speed.Length));
		}

		/// <summary>The ticks gone since the glide began.</summary>
		public int Age { get; private set; }

		public bool IsOver => Age >= length;

		public void Tick()
		{
			Age++;
		}

		/// <summary>Where the view is once <paramref name="part"/>, from 0 to 1, of the tick after the last is gone.</summary>
		public WPos PositionAfter(float part)
		{
			var gone = Math.Min(Age * (long)PartsPerTick + (int)(part * PartsPerTick), length * (long)PartsPerTick);
			return WPos.Lerp(from, to, gone, length * (long)PartsPerTick);
		}
	}
}
