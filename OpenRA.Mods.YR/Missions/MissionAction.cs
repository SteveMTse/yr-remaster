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
	/// One of the things that a trigger does. Its fields are loaded from the mission's rules, which outlive a game, so it
	/// keeps nothing of one.
	/// </summary>
	public abstract class MissionAction
	{
		/// <summary>Does it, for <paramref name="trigger"/>, which sprang at <paramref name="moment"/>.</summary>
		public abstract void Run(MissionTrigger trigger, in MissionMoment moment);
	}
}
