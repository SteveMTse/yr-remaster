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
using OpenRA.Mods.YR.Traits;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class BunkerableProperties : ScriptActorProperties, Requires<BunkerableInfo>
	{
		readonly Bunkerable bunkerable;

		public BunkerableProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			bunkerable = self.Trait<Bunkerable>();
		}

		[ScriptActorPropertyActivity]
		[Desc("Order the vehicle into the tank bunker, as a player does, to fire from it with the bonuses of being inside.",
			"The order is dropped when the bunker can't take the vehicle now.")]
		public void EnterBunker(Actor bunker)
		{
			if (bunker == null || !bunker.Info.HasTraitInfo<TankBunkerInfo>())
				throw new LuaException("EnterBunker needs a tank bunker.");

			// As a player's order, after which the vehicle's moves leave it inside until an order takes it out.
			var order = new Order(Bunkerable.EnterBunkerOrder, Self, Target.FromActor(bunker), true);
			((IResolveOrder)bunkerable).ResolveOrder(Self, order);
		}

		[ScriptActorPropertyActivity]
		[Desc("Leave the tank bunker the vehicle is in, if any, and drive out of the bunker's cells to the nearest cell",
			"the vehicle can stand on.")]
		public void LeaveBunker()
		{
			Self.QueueActivity(bunkerable.DriveOut(Self));
		}

		[Desc("The tank bunker the vehicle is in, or nil.")]
		public Actor Bunker => bunkerable.Bunker;
	}

	[ScriptPropertyGroup("General")]
	public class TankBunkerProperties : ScriptActorProperties, Requires<TankBunkerInfo>
	{
		readonly TankBunker bunker;

		public TankBunkerProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			bunker = self.Trait<TankBunker>();
		}

		[Desc("The vehicle inside this tank bunker, or nil.")]
		public Actor Occupant => bunker.Occupant;
	}
}
