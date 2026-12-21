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

using OpenRA.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Goes to where the unit's weapon reaches a place and fires one salvo at it. The engine's own attack on bare ground never
	/// ends, since nothing falls there.
	/// </summary>
	public sealed class FireSalvo : Activity
	{
		readonly AttackBase attack;
		readonly Target target;
		readonly MissionActor gunner;
		int salvosBefore;

		public FireSalvo(Actor self, AttackBase attack, in Target target)
		{
			this.attack = attack;
			this.target = target;
			gunner = self.Trait<MissionActor>();
			ChildHasPriority = false;
		}

		protected override void OnFirstRun(Actor self)
		{
			salvosBefore = gunner.Salvos;
			QueueChild(attack.GetAttackActivity(self, AttackSource.Default, target, true, true));
		}

		public override bool Tick(Actor self)
		{
			// Without being told to stop, a turret would go on firing at what its unit was sent for.
			if (!IsCanceling && gunner.Salvos > salvosBefore)
				attack.OnStopOrder(self);

			return TickChild(self);
		}
	}
}
