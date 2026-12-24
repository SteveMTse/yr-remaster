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
	/// <summary>
	/// The time that a mission gives the player, which triggers set, start, stop and extend. It runs out when it gets to zero
	/// while it runs, and then stands until it is set again, or has time added and is started.
	/// </summary>
	public sealed class MissionCountdown
	{
		bool isOver;

		public int TicksLeft { get; private set; }

		public bool IsRunning { get; private set; }

		public void Start()
		{
			IsRunning = !isOver;
		}

		public void Stop()
		{
			IsRunning = false;
		}

		/// <summary>Gives the countdown a new time and starts it.</summary>
		public void Set(int seconds)
		{
			TicksLeft = MissionTime.Ticks(seconds);
			IsRunning = true;
			isOver = false;
		}

		/// <summary>Lets a tick go by and returns whether the time ran out in it.</summary>
		public bool Tick()
		{
			if (!IsRunning)
				return false;

			TicksLeft = Math.Max(0, TicksLeft - 1);
			isOver = TicksLeft == 0;
			IsRunning = !isOver;
			return isOver;
		}

		/// <summary>
		/// Adds seconds to the time left, but never takes it below none. One that runs goes on running, and one that stands
		/// stands. One that ran out and has time again stands until it is started.
		/// </summary>
		public void Extend(int seconds)
		{
			TicksLeft = Math.Max(0, TicksLeft + MissionTime.Ticks(seconds));
			isOver &= TicksLeft == 0;
		}
	}
}
