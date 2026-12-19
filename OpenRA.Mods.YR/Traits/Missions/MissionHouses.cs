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
using System.Linq;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Plays the houses of a mission that no person plays. The original's maps give the data",
		"(docs/design/mission-player.md).")]
	public class MissionHousesInfo : TraitInfo, Requires<MissionTeamsInfo>
	{
		[FieldLoader.LoadUsing(nameof(LoadHouses))]
		[Desc("The houses, each by the name of its player in the map.")]
		public readonly IReadOnlyList<MissionHouseInfo> Houses = new List<MissionHouseInfo>();

		[FieldLoader.LoadUsing(nameof(LoadAITriggers))]
		[Desc("What the houses' computers may make teams for of their own accord, by ID, in the order in which they are looked",
			"at.")]
		public readonly IReadOnlyList<MissionAITriggerInfo> AITriggers = new List<MissionAITriggerInfo>();

		public override object Create(ActorInitializer init) { return new MissionHouses(this); }

		static object LoadHouses(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(Houses), id => new MissionHouseInfo(id));
		}

		static object LoadAITriggers(MiniYaml yaml)
		{
			return MissionYaml.LoadNamed(yaml, nameof(AITriggers), id => new MissionAITriggerInfo(id));
		}
	}

	public class MissionHouses
	{
		readonly HashSet<string> guardingArea;

		public MissionHouses(MissionHousesInfo info)
		{
			guardingArea = info.Houses.Where(h => h.GuardsArea).Select(h => h.Id).ToHashSet();
		}

		/// <summary>Whether the units of a house, while nobody orders them about, go for enemies near them.</summary>
		public bool GuardsArea(Player player)
		{
			return guardingArea.Contains(player.InternalName);
		}
	}
}
