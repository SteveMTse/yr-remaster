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
	[Desc("A cheat that wins a mission at once, as its triggers would win it (docs/design/cheats.md).",
		"Order DevWinMission wins where the player's DeveloperMode is enabled and the world has MissionGoals.")]
	public class WinMissionCheatInfo : TraitInfo, Requires<DeveloperModeInfo>
	{
		public override object Create(ActorInitializer init) { return new WinMissionCheat(); }
	}

	public class WinMissionCheat : IResolveOrder, INotifyCreated
	{
		DeveloperMode developerMode;
		MissionGoals goals;

		/// <summary>Whether the game is a mission with goals, which the cheat can win.</summary>
		public bool IsMission => goals != null;

		void INotifyCreated.Created(Actor self)
		{
			developerMode = self.Trait<DeveloperMode>();

			// The world creates the players after its own actor.
			goals = self.World.WorldActor.TraitOrDefault<MissionGoals>();
		}

		/// <summary>Ends the mission, won; nothing if it has ended already.</summary>
		public void Win()
		{
			goals?.End(true);
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString != "DevWinMission" || !developerMode.Enabled || !IsMission
				|| self.Owner.WinState != WinState.Undefined)
				return;

			CheatAnnouncement.Announce(self, order);
			Win();
		}
	}
}
