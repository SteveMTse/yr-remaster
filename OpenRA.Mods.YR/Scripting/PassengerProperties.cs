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
	[ScriptPropertyGroup("Transports")]
	public class PassengerProperties : ScriptActorProperties, Requires<PassengerInfo>
	{
		readonly IResolveOrder passenger;

		public PassengerProperties(ScriptContext context, Actor self)
			: base(context, self)
		{
			passenger = self.Trait<Passenger>();
		}

		// The engine's EnterTransport queues the boarding itself, skipping the checks a player's order passes, so a
		// script can't see which transports a player could fill with this actor.
		[ScriptActorPropertyActivity]
		[Desc("Order the actor into the transport as a player does. Unlike EnterTransport, the order is dropped",
			"when the transport isn't allied, doesn't take the actor's cargo type or has no room for it.")]
		public void OrderEnterTransport(Actor transport)
		{
			// A player can order an actor only into an allied transport, which the order's targeter checks rather
			// than the passenger's handling of the order.
			if (!Self.Owner.IsAlliedWith(transport.Owner))
				return;

			passenger.ResolveOrder(Self, new Order("EnterTransport", Self, Target.FromActor(transport), true));
		}
	}
}
