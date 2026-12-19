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

using OpenRA.Mods.Common.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class RepairableNearProperties : ScriptActorProperties, Requires<RepairableNearInfo>
	{
		readonly IResolveOrder repairable;

		public RepairableNearProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			repairable = self.Trait<RepairableNear>();
		}

		// The engine gives scripts no way to send a unit to be repaired beside a building.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor to a building to be repaired beside it, as a player does. The order is dropped when",
			"the building isn't allied or isn't one the actor can be repaired at, or when the actor is undamaged.")]
		public void OrderRepair(Actor building)
		{
			RepairOrders.Issue(Self, repairable, "RepairNear", building);
		}
	}
}
