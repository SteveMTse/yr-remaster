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
	[Desc("The player's view glides to where the first member stands that is on the map.")]
	public sealed class CenterCameraOnTeamStep : MissionStep
	{
		[Desc("How fast: 0 is the slowest.")]
		public readonly int Speed = 0;

		public override void Begin(MissionTeam team)
		{
			var leader = TeamOrders.LeaderOf(team);
			if (leader.IsInWorld)
				team.Teams.Mission.View.GlideTo(leader.Location, Speed);
		}
	}
}
