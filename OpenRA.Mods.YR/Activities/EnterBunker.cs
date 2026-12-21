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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Drives a vehicle into a tank bunker (docs/design/tank-bunker.md): next to the bunker, which it then reserves, from
	/// there to the bunker's centre, where it turns to the bunker's facing and is taken in. It gives up if the bunker can
	/// no longer take it, and backs out to its cell if that happens, or it is cancelled, once it has started in.
	/// </summary>
	public sealed class EnterBunker : Activity
	{
		enum EnterState { Approaching, Entering, Turning, BackingOut }

		readonly Actor bunker;
		readonly TankBunker tankBunker;
		readonly Bunkerable bunkerable;
		readonly Mobile mobile;
		readonly Target target;
		readonly Color? targetLineColor;
		readonly MoveCooldownHelper moveCooldownHelper;

		EnterState state;
		bool reserved;

		public EnterBunker(Actor self, Actor bunker, Color? targetLineColor)
		{
			this.bunker = bunker;
			this.targetLineColor = targetLineColor;
			tankBunker = bunker.TraitOrDefault<TankBunker>();
			bunkerable = self.Trait<Bunkerable>();
			mobile = self.Trait<Mobile>();
			target = Target.FromActor(bunker);
			moveCooldownHelper = new MoveCooldownHelper(self.World, mobile) { RetryIfDestinationBlocked = true };
		}

		public override bool Tick(Actor self)
		{
			switch (state)
			{
				case EnterState.Approaching:
					return Approach(self);

				case EnterState.Entering:
				case EnterState.Turning:
					// The bunker may have died, been sold or been taken while the vehicle drove in, and a canceled
					// vehicle must not stay half inside.
					if (IsCanceling || !tankBunker.CanTake(bunker, self))
					{
						BackOut(self);
						return false;
					}

					if (state == EnterState.Entering)
					{
						state = EnterState.Turning;
						QueueChild(new Turn(self, tankBunker.Info.Facing));
						return false;
					}

					bunkerable.TakeIn(self, bunker);
					return true;

				default:
					// The vehicle has backed out onto its cell.
					return true;
			}
		}

		bool Approach(Actor self)
		{
			if (IsCanceling || tankBunker == null || bunkerable.Bunker == bunker)
				return true;

			// A bunker that changed hands is another target, even once it is back with the owner it had.
			if (target.Type != TargetType.Actor)
				return true;

			if (bunkerable.Bunker != null)
			{
				QueueChild(new LeaveBunker(self, bunkerable, true, target.CenterPosition));
				return false;
			}

			if (!tankBunker.CanTake(bunker, self))
				return true;

			var result = moveCooldownHelper.Tick(false);
			if (result != null)
				return result.Value;

			if (!mobile.CanEnterTargetNow(self, target))
			{
				moveCooldownHelper.NotifyMoveQueued();
				QueueChild(mobile.MoveToTarget(self, target, null, targetLineColor));
				return false;
			}

			if (!tankBunker.Reserve(bunker, self))
				return true;

			// A move into the target turns the vehicle towards the bunker's centre before it drives there, where a drag
			// would slide it in sideways.
			reserved = true;
			state = EnterState.Entering;
			QueueChild(mobile.MoveIntoTarget(self, Target.FromPos(bunker.CenterPosition)));
			return false;
		}

		protected override void OnLastRun(Actor self)
		{
			Unreserve(self);
		}

		protected override void OnActorDispose(Actor self)
		{
			Unreserve(self);
		}

		public override IEnumerable<TargetLineNode> TargetLineNodes(Actor self)
		{
			if (targetLineColor.HasValue)
				yield return new TargetLineNode(target, targetLineColor.Value);
		}

		void BackOut(Actor self)
		{
			Unreserve(self);
			state = EnterState.BackingOut;
			QueueChild(mobile.ReturnToCell(self));
		}

		void Unreserve(Actor self)
		{
			if (!reserved)
				return;

			tankBunker.Unreserve(self);
			reserved = false;
		}
	}
}
