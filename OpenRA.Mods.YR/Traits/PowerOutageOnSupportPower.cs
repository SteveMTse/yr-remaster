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
	[Desc("Blacks out the owner's power for a while whenever one of this actor's support powers is used.")]
	public class PowerOutageOnSupportPowerInfo : ConditionalTraitInfo
	{
		[Desc("How long the owner's power stays out, in ticks.")]
		public readonly int Duration = 500;

		public override object Create(ActorInitializer init) => new PowerOutageOnSupportPower(init.Self, this);
	}

	public class PowerOutageOnSupportPower : ConditionalTrait<PowerOutageOnSupportPowerInfo>, INotifySupportPower, INotifyOwnerChanged
	{
		PowerManager playerPower;

		public PowerOutageOnSupportPower(Actor self, PowerOutageOnSupportPowerInfo info)
			: base(info)
		{
			playerPower = self.Owner.PlayerActor.Trait<PowerManager>();
		}

		void INotifySupportPower.Charged(Actor self) { }

		void INotifySupportPower.Activated(Actor self)
		{
			if (!IsTraitDisabled)
				playerPower.TriggerPowerOutage(Info.Duration);
		}

		// The outage follows the building's owner, as the engine's InfiltrateForPowerOutage does: once captured, the
		// building blacks out its new owner's power.
		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			playerPower = newOwner.PlayerActor.Trait<PowerManager>();
		}
	}
}
