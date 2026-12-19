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

using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	/// <summary>
	/// Orders a unit to a building to be repaired there, as a player does, for the scripting properties of both kinds of
	/// repairable unit.
	/// </summary>
	static class RepairOrders
	{
		public static void Issue(Actor self, IResolveOrder repairable, string orderName, Actor building)
		{
			// A player can order a unit only to an allied building, which the order's targeter checks rather than
			// the repairable's handling of the order.
			if (!self.Owner.IsAlliedWith(building.Owner))
				return;

			repairable.ResolveOrder(self, new Order(orderName, self, Target.FromActor(building), true));
		}
	}
}
