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
	/// <summary>One goal of a mission, as its rules give it. The original's maps hold none, so these are ours.</summary>
	public sealed class MissionGoalInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[FieldLoader.Require]
		[MissionReference(MissionPart.Text)]
		[Desc("The keys of the goal's text. The first game's maps break a long one into lines, each a text of its own.")]
		public readonly string[] Text = Array.Empty<string>();

		[Desc("Whether the mission can't be won without it.")]
		public readonly bool IsRequired = true;

		[MissionReference(MissionPart.Trigger)]
		[Desc("The triggers that give the player the goal, whichever springs first. Without one it is there from the start.")]
		public readonly string[] GivenBy = Array.Empty<string>();

		[MissionReference(MissionPart.Trigger)]
		[Desc("The triggers that show it to be reached, whichever springs first. Without one it is reached with the win.")]
		public readonly string[] ReachedBy = Array.Empty<string>();

		public MissionGoalInfo(string id)
		{
			Id = id;
		}
	}
}
