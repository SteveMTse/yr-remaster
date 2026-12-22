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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Has a computer's house repair its buildings while it has money, and sell those that are nearly lost and that it
	/// doesn't repair, as far as its plan has it do either.
	/// </summary>
	public sealed class HouseRepairs
	{
		readonly MissionHouse house;
		readonly MissionHouses houses;
		readonly PlayerResources resources;

		public HouseRepairs(MissionHouse house, MissionHouses houses)
		{
			this.house = house;
			this.houses = houses;
			resources = house.Player.PlayerActor.Trait<PlayerResources>();
		}

		public void Look()
		{
			var repairs = house.Info.RepairsBuildings && resources.GetCashAndResources() > 0;
			foreach (var building in houses.Forces(house.Player, MissionForces.Buildings).ToArray())
			{
				var damage = building.Actor.GetDamageState();
				var repairable = building.Trait.MayBeRepaired ? building.Actor.TraitOrDefault<RepairableBuilding>() : null;
				if (repairs && damage > DamageState.Undamaged && repairable != null)
					Repair(building.Actor, repairable);
				else if (house.Info.SellsBuildings && damage == DamageState.Critical && CanSpare(building))
					building.Actor.TraitOrDefault<Sellable>()?.Sell(building.Actor);
			}
		}

		void Repair(Actor building, RepairableBuilding repairable)
		{
			// A second call would end the repair that is under way.
			if (!repairable.Repairers.Contains(house.Player))
				repairable.RepairBuilding(building, house.Player);
		}

		/// <summary>Not its construction yard, nor a building that one of the mission's triggers waits for.</summary>
		static bool CanSpare(TraitPair<MissionActor> building)
		{
			return building.Trait.MayBeSold && building.Trait.Tag == null && !building.Actor.Info.HasTraitInfo<BaseBuildingInfo>();
		}
	}
}
