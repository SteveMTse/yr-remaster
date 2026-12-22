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

		[MissionReference(MissionPart.Superweapon)]
		[Desc("The superweapons that a house fires as soon as they are ready, if it fires them by itself, by the original's",
			"names.")]
		public readonly string[] FiredSuperweapons = Array.Empty<string>();

		[Desc("The ticks between two looks of a house's at what there is to build, to repair and to fire.")]
		public readonly int LookInterval = 25;

		[Desc("The ticks between two draws of an AI trigger, by the mission's difficulty.")]
		public readonly Dictionary<string, int> TeamDelays = new();

		[Desc("How many teams a house has at one time of those that its AI triggers make, by the mission's difficulty. While it",
			"has as many, it draws none. Without a number it makes no teams.")]
		public readonly Dictionary<string, int> MostTeams = new();

		[Desc("How many of those teams may be there to defend its base, by the mission's difficulty.")]
		public readonly Dictionary<string, int> MostDefensiveTeams = new();

		[Desc("The ticks after which one of those teams breaks up that isn't full yet. Without a number it waits for ever.")]
		public readonly int UnfilledTeamTime = int.MaxValue;

		[Desc("What an AI trigger's weight grows by when a team of its did what it was made for.")]
		public readonly int SuccessWeight = 0;

		[Desc("What it grows by when a team didn't. Below zero for less.")]
		public readonly int FailureWeight = 0;

		[Desc("How much the record of an AI trigger's teams counts when one fails, in percent.")]
		public readonly int RecordPercent = 100;

		[Desc("How far a superweapon has to be charged for the AI triggers that wait until it is nearly ready, in percent.")]
		public readonly int NearlyReadyPercent = 100;

		[Desc("The side of the mod's factions that each side of the AI triggers is.")]
		public readonly Dictionary<AISide, string> Sides = new();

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
		public readonly MissionHousesInfo Info;

		readonly World world;
		readonly MissionTeams teams;
		readonly Dictionary<Player, MissionHouse> houses = new();

		// In the order of the rules. A house that the player commands has none.
		readonly List<HouseComputer> computers = new();

		// The houses that a trigger may ask whether the player has seen anything of, and of which they haven't yet.
		readonly List<Player> unseen = new();

		public MissionHouses(Actor self, MissionHousesInfo info)
		{
			Info = info;
			world = self.World;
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
				var plan = Info.Houses.FirstOrDefault(h => h.Id == player.InternalName) ?? new MissionHouseInfo(player.InternalName);
				var powers = player.PlayerActor.Trait<SupportPowerManager>().Powers;
				house = new MissionHouse(player, plan, new HouseSuperweapons(player, powers, Info.Superweapons), teams);
				houses.Add(player, house);
			}

			return house;
		}

		/// <summary>What a house has of some forces, wherever it is, in the order in which it was made.</summary>
		public IEnumerable<TraitPair<MissionActor>> Forces(Player player, MissionForces forces)
		{
			return world.ActorsWithTrait<MissionActor>()
				.Where(a => a.Actor.Owner == player && (a.Trait.Forces & forces) != MissionForces.None);
		}

		/// <summary>Whether the player orders a house's units about: their own, or another that the map puts under them.</summary>
		public bool IsPersons(Player player)
		{
			return player.IsCommandedBy(teams.Mission.Human);
		}

		/// <summary>Whether the orders that are given just now are a trigger's to a whole house, and no person's.</summary>
		public bool IsCommanding { get; private set; }

		/// <summary>Has every unit of a house's leave what it does, its team too, and look for enemies.</summary>
		public void SendHunting(Player player)
		{
			IsCommanding = true;
			foreach (var unit in Forces(player, MissionForces.Units).ToArray())
			{
				unit.Trait.LeaveTeam();
				TeamOrders.Stop(unit.Actor);
				unit.Actor.TraitOrDefault<MissionPosture>()?.Take(Posture.Hunt);
			}

			IsCommanding = false;
		}

		/// <summary>Has those of a house's soldiers cheer who have nothing to do.</summary>
		public void Cheer(Player player)
		{
			foreach (var soldier in Forces(player, MissionForces.Infantry).Select(s => s.Actor))
				if (soldier.IsInWorld && soldier.IsIdle && !TeamOrders.IsDeployed(soldier))
					foreach (var cheers in soldier.TraitsImplementing<Cheers>())
						cheers.Cheer();
		}

		/// <summary>Has two houses fight each other from now on.</summary>
		public void MakeEnemies(Player one, Player other)
		{
			// What an actor sees or hides it does for its owner's allies, as they are when it comes and as they are when it goes.
			var sights = world.ActorsWithTrait<AffectsShroud>()
				.Where(s => s.Actor.IsInWorld && (s.Actor.Owner == one || s.Actor.Owner == other))
				.ToList();

			foreach (var sight in sights)
				((INotifyRemovedFromWorld)sight.Trait).RemovedFromWorld(sight.Actor);

			TurnAgainst(one, other);
			TurnAgainst(other, one);

			foreach (var sight in sights)
				((INotifyAddedToWorld)sight.Trait).AddedToWorld(sight.Actor);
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

		/// <summary>
		/// Has the houses look out from now on for anything of a house's that the player sees. A trigger that may ask about
		/// it has this done as the game begins, since one that is enabled later must know what was seen before.
		/// </summary>
		public void AwaitDiscovery(Player house)
		{
			if (!unseen.Contains(house) && !Of(house).IsDiscovered)
				unseen.Add(house);
		}

		/// <summary>
		/// Whether the player has seen something of a house's on the map since the houses began to look out for it: from the
		/// start, if a trigger may ask about it.
		/// </summary>
		public bool IsDiscovered(Player house)
		{
			return Of(house).IsDiscovered;
		}

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			foreach (var player in w.Players)
				foreach (var building in Forces(player, MissionForces.Buildings))
					Of(player).Buildings.Remember(building.Actor);

			foreach (var plan in Info.Houses)
			{
				var player = w.Players.First(p => p.InternalName == plan.Id);
				player.PlayerActor.Trait<PlayerResources>().Cash = plan.Cash;
				if (IsPersons(player))
					continue;

				// Its teams go for what their scripts name, wherever that is.
				player.Shroud.Disabled = true;
				computers.Add(new HouseComputer(Of(player), this, teams));
			}
		}

		void ITick.Tick(Actor self)
		{
			foreach (var player in world.Players)
				Of(player).Superweapons.Tick();

			for (var i = 0; i < computers.Count; i++)
			{
				computers[i].Tick();

				// Each in a tick of its own, so that the houses' looks don't add up.
				if ((world.WorldTick + i) % Info.LookInterval == 0)
					computers[i].Look();
			}

			// In every tick, as an actor that the player glimpses for a moment counts as well.
			if (unseen.Count > 0)
				LookForDiscoveries();
		}

		void LookForDiscoveries()
		{
			var human = teams.Mission.Human;
			foreach (var pair in world.ActorsWithTrait<MissionActor>())
			{
				// What counts for nothing, such as a lamp, only carries tags: a map gives it to any house, and everyone sees it
				// from the start. What is the house's as the player sees it counts, however it came to be the house's.
				var owner = pair.Actor.Owner;
				if (pair.Trait.Forces == MissionForces.None || !unseen.Contains(owner) || !pair.Trait.IsSeenBy(human))
					continue;

				Of(owner).IsDiscovered = true;
				unseen.Remove(owner);
				if (unseen.Count == 0)
					return;
			}
		}

		static void TurnAgainst(Player player, Player other)
		{
			player.AlliedPlayersMask = player.AlliedPlayersMask.Except(other.PlayerMask);
			player.EnemyPlayersMask = player.EnemyPlayersMask.Union(other.PlayerMask);
		}
	}
}
