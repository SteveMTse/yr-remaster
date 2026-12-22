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
	/// <summary>The sides of a map, as the player sees it.</summary>
	public enum MapEdge { North, East, South, West }

	/// <summary>One of the buildings that a house means to have, and where.</summary>
	public sealed class PlannedBuilding
	{
		[FieldLoader.Ignore]
		[MissionReference(MissionPart.Structure)]
		public readonly string Type;

		[FieldLoader.Require]
		[Desc("The building's top left cell.")]
		public readonly CPos Cell = CPos.Zero;

		public PlannedBuilding(string type)
		{
			Type = type;
		}
	}

	/// <summary>What a mission's rules say of one house, which is a player of the map.</summary>
	public sealed class MissionHouseInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the house has to spend as the mission starts.")]
		public readonly int Cash = 0;

		[Desc("How far the house's technology goes. An AI trigger that asks for more makes no team for it.")]
		public readonly int TechLevel = 0;

		[Desc("The side of the map that the planes with its reinforcements come from, unless their team says where.")]
		public readonly MapEdge Edge = MapEdge.North;

		[FieldLoader.LoadUsing(nameof(LoadBase))]
		[Desc("The buildings that the house means to have, numbered from 0 in the order in which it puts them up: each a type",
			"and its cell.")]
		public readonly IReadOnlyList<PlannedBuilding> Base = null;

		[Desc("Whether a person may play the house, so that it does nothing by itself.")]
		public readonly bool IsPlayed = false;

		[Desc("Whether the house's units, while nobody orders them about, go for enemies near them.")]
		public readonly bool GuardsArea = false;

		[Desc("Whether the house builds a new miner for each that it lost.")]
		public readonly bool ReplacesMiners = false;

		[Desc("Whether the house builds units and buildings.")]
		public readonly bool Produces = false;

		[Desc("Whether the house repairs its buildings, as long as it has money.")]
		public readonly bool RepairsBuildings = false;

		[Desc("Whether the house sells a building that is nearly lost and that it doesn't repair.")]
		public readonly bool SellsBuildings = false;

		[Desc("Whether the house fires its superweapons.")]
		public readonly bool FiresSuperweapons = false;

		public MissionHouseInfo(string id)
		{
			Id = id;
		}

		static object LoadBase(MiniYaml yaml)
		{
			return MissionYaml.LoadNumbered(yaml, nameof(Base), node => new PlannedBuilding(node.Value.Value));
		}
	}
}
