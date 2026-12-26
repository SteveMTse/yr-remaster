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

		[VoiceReference]
		[Desc("The voice that answers the order: the move's, which every unit that walks or drives has.")]
		public readonly string Voice = "Move";

		public override object Create(ActorInitializer init) { return new AreaGuard(init.Self, this); }
	}

	public class AreaGuard : INotifyCreated, INotifyIdle, INotifyOwnerChanged, INotifyRemovedFromWorld, IResolveOrder, IOrderVoice, ITick, ISync
	{
		public const string OrderName = "AreaGuard";

		readonly AreaGuardInfo info;
		readonly IMove move;
		AutoTarget autoTarget;
		AttackBase[] attacks;
		RejectsOrders[] rejects;

		// The stance the actor had before it began to guard, which it gets back when the guard ends.
		UnitStance stanceBefore;
		int leashTicks;

		// The world's tick before which an idle actor away from its post doesn't set off for it again: a post it can't
		// reach would otherwise have it ask for a path on every tick.
		int nextHomeTick;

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
			rejects = self.TraitsImplementing<RejectsOrders>().ToArray();
		}

		// The guard acts on its own, so it holds back while the actor refuses the player's orders, as a berserk one does.
		bool MayAct => OrderRefusal.Accepts(rejects, OrderName) && OrderRefusal.Accepts(rejects, "Move");

		void IResolveOrder.ResolveOrder(Actor self, Order order)
		{
			if (order.OrderString == OrderName)
			{
				if (order.Target.Type != TargetType.Terrain)
					return;

				// The original's guard begins where the order is given: whatever the actor was doing ends, queued or not.
				var cell = self.World.Map.Clamp(self.World.Map.CellContaining(order.Target.CenterPosition));
				if (!IsGuarding && autoTarget != null)
					stanceBefore = autoTarget.Stance;

				Post = cell;
				autoTarget?.SetStance(self, UnitStance.AttackAnything);
				self.CancelActivity();
				if (GuardPost.IsAwayFrom(self, cell))
					self.QueueActivity(move.MoveTo(cell, GuardPost.HomeRange));

				return;
			}

			// A queued order comes after the guard, which goes on until the actor falls idle there; but a loop closed in
			// waypoint mode, always queued, takes the actor's idle time, which the guard would want too.
			if (!IsGuarding || (order.Queued && order.OrderString != WaypointLoop.OrderName))
				return;

			// A stance the player chooses is the one the actor keeps.
			End(self, order.OrderString != "SetUnitStance");
		}

		string IOrderVoice.VoicePhraseForOrder(Actor self, Order order)
		{
			return order.OrderString == OrderName ? info.Voice : null;
		}

		void End(Actor self, bool restoreStance)
		{
			if (restoreStance)
				autoTarget?.SetStance(self, stanceBefore);

			Post = null;
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			if (Post is not CPos post || self.World.WorldTick < nextHomeTick || !MayAct || !GuardPost.IsAwayFrom(self, post))
				return;

			nextHomeTick = self.World.WorldTick + info.LeashInterval;
			self.QueueActivity(move.MoveTo(post, GuardPost.HomeRange));
		}

		void ITick.Tick(Actor self)
		{
			if (Post is not CPos post || --leashTicks > 0)
				return;

			leashTicks = info.LeashInterval;
			if (self.IsInWorld && MayAct && GuardPost.IsAttacking(self)
				&& GuardPost.IsTooFar(self, post, GuardPost.GuardRange(autoTarget, attacks), info.Leash))
				self.QueueActivity(false, move.MoveTo(post, GuardPost.HomeRange));
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			// The engine gives the actor its new owner's stance.
			Post = null;
		}

		// A unit that enters a transport or a building comes out somewhere else, with the guard over.
		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			if (IsGuarding)
				End(self, true);
		}
	}
}
