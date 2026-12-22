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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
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

		[Desc("The order of the support power that each of the original's superweapons is, by the original's name.")]
		public readonly Dictionary<string, string> Superweapons = new();

		[Desc("The external condition under which a soldier cheers.")]
		public readonly string CheerCondition = "cheering";

		[Desc("For how many ticks a soldier cheers.")]
		public readonly int CheerTicks = 50;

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

	public class MissionHouses : IWorldLoaded, ITick
	{
		readonly World world;
		readonly MissionHousesInfo info;
		readonly MissionTeams teams;
		readonly Dictionary<Player, MissionHouse> houses = new();

		public MissionHouses(Actor self, MissionHousesInfo info)
		{
			world = self.World;
			this.info = info;
			teams = self.Trait<MissionTeams>();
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
				houses.Add(player, house = new MissionHouse(player, plan, info.Superweapons, teams));
			}

			return house;
		}

		/// <summary>What a house has of some forces, wherever it is, in the order in which it was made.</summary>
		public IEnumerable<TraitPair<MissionActor>> Forces(Player player, MissionForces forces)
		{
			return world.ActorsWithTrait<MissionActor>()
				.Where(a => a.Actor.Owner == player && (a.Trait.Forces & forces) != MissionForces.None);
		}

		/// <summary>Has every unit of a house's leave what it does, its team too, and look for enemies.</summary>
		public void SendHunting(Player player)
		{
			foreach (var unit in Forces(player, MissionForces.Units).ToArray())
			{
				unit.Trait.LeaveTeam();
				unit.Actor.CancelActivity();
				unit.Actor.TraitOrDefault<MissionPosture>()?.Take(Posture.Hunt);
			}
		}

		/// <summary>Has those of a house's soldiers cheer who have nothing to do.</summary>
		public void Cheer(Player player)
		{
			foreach (var soldier in Forces(player, MissionForces.Infantry).Select(s => s.Actor))
				if (soldier.IsInWorld && soldier.IsIdle)
					soldier.TraitsImplementing<ExternalCondition>()
						.FirstOrDefault(c => c.Info.Condition == info.CheerCondition && c.CanGrantCondition(this))
						?.GrantCondition(soldier, this, info.CheerTicks);
		}

		/// <summary>Has two houses fight each other from now on.</summary>
		public void MakeEnemies(Player one, Player other)
		{
			TurnAgainst(one, other);
			TurnAgainst(other, one);
		}

		/// <summary>The middle of a house's base, or null if it has none.</summary>
		public CPos? BaseCenter(Player player)
		{
			var house = Of(player);
			if (house.BaseCenter != null)
				return house.BaseCenter;

			var buildings = Forces(player, MissionForces.Buildings).Select(b => b.Actor.CenterPosition).ToList();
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

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			foreach (var player in w.Players)
				foreach (var building in Forces(player, MissionForces.Buildings))
					Of(player).Buildings.Remember(building.Actor);
		}

		void ITick.Tick(Actor self)
		{
			foreach (var player in world.Players)
				Of(player).Superweapons.Tick();
		}

		static void TurnAgainst(Player player, Player other)
		{
			player.AlliedPlayersMask = player.AlliedPlayersMask.Except(other.PlayerMask);
			player.EnemyPlayersMask = player.EnemyPlayersMask.Union(other.PlayerMask);
		}
	}
}
