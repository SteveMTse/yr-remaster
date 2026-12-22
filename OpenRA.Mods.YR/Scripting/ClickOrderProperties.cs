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
	[ScriptPropertyGroup("General")]
	public class ClickOrderProperties : ScriptActorProperties
	{
		public ClickOrderProperties(ScriptContext context, Actor self)
			: base(context, self) { }

		// Scripts give orders through functions of their own, which bypass the priorities by which a player's click
		// picks one of the orders that could apply: a test map checks that pick through this.
		[Desc("The name of the order that a player's plain click on the given actor would give this actor: of the orders",
			"that can target it, the one of highest priority, or the first of those of equal priority, or nil when none can.")]
		public string ClickOrderFor(Actor target)
		{
			return Pick(Target.FromActor(target), out _)?.OrderID;
		}

		// A script's own orders draw no order line, and the psychic sensor goes by those lines (D-097): a test map gives
		// a player's order here, resolved as the world resolves it. Every client's script gives the same order at the
		// same tick, so the order never needs to cross the network.
		[Desc("Gives this actor the order that a player's plain click on the given actor would give it, resolved as the",
			"world resolves a player's order, and returns the order's name; nil, giving nothing, when no order can target",
			"the actor or the actor refuses the order a player or a bot would give.")]
		public string ClickOn(Actor target)
		{
			var clicked = Target.FromActor(target);
			var targeter = Pick(clicked, out var issuer);
			var order = targeter != null ? issuer.IssueOrder(Self, targeter, clicked, false) : null;
			if (order == null || !Self.AcceptsOrder(order.OrderString))
				return null;

			Self.ResolveOrder(order);
			return order.OrderString;
		}

		// Of the orders that can target the target, the one of highest priority, or the first of those of equal priority.
		IOrderTargeter Pick(in Target target, out IIssueOrder pickedIssuer)
		{
			IOrderTargeter picked = null;
			pickedIssuer = null;
			foreach (var issuer in Self.TraitsImplementing<IIssueOrder>())
			{
				foreach (var order in issuer.Orders)
				{
					if (picked != null && order.OrderPriority <= picked.OrderPriority)
						continue;

					var modifiers = TargetModifiers.None;
					string cursor = null;
					if (order.CanTarget(Self, target, ref modifiers, ref cursor))
					{
						picked = order;
						pickedIssuer = issuer;
					}
				}
			}

			return picked;
		}

		// Scripts' orders bypass the check the world makes of every order a player or a bot gives, so a test map asks it
		// here whether the actor would take one.
		[Desc("Whether the actor takes an order of the given name from a player or a bot, as the world's check of their",
			"orders decides: false while a trait such as RejectsOrders turns the order away.")]
		public bool AcceptsOrder(string order)
		{
			return Self.AcceptsOrder(order);
		}
	}
}
