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
	[Desc("Claims the resources of the cell the unit stands on, which keeps the harvesters of its owner and of their",
		"allies from going for them. Needs ResourceClaimLayer on the world actor.")]
	public class ClaimsResourcesUnderInfo : TraitInfo, Requires<MobileInfo>
	{
		public override object Create(ActorInitializer init) { return new ClaimsResourcesUnder(init.Self); }
	}

	// A harvester searches again from the cell of the dock it last unloaded at, and may go for resources there that it
	// can reach only by nudging aside a unit that stands on them. A riding slave miner is such a dock: a slave that
	// nudged it would set it moving, and a miner that moves calls every slave in.
	public class ClaimsResourcesUnder : ITick, INotifyAddedToWorld, INotifyRemovedFromWorld
	{
		readonly ResourceClaimLayer claimLayer;
		CPos? claimedCell;

		public ClaimsResourcesUnder(Actor self)
		{
			claimLayer = self.World.WorldActor.Trait<ResourceClaimLayer>();
		}

		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			ClaimCellUnder(self);
		}

		// The claim follows the actor from cell to cell. Where an ally has claimed the cell first, as a harvester on its
		// way to it does, the claim is tried again each tick.
		void ITick.Tick(Actor self)
		{
			if (self.IsInWorld)
				ClaimCellUnder(self);
		}

		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			claimLayer.RemoveClaim(self);
			claimedCell = null;
		}

		void ClaimCellUnder(Actor self)
		{
			var cell = self.Location;
			if (cell == claimedCell)
				return;

			// A claim that fails leaves the last one in place, on a cell the actor has left.
			if (claimLayer.TryClaimCell(self, cell))
				claimedCell = cell;
			else
			{
				claimLayer.RemoveClaim(self);
				claimedCell = null;
			}
		}
	}
}
