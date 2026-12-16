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
		readonly IResourceLayer resourceLayer;
		CPos? claimedCell;

		public ClaimsResourcesUnder(Actor self)
		{
			claimLayer = self.World.WorldActor.Trait<ResourceClaimLayer>();
			resourceLayer = self.World.WorldActor.TraitOrDefault<IResourceLayer>();
		}

		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			ClaimCellUnder(self);
		}

		// The actor claims a cell that holds resources as it comes to the cell, or as resources turn up there later, and keeps
		// the claim until it leaves the cell or the world. Where an ally has claimed the cell first, as a harvester on its way
		// to it does, the claim is tried again each tick.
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

			// The claim layer keeps an entry for every cell ever claimed, so only a cell that holds resources is claimed, as
			// only such cells are a harvester's. A claim that fails leaves the last one in place, on a cell the actor has
			// left.
			if (resourceLayer != null && resourceLayer.GetResource(cell).Type != null && claimLayer.TryClaimCell(self, cell))
				claimedCell = cell;
			else if (claimedCell != null)
			{
				claimLayer.RemoveClaim(self);
				claimedCell = null;
			}
		}
	}
}
