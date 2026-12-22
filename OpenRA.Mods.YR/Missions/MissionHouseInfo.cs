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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>What a mission's rules say of one house, which is a player of the map.</summary>
	public sealed class MissionHouseInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[Desc("What the house has to spend as the mission starts.")]
		public readonly int Cash = 0;

		[Desc("Whether the house's units, while nobody orders them about, go for enemies near them.")]
		public readonly bool GuardsArea = false;

		public MissionHouseInfo(string id)
		{
			Id = id;
		}
	}
}
