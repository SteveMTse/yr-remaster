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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The original's guard area: on the order `" + AreaGuard.OrderName + "` the actor takes the order's cell as its post, attacks",
		"any enemy that comes near, follows one a little beyond and walks back; one that can't attack by itself only keeps",
		"its post. Any other order ends it.")]
	public class AreaGuardInfo : TraitInfo, Requires<IMoveInfo>, NotBefore<AutoTargetInfo>, NotBefore<MissionPostureInfo>
	{
		[Desc("How much farther than it looks for enemies the actor follows one from its post.")]
		public readonly WDist Leash = WDist.FromCells(1);

		[Desc("The ticks between two looks at how far from its post the actor has followed an enemy.")]
		public readonly int LeashInterval = 25;

		public override object Create(ActorInitializer init) { return new AreaGuard(init.Self, this); }
	}

	public class AreaGuard : INotifyCreated, INotifyIdle, INotifyOwnerChanged, IResolveOrder, ITick, ISync
	{
		public const string OrderName = "AreaGuard";

		readonly AreaGuardInfo info;
		readonly IMove move;
		AutoTarget autoTarget;
		AttackBase[] attacks;

		// The stance the actor had before it began to guard, which it gets back when the guard ends.
		UnitStance stanceBefore;
		int leashTicks;

		public AreaGuard(Actor self, AreaGuardInfo info)
		{
			this.info = info;
			move = self.Trait<IMove>();
		}

		/// <summary>The cell the actor guards, while it guards one.</summary>
		public CPos? Post { get; private set; }

		[Sync]
		public bool IsGuarding => Post != null;

		void INotifyCreated.Created(Actor self)
		{
			autoTarget = self.TraitOrDefault<AutoTarget>();
			attacks = self.TraitsImplementing<AttackBase>().ToArray();
		}

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString == OrderName)
			{
				var cell = self.World.Map.CellContaining(order.Target.CenterPosition);
				if (!IsGuarding && autoTarget != null)
					stanceBefore = autoTarget.Stance;

				Post = cell;
				autoTarget?.SetStance(self, UnitStance.AttackAnything);
				if (GuardPost.IsAwayFrom(self, cell))
					self.QueueActivity(order.Queued, move.MoveTo(cell, GuardPost.HomeRange));

				return;
			}

			// A queued order comes after the guard, which goes on until the actor falls idle there.
			if (!IsGuarding || order.Queued)
				return;

			// A stance the player chooses is the one the actor keeps.
			if (order.OrderString != "SetUnitStance")
				autoTarget?.SetStance(self, stanceBefore);

			Post = null;
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (Post is CPos post && GuardPost.IsAwayFrom(self, post))
				self.QueueActivity(move.MoveTo(post, GuardPost.HomeRange));
		}

		void ITick.Tick(Actor self)
		{
			if (Post is not CPos post || --leashTicks > 0)
				return;

			leashTicks = info.LeashInterval;
			if (self.IsInWorld && GuardPost.IsAttacking(self)
				&& GuardPost.IsTooFar(self, post, GuardPost.GuardRange(autoTarget, attacks), info.Leash))
				self.QueueActivity(false, move.MoveTo(post, GuardPost.HomeRange));
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// The engine gives the actor its new owner's stance.
			Post = null;
		}
	}
}
