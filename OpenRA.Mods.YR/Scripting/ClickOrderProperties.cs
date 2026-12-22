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
			return Pick(Target.FromActor(target), TargetModifiers.None, out _)?.OrderID;
		}

		// A test map can't give the orders a player gives. A trait's answer to one, such as Bunkerable's to a move,
		// would go untested, and so would what goes by an order's line, which a script's own order doesn't draw: the
		// psychic sensor does (D-097). These give one here, resolved as the world resolves a player's. Every client's
		// script gives the same order at the same tick, so the order never needs to cross the network.
		[Desc("Gives this actor the order that a player's click on the given actor would give it, resolved as the world",
			"resolves a player's order, and returns the order's name; nil, giving nothing, when no order can target the",
			"actor or the actor refuses the order a player or a bot would give. A queued click, made with the key that",
			"queues orders held, waits for the orders before it.")]
		public string ClickOn(Actor target, bool queued = false)
		{
			return Click(Target.FromActor(target), queued);
		}

		[Desc("Gives this actor the order that a player's click on the given cell would give it, as ClickOn does.")]
		public string ClickAt(CPos cell, bool queued = false)
		{
			return Click(Target.FromCell(Self.World, cell), queued);
		}

		string Click(in Target target, bool queued)
		{
			var targeter = Pick(target, queued ? TargetModifiers.ForceQueue : TargetModifiers.None, out var issuer);
			var order = targeter != null ? issuer.IssueOrder(Self, targeter, target, queued) : null;
			if (order == null || !Self.AcceptsOrder(order.OrderString))
				return null;

			Self.ResolveOrder(order);
			return order.OrderString;
		}

		// Of the orders that can target the target, the one of highest priority, or the first of those of equal priority.
		IOrderTargeter Pick(in Target target, TargetModifiers clickModifiers, out IIssueOrder pickedIssuer)
		{
			IOrderTargeter picked = null;
			pickedIssuer = null;
			foreach (var issuer in Self.TraitsImplementing<IIssueOrder>())
			{
				foreach (var order in issuer.Orders)
				{
					if (picked != null && order.OrderPriority <= picked.OrderPriority)
						continue;

					var modifiers = clickModifiers;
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

		// The script's Stop only cancels the actor's activities, and a turreted attack goes on firing at its target: a
		// player's stop key gives the order to which the attack traits answer by dropping their targets too.
		[Desc("Gives this actor the order that a player's stop key gives, resolved as the world resolves a player's",
			"order: its activities end and its attacks drop their targets. Nothing, when the actor refuses the order.")]
		public void PressStop()
		{
			var order = new Order("Stop", Self, false);
			if (Self.AcceptsOrder(order.OrderString))
				Self.ResolveOrder(order);
		}

		// The script's own Guard only has the actor follow and gives no order, to which a trait such as Bunkerable would
		// answer.
		[Desc("Gives this actor the order that a player gives with the guard command and a click on the given actor,",
			"resolved as the world resolves a player's order. False, giving nothing, when the actor refuses the order.")]
		public bool OrderGuard(Actor target)
		{
			var order = new Order("Guard", Self, Target.FromActor(target), false);
			if (!Self.AcceptsOrder(order.OrderString))
				return false;

			Self.ResolveOrder(order);
			return true;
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
