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
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	[ScriptPropertyGroup("Movement")]
	public class GrindableProperties : ScriptActorProperties, Requires<GrindableInfo>
	{
		readonly IResolveOrder grindable;

		public GrindableProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			grindable = self.Trait<Grindable>();
		}

		[ScriptActorPropertyActivity]
		[Desc("Order the actor into a grinder, as a player does. The order is dropped when the actor isn't one the grinder",
			"takes in now.")]
		public void OrderGrind(Actor grinder)
		{
			// A player can order the actor only into a grinder that takes it in, which the order's targeter checks rather
			// than the grindable's handling of the order.
			var trait = grinder.TraitOrDefault<Grinder>();
			if (trait == null || !trait.Accepts(grinder, Self))
				return;

			grindable.ResolveOrder(Self, new Order(Grindable.GrindOrder, Self, Target.FromActor(grinder), true));
		}
	}
}
