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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>How often the triggers of a tag spring.</summary>
	public enum MissionRepeat
	{
		/// <summary>Until one of them does: the whole tag goes with it.</summary>
		Once,

		/// <summary>As <see cref="Once"/>, but not before what they wait for has happened to every carrier.</summary>
		OnceAll,

		/// <summary>Each time their events are met.</summary>
		Always
	}

	/// <summary>One tag, as the mission's rules give it: what carries it, and its triggers.</summary>
	public sealed class MissionTagInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("How often its triggers spring.")]
		public readonly MissionRepeat Repeat = MissionRepeat.Once;

		[Desc("The cells that carry the tag.")]
		public readonly CPos[] Cells = Array.Empty<CPos>();

		[Desc("The map's actors that carry the tag, by their names there.")]
		public readonly string[] Actors = Array.Empty<string>();

		[FieldLoader.LoadUsing(nameof(LoadTriggers), true)]
		[Desc("The triggers that share the tag, by ID, in the order in which they are looked at.")]
		public readonly IReadOnlyList<MissionTriggerInfo> Triggers = null;

		public MissionTagInfo(string id)
		{
			Id = id;
		}

		static object LoadTriggers(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Triggers), id => new MissionTriggerInfo(id));
		}
	}
}
