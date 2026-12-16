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

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// The activity a slave miner's seek ends with, which deploys the miner. It deploys only where the seek's move took the
	/// miner, since one that stopped short would deploy where no slave may reach the ore, and an order queued behind the
	/// seek takes over from it, before the deploy or as the miner turns to deploy. It marks the deploy as the seek's only
	/// while it runs the transform itself, so that a deploy called off as the miner turns to deploy, and any later one,
	/// are not the seek's.
	/// </summary>
	public sealed class DeployAtSeekSite : Activity
	{
		readonly CPos site;
		readonly Transforms transforms;
		readonly SlaveMinerParent parent;
		bool deploying;

		public DeployAtSeekSite(CPos site, Transforms transforms, SlaveMinerParent parent)
		{
			this.site = site;
			this.transforms = transforms;
			this.parent = parent;

			// The activity ticks the transform itself, so that it can call the transform off for an order queued behind it
			// before the transform replaces the miner, which would lose the order.
			ChildHasPriority = false;
		}

		public override bool Tick(Actor self)
		{
			if (deploying)
			{
				// A transform that can no longer be called off, as once a make animation has begun, goes ahead all the same.
				if (NextActivity != null && !IsCanceling)
					Cancel(self, true);

				return TickChild(self);
			}

			// An order already waiting takes over before the deploy begins: a transform with no turn to make can replace the miner
			// within the tick it begins, too soon to be called off.
			if (IsCanceling || self.Location != site || NextActivity != null)
				return true;

			deploying = true;
			parent.MarkSeekDeploy(true);
			QueueChild(transforms.GetTransformActivity());
			return false;
		}

		protected override void OnLastRun(Actor self)
		{
			// A transform reads the mark as it makes the new actor, in a task at the end of the tick in which it runs, so
			// the mark goes at the end of that tick too, after the transform's task, whether the transform ran or was
			// called off.
			if (deploying)
				self.World.AddFrameEndTask(_ => parent.MarkSeekDeploy(false));
		}
	}
}
