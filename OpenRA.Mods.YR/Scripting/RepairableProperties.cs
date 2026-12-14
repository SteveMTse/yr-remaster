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
	public class RepairableProperties : ScriptActorProperties, Requires<RepairableInfo>
	{
		readonly IResolveOrder repairable;

		public RepairableProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			repairable = self.Trait<Repairable>();
		}

		// The engine gives scripts no way to send a ground unit to be repaired, only an aircraft.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor to a building to be repaired there, as a player does. The order is dropped when the",
			"building isn't allied or isn't one the actor can be repaired at, when the actor needs neither repair nor",
			"rearming, or when it is an aircraft, which the engine's aircraft functions send instead.")]
		public void OrderRepair(Actor building)
		{
			// A player can order an actor only to an allied building, which the order's targeter checks rather
			// than the repairable's handling of the order.
			if (!Self.Owner.IsAlliedWith(building.Owner))
				return;

			repairable.ResolveOrder(Self, new Order("Repair", Self, Target.FromActor(building), true));
		}
	}
}
