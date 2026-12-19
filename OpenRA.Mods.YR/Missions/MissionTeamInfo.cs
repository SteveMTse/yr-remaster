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
	/// <summary>One kind of team, as the mission's rules give it: who is in it, and what it does.</summary>
	public sealed class MissionTeamInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the map calls the kind of team, for reports.")]
		public readonly string Name = null;

		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house that its teams belong to.")]
		public readonly string House = null;

		[FieldLoader.Require]
		[Desc("The types of the members, one for each of them.")]
		public readonly string[] Members = Array.Empty<string>();

		[FieldLoader.Require]
		[MissionReference(MissionPart.Script)]
		[Desc("The script that its teams follow.")]
		public readonly string Script = null;

		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where its teams gather, or arrive as reinforcements.")]
		public readonly int? Waypoint = null;

		[MissionReference(MissionPart.Tag)]
		[Desc("The tag that every member carries.")]
		public readonly string Tag = null;

		[Desc("How many of its teams a house makes by itself at one time. Negative for any number.")]
		public readonly int Max = -1;

		[Desc("A team may take the members of those with a lower priority, if they allow it.")]
		public readonly int Priority = 0;

		[Desc("The group that a unit has to be of for a team to take it.")]
		public readonly int Group = -1;

		[Desc("Whether a team takes units of any group.")]
		public readonly bool TakesAnyGroup = false;

		[Desc("Whether a team with a higher priority may take the members while the script runs.")]
		public readonly bool LetsMembersGo = false;

		[Desc("Whether a team that has started replaces the members that it loses.")]
		public readonly bool ReplacesLosses = false;

		[Desc("Whether a team on the move stops to fight whatever it meets.")]
		public readonly bool IsAggressive = false;

		[Desc("Whether a team goes on with its script while it is attacked.")]
		public readonly bool IgnoresAttacks = false;

		[Desc("Whether reinforcements arrive aboard those of the members that can carry them.")]
		public readonly bool ArrivesLoaded = false;

		[Desc("The levels of experience that reinforcements arrive with.")]
		public readonly int Level = 0;

		public MissionTeamInfo(string id)
		{
			Id = id;
		}
	}
}
