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
	/// <summary>What a team does, step by step, as the mission's rules give it.</summary>
	public sealed class MissionScriptInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the map calls the script, for reports.")]
		public readonly string Name = null;

		[FieldLoader.LoadUsing(nameof(LoadSteps), true)]
		[Desc("What the team does, numbered from 0: each the name of a class, without `Step`, and its fields.")]
		public readonly IReadOnlyList<MissionStep> Steps = null;

		public MissionScriptInfo(string id)
		{
			Id = id;
		}

		static object LoadSteps(MiniYaml yaml)
		{
			return MissionYaml.LoadList<MissionStep>(yaml, nameof(Steps), "Step");
		}
	}
}
