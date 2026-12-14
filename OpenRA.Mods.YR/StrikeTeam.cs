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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Where a team of planes called to a target enters the map, as the engine's airstrike power places its planes
	/// (<c>AirstrikePower.SendAirstrike</c>), for a caller that isn't a support power.
	/// </summary>
	public static class StrikeTeam
	{
		/// <summary>The way a team flying at <paramref name="facing"/> goes, 1024 units long.</summary>
		public static WVec Heading(WAngle facing)
		{
			return new WVec(0, -1024, 0).Rotate(WRot.FromYaw(facing));
		}

		/// <summary>
		/// Where a team on <paramref name="heading"/> enters: <paramref name="distance"/> back from
		/// <paramref name="target"/>.
		/// </summary>
		public static WPos Entry(WPos target, WVec heading, WDist distance)
		{
			return target - distance.Length * heading / 1024;
		}

		/// <summary>
		/// The slots of a team of <paramref name="size"/> planes, in the order the engine creates them: from one wing
		/// to the other, without the lead's slot, 0, when the team is even.
		/// </summary>
		public static int[] Slots(int size)
		{
			if (size < 1)
				throw new ArgumentOutOfRangeException(nameof(size), size, "A team needs a plane.");

			// An even team runs over one slot more than it has planes, and skips the lead's, so the array is always full.
			var slots = new int[size];
			var next = 0;
			for (var slot = -size / 2; slot <= size / 2; slot++)
				if (slot != 0 || (size & 1) == 1)
					slots[next++] = slot;

			return slots;
		}

		/// <summary>
		/// Where the plane in <paramref name="slot"/> starts, relative to its team's entry, when the team flies at
		/// <paramref name="facing"/>.
		/// </summary>
		public static WVec EntryOffset(int slot, WVec squadOffset, WAngle facing)
		{
			// The squad offset is in the plane's own coordinates, X ahead and Y abeam, and a plane at yaw 0 heads along
			// the world's -Y: its parts swap places before the offset turns with the facing.
			return new WVec(slot * squadOffset.Y, -Math.Abs(slot) * squadOffset.X, 0).Rotate(WRot.FromYaw(facing));
		}
	}
}
