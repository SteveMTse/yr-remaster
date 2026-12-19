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

using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Detonates a weapon at the target as soon as the power is used: the genetic mutator (D-090). The owner's player",
		"fires it, as the psychic dominator's blast, so it lands whatever becomes of the building.")]
	public sealed class DetonateWeaponPowerInfo : SupportPowerInfo
	{
		[WeaponReference]
		[FieldLoader.Require]
		[Desc("The weapon to detonate.")]
		public readonly string Weapon = null;

		public WeaponInfo WeaponInfo { get; private set; }

		public override object Create(ActorInitializer init) { return new DetonateWeaponPower(init.Self, this); }

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			WeaponInfo = PowerWeapon.Find(rules, ai, Weapon);
			base.RulesetLoaded(rules, ai);
		}
	}

	public sealed class DetonateWeaponPower : SupportPower
	{
		readonly DetonateWeaponPowerInfo info;

		public DetonateWeaponPower(Actor self, DetonateWeaponPowerInfo info)
			: base(self, info)
		{
			this.info = info;
		}

		public override void Activate(Actor self, Order order, SupportPowerManager manager)
		{
			base.Activate(self, order, manager);

			var target = order.Target.CenterPosition;
			var firedBy = self.Owner.PlayerActor;

			// The owner's player fires the weapon, so the blast lands whatever becomes of the building during the tick,
			// and the killer of whatever it kills is that player.
			self.World.AddFrameEndTask(w =>
			{
				PlayLaunchSounds();
				info.WeaponInfo.Impact(Target.FromPos(target), firedBy);
			});
		}
	}
}
