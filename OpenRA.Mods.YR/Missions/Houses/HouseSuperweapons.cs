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

using System;
using System.Collections.Generic;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The superweapons of one house, by the original's names: how far they are charged, and their firing.</summary>
	public sealed class HouseSuperweapons
	{
		readonly Player player;
		readonly IReadOnlyDictionary<string, string> orders;

		// By order. A house may get the weapon, or get it again, after a trigger said how long it takes to charge.
		readonly List<(string Order, int Ticks)> recharges = new();

		public HouseSuperweapons(Player player, IReadOnlyDictionary<string, string> orders)
		{
			this.player = player;
			this.orders = orders;
		}

		/// <summary>Sets how far a superweapon is charged. Does nothing if the house hasn't got it.</summary>
		public void SetCharge(string name, int percent)
		{
			if (TryGet(orders[name], out var weapon))
				weapon.RemainingTicks = weapon.TotalTicks * (100 - percent) / 100;
		}

		/// <summary>Sets how long a superweapon takes to charge. A charge that is under way takes no longer than before.</summary>
		public void SetRecharge(string name, int ticks)
		{
			var order = orders[name];
			recharges.RemoveAll(r => r.Order == order);
			recharges.Add((order, ticks));
			Apply(order, ticks);
		}

		/// <summary>Whether the house has a superweapon that is charged so far, of a hundred.</summary>
		public bool IsCharged(string name, int percent)
		{
			return orders.TryGetValue(name, out var order) && TryGet(order, out var weapon) && weapon.Active
				&& weapon.RemainingTicks * 100L <= weapon.TotalTicks * (100L - percent);
		}

		/// <summary>Fires a superweapon at a cell. Does nothing while it isn't ready.</summary>
		public void Fire(string name, CPos target)
		{
			var order = orders[name];
			if (TryGet(order, out var weapon))
				weapon.Activate(new Order(order, player.PlayerActor, Target.FromCell(player.World, target), false));
		}

		public void Tick()
		{
			foreach (var (order, ticks) in recharges)
				Apply(order, ticks);
		}

		void Apply(string order, int ticks)
		{
			if (!TryGet(order, out var weapon) || weapon.TotalTicks == ticks)
				return;

			weapon.TotalTicks = ticks;
			weapon.RemainingTicks = Math.Min(weapon.RemainingTicks, ticks);
		}

		bool TryGet(string order, out SupportPowerInstance weapon)
		{
			return player.PlayerActor.Trait<SupportPowerManager>().Powers.TryGetValue(order, out weapon);
		}
	}
}
