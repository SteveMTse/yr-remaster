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

using System.Collections.Generic;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>One trigger, as the mission's rules give it.</summary>
	public sealed class MissionTriggerInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the map calls the trigger, for reports.")]
		public readonly string Name = null;

		[MissionReference(MissionPart.House)]
		[Desc("The house that the trigger acts for. Without one it acts for nobody.")]
		public readonly string House = null;

		[Desc("Whether the trigger looks at its events from the start, or waits until an action enables it.")]
		public readonly bool Enabled = true;

		[MissionReference(MissionPart.Difficulty)]
		[Desc("The difficulties that the trigger exists in. Empty for all.")]
		public readonly HashSet<string> Difficulties = new();

		[FieldLoader.LoadUsing(nameof(LoadEvents), true)]
		[Desc("What the trigger waits for, numbered from 0: each the name of a class, without `Event`, and its fields.")]
		public readonly IReadOnlyList<MissionEvent> Events = null;

		[FieldLoader.LoadUsing(nameof(LoadActions), true)]
		[Desc("What it does once each event is met, in order: each the name of a class, without `Action`, and its fields.")]
		public readonly IReadOnlyList<MissionAction> Actions = null;

		public MissionTriggerInfo(string id)
		{
			Id = id;
		}

		static object LoadEvents(MiniYaml yaml)
		{
			return MissionYaml.LoadList<MissionEvent>(yaml, nameof(Events), "Event");
		}

		static object LoadActions(MiniYaml yaml)
		{
			return MissionYaml.LoadList<MissionAction>(yaml, nameof(Actions), "Action");
		}
	}
}
