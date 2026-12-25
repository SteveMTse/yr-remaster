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
			return ClickOrders.Pick(Self, Target.FromActor(target), TargetModifiers.None, out _)?.OrderID;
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
			return ClickOrders.Give(Self, Target.FromActor(target), queued);
		}

		[Desc("Gives this actor the order that a player's click on the given cell would give it, as ClickOn does.")]
		public string ClickAt(CPos cell, bool queued = false)
		{
			return ClickOrders.Give(Self, Target.FromCell(Self.World, cell), queued);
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

		// Setting the script's Stance changes how the actor stands without an order, which is what a mission goes by.
		[Desc("Gives this actor the order that a player's stance button gives, resolved as the world resolves a player's",
			"order: how it treats the enemies that it meets.")]
		public void PressStance(string stance)
		{
			// As the engine's Stance setter reads a name: any case, and an unknown one is the script's mistake.
			if (!Enum<UnitStance>.TryParse(stance, true, out var unitStance))
				throw new LuaException($"Unknown stance type '{stance}'");

			var order = new Order("SetUnitStance", Self, false) { ExtraData = (uint)unitStance };
			if (Self.AcceptsOrder(order.OrderString))
				Self.ResolveOrder(order);
		}

		[Desc("Selects this actor and nothing else, as a player's click does. Only for the player at this machine.")]
		public void Select()
		{
			Self.World.Selection.Combine(Self.World, new[] { Self }, false, true);
		}

		[Desc("Adds this actor to what is selected, as a player's box drawn with Shift held does: one already selected",
			"stays so. Only for the player at this machine.")]
		public void AddToSelection()
		{
			Self.World.Selection.Combine(Self.World, new[] { Self }, true, false);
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

		[Desc("Gives this actor the order that the original's guard area key gives, to guard the given cell, resolved as",
			"the world resolves a player's order. False, giving nothing, when the actor refuses the order or can't guard.")]
		public bool OrderGuardArea(CPos cell)
		{
			var order = new Order(AreaGuard.OrderName, Self, Target.FromCell(Self.World, cell), false);
			if (!Self.Info.HasTraitInfo<AreaGuardInfo>() || !Self.AcceptsOrder(order.OrderString))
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
