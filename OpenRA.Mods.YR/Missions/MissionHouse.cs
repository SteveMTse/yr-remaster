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
	/// <summary>One of a mission's houses: what the map plans for it, and what the triggers have made of that since.</summary>
	public sealed class MissionHouse
	{
		public readonly Player Player;
		public readonly MissionHouseInfo Info;
		public readonly HouseBuildings Buildings;
		public readonly HouseSuperweapons Superweapons;

		public MissionHouse(Player player, MissionHouseInfo info, HouseSuperweapons superweapons, MissionTeams teams)
		{
			Player = player;
			Info = info;
			Buildings = new HouseBuildings(player, teams);
			Superweapons = superweapons;
			Produces = info.Produces;
		}

		/// <summary>Whether it builds units and buildings by itself.</summary>
		public bool Produces { get; set; }

		/// <summary>Whether it makes teams by itself, for the mission's AI triggers.</summary>
		public bool MakesTeams { get; set; }

		/// <summary>Whether a trigger sold its base, so that all that it has, or gets from then on, hunts for enemies.</summary>
		public bool IsHunting { get; set; }

		/// <summary>The cell that a trigger made its base's middle, or null for the middle of its buildings.</summary>
		public CPos? BaseCenter { get; set; }

		/// <summary>The cell that a trigger has its superweapons aim at, or null if it picks their targets itself.</summary>
		public CPos? PreferredTarget { get; set; }

		/// <summary>The kind of thing that a trigger has its superweapons aim at; none for the dearest building.</summary>
		public AttackTarget PreferredKind { get; set; } = AttackTarget.None;

		/// <summary>
		/// Whether the player has discovered something of this house's since the mission began. Only a house that a trigger
		/// may ask about is looked out for.
		/// </summary>
		public bool IsDiscovered { get; internal set; }
	}
}
