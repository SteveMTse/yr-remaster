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

using Eluant;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Garrisons")]
	public class GarrisonProperties : ScriptActorProperties, Requires<GarrisonerInfo>
	{
		public GarrisonProperties(ScriptContext context, Actor self)
			: base(context, self) { }

		// The engine's EnterTransport would put him into a neutral building without taking it, and gives up when a comrade
		// takes it first.
		[ScriptActorPropertyActivity]
		[Desc("Sends the soldier into the building, his owner's or a neutral one, as a player's order does. Nothing happens",
			"when he can't go in.")]
		public void Garrison(Actor building)
		{
			if (!building.Info.HasTraitInfo<GarrisonableInfo>())
				throw new LuaException("Garrison needs a building that soldiers can occupy.");

			var order = new Order(Garrisoner.GarrisonOrder, Self, Target.FromActor(building), true);
			if (Self.AcceptsOrder(order.OrderString))
				Self.ResolveOrder(order);
		}
	}
}
