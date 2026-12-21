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

using System.Collections.Generic;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The superweapons of one house, by the original's names: how far they are charged, and their firing.</summary>
	public sealed class HouseSuperweapons
	{
		/// <summary>How long a trigger has a superweapon take to charge, whenever the house gets it.</summary>
		sealed class Recharge
		{
			public readonly string Order;
			public readonly int Ticks;

			public Recharge(string order, int ticks)
			{
				Order = order;
				Ticks = ticks;
			}

			/// <summary>The weapon that takes so long already; null before the house has one.</summary>
			public SupportPowerInstance Weapon { get; set; }
		}

		readonly Player player;
		readonly IReadOnlyDictionary<string, SupportPowerInstance> weapons;
		readonly IReadOnlyDictionary<string, string> orders;
		readonly List<Recharge> recharges = new();

		/// <summary>
		/// The superweapons among the <paramref name="weapons"/> that a player has, by order, of which
		/// <paramref name="orders"/> holds the one for each of the original's names.
		/// </summary>
		public HouseSuperweapons(Player player, IReadOnlyDictionary<string, SupportPowerInstance> weapons,
			IReadOnlyDictionary<string, string> orders)
		{
			this.player = player;
			this.weapons = weapons;
			this.orders = orders;
		}

		/// <summary>Sets how far a superweapon is charged. Does nothing if the house hasn't got it.</summary>
		public void SetCharge(string name, int percent)
		{
			if (weapons.TryGetValue(orders[name], out var weapon))
				weapon.RemainingTicks = weapon.TotalTicks * (100 - percent) / 100;
		}

		/// <summary>Sets how long a superweapon takes to charge. A charge that is under way takes no longer than before.</summary>
		public void SetRecharge(string name, int ticks)
		{
			var recharge = new Recharge(orders[name], ticks);
			recharges.RemoveAll(r => r.Order == recharge.Order);
			recharges.Add(recharge);
			if (!weapons.TryGetValue(recharge.Order, out var weapon))
				return;

			recharge.Weapon = weapon;
			weapon.TotalTicks = ticks;
		}

		/// <summary>Whether the house has a superweapon that is charged so far, of a hundred.</summary>
		public bool IsCharged(string name, int percent)
		{
			return orders.TryGetValue(name, out var order) && weapons.TryGetValue(order, out var weapon) && weapon.Active
				&& weapon.RemainingTicks * 100L <= weapon.TotalTicks * (100L - percent);
		}

		/// <summary>
		/// Fires a superweapon at a cell; one that moves units takes those around <paramref name="source"/> there. Does nothing
		/// while it isn't ready.
		/// </summary>
		public void Fire(string name, CPos target, CPos source = default)
		{
			var order = orders[name];
			if (weapons.TryGetValue(order, out var weapon))
				weapon.Activate(new Order(order, player.PlayerActor, Target.FromCell(player.World, target), false)
				{
					ExtraLocation = source
				});
		}

		/// <summary>Looks for superweapons that the house got since, for the first time or again.</summary>
		public void Tick()
		{
			foreach (var recharge in recharges)
			{
				if (!weapons.TryGetValue(recharge.Order, out var weapon) || weapon == recharge.Weapon)
					continue;

				recharge.Weapon = weapon;
				weapon.TotalTicks = recharge.Ticks;

				// A new one has its whole charge before it, unless its rules have it ready at once.
				if (weapon.RemainingTicks > 0)
					weapon.RemainingTicks = recharge.Ticks;
			}
		}
	}
}
