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
	/// <summary>The buildings that the map gave one house, and those that the mission's triggers have it put up.</summary>
	public sealed class HouseBuildings
	{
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

		/// <summary>
		/// Gives the house a building at once, unless another one stands there. Whoever it would shut in is moved aside.
		/// </summary>
		public void PutUp(string type, CPos cell, Action<Actor> onBuilt = null)
		{
			player.World.AddFrameEndTask(w =>
			{
				var tiles = w.Map.Rules.Actors[type].TraitInfo<BuildingInfo>().Tiles(cell).ToArray();
				if (tiles.Any(w.WorldActor.Trait<BuildingInfluence>().AnyBuildingAt))
					return;

				var building = w.CreateActor(type, new TypeDictionary
				{
					new LocationInit(cell),
					new OwnerInit(player),
					new FactionInit(player.Faction.InternalName),
				});

				foreach (var unit in tiles.SelectMany(w.ActorMap.GetActorsAt).Distinct().ToArray())
				{
					var mobile = unit.TraitOrDefault<Mobile>();
					if (mobile != null && !mobile.CanEnterCell(unit.Location, unit, BlockedByActor.Immovable))
						teams.SetDown(unit, cell);
				}

				onBuilt?.Invoke(building);
			});
		}
	}
}
