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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A mission counts in the original's seconds, of 15 of its frames, and one of its frames is one of our ticks, as for
	/// every rate and speed that the import reads.
	/// </summary>
	public static class MissionTime
	{
		public const int TicksPerSecond = 15;

		public static int Ticks(int seconds)
		{
			return seconds * TicksPerSecond;
		}

		/// <summary>The seconds to show for a time that runs out in this many ticks: each shows until it is over.</summary>
		public static int SecondsLeft(int ticks)
		{
			return (ticks + TicksPerSecond - 1) / TicksPerSecond;
		}
	}
}
