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

		public override object Create(ActorInitializer init) { return new MissionHouses(init.Self, this); }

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
		readonly World world;
		readonly MissionHousesInfo info;
		readonly Dictionary<Player, MissionHouse> houses = new();

		public MissionHouses(Actor self, MissionHousesInfo info)
		{
			world = self.World;
			this.info = info;
		}

		/// <summary>
		/// The house that a player of the map is. Units ask for theirs as they are placed, which is before the world is
		/// loaded, so each is made when it is first asked for.
		/// </summary>
		public MissionHouse Of(Player player)
		{
			if (!houses.TryGetValue(player, out var house))
			{
				var plan = info.Houses.FirstOrDefault(h => h.Id == player.InternalName) ?? new MissionHouseInfo(player.InternalName);
				houses.Add(player, house = new MissionHouse(player, plan));
			}

			return house;
		}

		/// <summary>The middle of a house's base, or null if it has none.</summary>
		public CPos? BaseCenter(Player player)
		{
			var house = Of(player);
			if (house.BaseCenter != null)
				return house.BaseCenter;

			var buildings = world.ActorsWithTrait<MissionActor>()
				.Where(a => a.Actor.Owner == player && a.Trait.Forces.HasFlag(MissionForces.Buildings))
				.Select(a => a.Actor.CenterPosition)
				.ToList();

			return buildings.Count > 0 ? world.Map.CellContaining(buildings.Average()) : null;
		}

		/// <summary>The house that another fights before all others, or null: the person's, if the two are enemies.</summary>
		public Player Enemy(Player player)
		{
			return world.Players
				.Where(p => !p.NonCombatant && player.RelationshipWith(p) == PlayerRelationship.Enemy)
				.OrderByDescending(p => p.Playable)
				.FirstOrDefault();
		}
	}
}
