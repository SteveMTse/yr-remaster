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
using OpenRA.Activities;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Walks a soldier up to a garrisonable building and into it. He gives up when he can no longer go in, as when an
	/// enemy's soldier was first, which he learns only once he sees the building. The engine's Enter would give up too
	/// when a comrade was first, since a building that changes hands is another target to it.
	/// </summary>
	public sealed class EnterGarrison : Activity
	{
		enum EnterState { Approaching, Entering, Leaving, Done }

		readonly Garrisoner garrisoner;
		readonly Passenger passenger;
		readonly IMove move;
		readonly Color? targetLineColor;
		readonly MoveCooldownHelper moveCooldownHelper;

		Target target;
		Actor building;
		EnterState state;

		public EnterGarrison(Actor self, in Target target, Color? targetLineColor)
		{
			garrisoner = self.Trait<Garrisoner>();
			passenger = self.Trait<Passenger>();
			move = self.Trait<IMove>();
			this.target = target;
			this.targetLineColor = targetLineColor;
			building = target.Actor ?? target.FrozenActor?.Actor;
			moveCooldownHelper = new MoveCooldownHelper(self.World, move as Mobile) { RetryIfDestinationBlocked = true };

			// He looks at the building on every step of the way.
			ChildHasPriority = false;
		}

		public override bool Tick(Actor self)
		{
			if (state == EnterState.Approaching)
				return Approach(self);

			if (!TickChild(self))
				return false;

			switch (state)
			{
				case EnterState.Entering:
					// He may have been stopped, or the building taken or lost, while he walked in.
					if (!IsCanceling && garrisoner.CanGarrison(self, Target.FromActor(building)))
					{
						// A building that a comrade takes is another target to the engine, which stops him halfway.
						var inside = Target.FromActor(building);
						if (self.CenterPosition != inside.Positions.ClosestToIgnoringPath(self.CenterPosition))
						{
							QueueChild(move.MoveIntoTarget(self, inside));
							return false;
						}

						self.World.AddFrameEndTask(_ =>
						{
							if (!building.IsDead)
								building.Trait<Garrisonable>().TakeIn(building, self);
						});
					}

					state = EnterState.Leaving;
					return false;

				case EnterState.Leaving:
					// Reached by one who didn't get in, and by one who did as he comes out again.
					QueueChild(move.ReturnToCell(self));
					state = EnterState.Done;
					return false;

				default:
					return true;
			}
		}

		bool Approach(Actor self)
		{
			// Cancelling the order has cancelled the walk as well.
			if (IsCanceling)
				return TickChild(self);

			UpdateTarget(self);
			if (!garrisoner.CanGarrison(self, target))
			{
				ChildActivity?.Cancel(self);
				return TickChild(self);
			}

			if (!TickChild(self))
				return false;

			var result = moveCooldownHelper.Tick(false);
			if (result != null)
				return result.Value;

			if (!move.CanEnterTargetNow(self, target))
			{
				moveCooldownHelper.NotifyMoveQueued();
				QueueChild(move.MoveToTarget(self, target));
				return false;
			}

			// Beside a building, he sees it.
			if (target.Type != TargetType.Actor || !passenger.Reserve(self, building.Trait<Cargo>()))
				return true;

			state = EnterState.Entering;
			QueueChild(move.MoveIntoTarget(self, target));
			return false;
		}

		// The building stays the target when it changes hands, and is what his owner last saw of it while he can't see it.
		void UpdateTarget(Actor self)
		{
			if (target.Type == TargetType.Invalid && building != null)
				target = Target.FromActor(building);

			target = target.Recalculate(self.Owner, out _);
			if (target.Type == TargetType.Actor)
				building = target.Actor;
		}

		protected override void OnLastRun(Actor self)
		{
			passenger.Unreserve(self);
		}

		protected override void OnActorDispose(Actor self)
		{
			passenger.Unreserve(self);
		}

		public override IEnumerable<TargetLineNode> TargetLineNodes(Actor self)
		{
			if (targetLineColor.HasValue)
				yield return new TargetLineNode(target, targetLineColor.Value);
		}
	}
}
