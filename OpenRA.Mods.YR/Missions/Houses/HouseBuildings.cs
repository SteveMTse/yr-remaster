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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The buildings that the map gave one house, and those that it puts up, by itself or for a trigger.</summary>
	public sealed class HouseBuildings
	{
		/// <summary>How far from its own place a building may go up that has no room there.</summary>
		const int NearbyCells = 10;

		sealed class StartingBuilding
		{
			public readonly string Type;
			public readonly CPos Cell;

			/// <summary>The building, which may be gone.</summary>
			public Actor Building;

			public StartingBuilding(Actor building)
			{
				Type = building.Info.Name;
				Cell = building.Location;
				Building = building;
			}
		}

		readonly Player player;
		readonly MissionTeams teams;
		readonly List<StartingBuilding> given = new();

		public HouseBuildings(Player player, MissionTeams teams)
		{
			this.player = player;
			this.teams = teams;
		}

		/// <summary>Tells the house of a building that the map gave it.</summary>
		public void Remember(Actor building)
		{
			given.Add(new StartingBuilding(building));
		}

		/// <summary>
		/// Makes whole each building that the map gave the house, and puts up again what is gone. One that another house has
		/// taken stays that one's.
		/// </summary>
		public void Restore()
		{
			foreach (var start in given)
			{
				var building = start.Building;
				if (building.IsDead || !building.IsInWorld)
					PutUp(start.Type, start.Cell, b => start.Building = b);
				else if (building.Owner == player)
					building.InflictDamage(building, new Damage(-building.Trait<IHealth>().MaxHP));
			}
		}

		/// <summary>Whether a building of a type stands at a cell, whoever has it.</summary>
		public bool Stands(string type, CPos cell)
		{
			return TilesOf(type, cell).SelectMany(player.World.WorldActor.Trait<BuildingInfluence>().GetBuildingsAt)
				.Any(b => b.Info.Name == type && b.Location == cell);
		}

		/// <summary>
		/// Whether nothing is where a building would stand but units of the house's own, which <see cref="TryClear"/> has step
		/// aside.
		/// </summary>
		public bool MayClear(string type, CPos cell)
		{
			return HasRoomFor(type, cell) && UnitsOn(TilesOf(type, cell)).All(u => u.Owner == player);
		}

		/// <summary>
		/// Has the house's own units step aside that stand where a building is to come. Returns whether nobody is in the way.
		/// </summary>
		public bool TryClear(string type, CPos cell)
		{
			var tiles = TilesOf(type, cell).ToList();

			// Not as orders, which would end what the units do by themselves.
			foreach (var order in AIUtils.ClearBlockersOrders(tiles, player).ToArray())
			{
				// Who is deployed can't move, and never ends an activity that has it do so.
				if (TeamOrders.PackUp(order.Subject))
					continue;

				var aside = player.World.Map.CellContaining(order.Target.CenterPosition);
				order.Subject.QueueActivity(order.Subject.Trait<IMove>().MoveTo(aside, 0));
			}

			return !UnitsOn(tiles).Any();
		}

		/// <summary>
		/// The nearest cell to another, within a range of it, at which a building of a type can stand now; null if none can.
		/// </summary>
		public CPos? NearestPlace(string type, CPos cell, int range = NearbyCells)
		{
			var world = player.World;
			var building = world.Map.Rules.Actors[type];
			return world.Map.FindTilesInCircle(cell, range)
				.Where(c => world.CanPlaceBuilding(c, building, building.TraitInfo<BuildingInfo>(), null))
				.Select(c => (CPos?)c)
				.FirstOrDefault();
		}

		/// <summary>
		/// Gives the house a building at once, unless another one stands there or it would stand off the map. Whoever
		/// it would shut in is moved aside.
		/// </summary>
		public void PutUp(string type, CPos cell, Action<Actor> onBuilt = null)
		{
			player.World.AddFrameEndTask(w =>
			{
				if (!HasRoomFor(type, cell))
					return;

				var building = w.CreateActor(type, new TypeDictionary
				{
					new LocationInit(cell),
					new OwnerInit(player),
					new FactionInit(player.Faction.InternalName),
				});

				foreach (var unit in TilesOf(type, cell).SelectMany(w.ActorMap.GetActorsAt).Distinct().ToArray())
				{
					var mobile = unit.TraitOrDefault<Mobile>();
					if (mobile != null && !mobile.CanEnterCell(unit.Location, unit, BlockedByActor.Immovable))
						teams.SetDown(unit, cell);
				}

				onBuilt?.Invoke(building);
			});
		}

		/// <summary>Whether a building of a type would stand wholly on the map, where no other one stands.</summary>
		bool HasRoomFor(string type, CPos cell)
		{
			// A plan may put a building off the map, where the engine can't keep one: there is no room there, so that
			// the house puts it up nearby or gives it up.
			var world = player.World;
			var influence = world.WorldActor.Trait<BuildingInfluence>();
			return TilesOf(type, cell).All(tile => world.Map.Contains(tile) && !influence.AnyBuildingAt(tile));
		}

		IEnumerable<Actor> UnitsOn(IEnumerable<CPos> tiles)
		{
			return tiles.SelectMany(player.World.ActorMap.GetActorsAt).Where(a => a.Info.HasTraitInfo<IMoveInfo>());
		}

		IEnumerable<CPos> TilesOf(string type, CPos cell)
		{
			return player.World.Map.Rules.Actors[type].TraitInfo<BuildingInfo>().Tiles(cell);
		}
	}
}
