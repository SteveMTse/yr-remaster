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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// A slave's top-level activity while it has a miner, as docs/design/slave-miner.md describes: it gathers ore with the
	/// engine's FindAndDeliverResources and tells its miner whether it found any, and rides back in with
	/// <see cref="ReturnToSlaveMiner"/> while the miner calls its slaves in. It ends once the slave has no miner.
	/// </summary>
	public sealed class SlaveHarvest : Activity
	{
		readonly SlaveChild slave;
		FindAndDeliverResources harvesting;

		// The miner the slave last told whether it found ore, and what it told. A miner not told yet, as when this activity
		// begins or once a transform has handed the slave to the miner's other form, is told at once: it may hold an old
		// answer or none.
		SlaveMinerParent toldMiner;
		bool toldLack;

		public SlaveHarvest(Actor self)
		{
			slave = self.Trait<SlaveChild>();

			// Tick runs alongside the child, so that the slave answers its miner's call at once.
			ChildHasPriority = false;
		}

		public override bool Tick(Actor self)
		{
			var miner = slave.Miner;
			if (IsCanceling || miner == null)
			{
				ChildActivity?.Cancel(self);
				var done = TickChild(self);

				// The engine's dock sequence, cancelled as the slave unloads, ends by queueing the engine's own search for ore,
				// which never ends, so the slave would never be idle and back at this activity. A freed slave's ends at once.
				if (done && miner != null && NextActivity is FindAndDeliverResources)
					Cancel(self);

				return done;
			}

			if (miner.IsCallingSlavesIn && harvesting != null)
			{
				harvesting.Cancel(self);
				harvesting = null;
			}

			var childDone = TickChild(self);
			if (harvesting != null)
				ReportChange(self, miner);

			if (!childDone)
				return false;

			harvesting = null;
			if (miner.IsCallingSlavesIn)
				QueueChild(new ReturnToSlaveMiner(self, slave.Parent, miner));
			else
			{
				harvesting = new FindAndDeliverResources(self);
				QueueChild(harvesting);
			}

			// The slave works until it is freed or taken in, which cancels its activities.
			return false;
		}

		// A new FindAndDeliverResources searches on its first tick, which TickChild has just run, so the value is never stale.
		void ReportChange(Actor self, SlaveMinerParent miner)
		{
			var lack = harvesting.LastSearchFailed;
			if (miner == toldMiner && lack == toldLack)
				return;

			toldMiner = miner;
			toldLack = lack;
			miner.ReportSearch(self, !lack);
		}
	}
}
