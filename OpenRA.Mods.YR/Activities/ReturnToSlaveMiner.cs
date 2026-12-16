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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes a slave back into its miner, which may be on the move: it follows the miner as the engine's MoveWithinRange
	/// does, re-pathing whenever the miner's cell changes, and is taken in once within the miner's DockRange. It ends
	/// without being taken in if the miner is gone, stops calling its slaves in or is no longer the slave's.
	/// </summary>
	public sealed class ReturnToSlaveMiner : Activity
	{
		readonly Actor minerActor;
		readonly SlaveMinerParent miner;
		readonly IMove move;
		readonly MoveCooldownHelper moveCooldownHelper;

		public ReturnToSlaveMiner(Actor self, Actor minerActor, SlaveMinerParent miner)
		{
			this.minerActor = minerActor;
			this.miner = miner;
			move = self.Trait<IMove>();
			moveCooldownHelper = new MoveCooldownHelper(self.World, move as Mobile) { RetryIfDestinationBlocked = true };

			// Tick runs alongside the move, so that the walk ends as soon as the miner no longer calls its slaves in.
			ChildHasPriority = false;
		}

		public override bool Tick(Actor self)
		{
			// The move ends its current step before the walk ends.
			if (IsCanceling)
				return TickChild(self);

			if (minerActor.IsDead || !minerActor.IsInWorld || !miner.IsCallingSlavesIn || !miner.IsOwnSlave(self))
			{
				ChildActivity?.Cancel(self);
				return TickChild(self);
			}

			// The move stops once in range, so the slave is measured only when it has stopped.
			if (!TickChild(self))
				return false;

			if (miner.IsWithinDockRange(self))
			{
				miner.TakeIn(minerActor, self);
				return true;
			}

			var result = moveCooldownHelper.Tick(false);
			if (result != null)
				return result.Value;

			moveCooldownHelper.NotifyMoveQueued();
			QueueChild(move.MoveWithinRange(Target.FromActor(minerActor), miner.DockRange));
			return false;
		}
	}
}
