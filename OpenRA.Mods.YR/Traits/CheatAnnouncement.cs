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

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>Tells every player in the chat that a cheat of ours was used, as the engine's developer mode does.</summary>
	static class CheatAnnouncement
	{
		[FluentReference("cheat", "player", "suffix")]
		const string CheatUsed = "notification-cheat-used";

		public static void Announce(Actor self, Order order)
		{
			TextNotificationsManager.Debug(FluentProvider.GetMessage(CheatUsed,
				"cheat", order.OrderString,
				"player", self.Owner.ResolvedPlayerName,
				"suffix", ""));
		}
	}
}
