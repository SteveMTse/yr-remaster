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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.Player)]
	[Desc("A cheat that keeps weapons from harming the player's units and buildings (docs/design/cheats.md).",
		"Order DevGodMode turns it on and off where the player's DeveloperMode is enabled.")]
	public class GodModeCheatInfo : TraitInfo, Requires<DeveloperModeInfo>
	{
		public override object Create(ActorInitializer init) { return new GodModeCheat(); }
	}

	public class GodModeCheat : IResolveOrder, IDamageModifier, ISync, INotifyCreated
	{
		DeveloperMode developerMode;

		/// <summary>Whether weapons spare the player's units and buildings.</summary>
		[Sync]
		public bool Enabled { get; set; }

		void INotifyCreated.Created(Actor self)
		{
			developerMode = self.Trait<DeveloperMode>();
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString != "DevGodMode" || !developerMode.Enabled)
				return;

			Enabled ^= true;
			CheatAnnouncement.Announce(self, order);
		}

		// Health takes the damage modifiers of each unit's owner, and takes them again as the unit changes hands.
		int IDamageModifier.GetDamageModifier(Actor attacker, Damage damage)
		{
			return Enabled ? 0 : 100;
		}
	}
}
