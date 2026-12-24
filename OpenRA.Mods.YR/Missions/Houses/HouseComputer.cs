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

using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Does by itself what a person would: plays a house that nobody plays, as far as the mission's rules and its triggers
	/// want it to.
	/// </summary>
	public sealed class HouseComputer
	{
		readonly MissionHouse house;
		readonly MissionHouses houses;
		readonly HouseBase construction;
		readonly HouseUnits units;
		readonly HouseRepairs repairs;
		readonly HouseAITriggers aiTriggers;

		public HouseComputer(MissionHouse house, MissionHouses houses, MissionTeams teams)
		{
			this.house = house;
			this.houses = houses;

			var factories = new HouseFactories(house.Player, teams.Mission.Census);
			construction = new HouseBase(house, factories, teams.Mission);
			units = new HouseUnits(house, factories, teams);
			repairs = new HouseRepairs(house, houses);
			aiTriggers = new HouseAITriggers(house, houses, teams);
		}

		/// <summary>Lets a tick go by for what the house is about.</summary>
		public void Tick()
		{
			aiTriggers.Review();
			if (house.MakesTeams)
				aiTriggers.Tick();

			construction.Tick();
			units.Tick();
		}

		/// <summary>Looks about for what there is to do.</summary>
		public void Look()
		{
			if (house.Produces)
			{
				construction.Look();
				units.Look();
			}

			if (house.Info.RepairsBuildings || house.Info.SellsBuildings)
				repairs.Look();

			if (house.Info.FiresSuperweapons)
				FireSuperweapons();
		}

		void FireSuperweapons()
		{
			foreach (var name in houses.Info.FiredSuperweapons)
				if (house.Superweapons.IsCharged(name, 100) && TargetOfSuperweapons() is CPos target)
					house.Superweapons.Fire(name, target);
		}

		/// <summary>
		/// The cell that a trigger set; else the enemy's dearest thing of the kind that a trigger prefers; else the enemy's
		/// dearest building. Null if there is none.
		/// </summary>
		CPos? TargetOfSuperweapons()
		{
			if (house.PreferredTarget != null)
				return house.PreferredTarget;

			var enemy = houses.Enemy(house.Player);
			if (enemy == null)
				return null;

			var kind = house.PreferredKind;
			var dearest = (kind != AttackTarget.None ? Quarries.Dearest(houses, house.Player, enemy, kind) : null)
				?? Quarries.Dearest(houses, house.Player, enemy, AttackTarget.Buildings);

			return dearest?.World.Map.CellContaining(dearest.CenterPosition);
		}
	}
}
