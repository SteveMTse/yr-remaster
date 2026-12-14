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

using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Activities;
using OpenRA.Traits;

namespace OpenRA.Mods.RA2.Traits
{
	[Desc("When returning to a refinery to deliver resources, this actor will teleport if possible.")]
	public sealed class ChronoResourceDeliveryInfo : TraitInfo, Requires<HarvesterInfo>, Requires<DockClientManagerInfo>
	{
		[Desc("The number of ticks between each check to see if we can teleport to the refinery.")]
		public readonly int CheckTeleportDelay = 10;

		[Desc("Image used for the teleport effects. Defaults to the actor's type.")]
		public readonly string Image = null;

		[Desc("Sequence used for the effect played where the harvester jumped from.")]
		[SequenceReference("Image", allowNullImage: true)]
		public readonly string WarpInSequence = null;

		[Desc("Sequence used for the effect played where the harvester jumped to.")]
		[SequenceReference("Image", allowNullImage: true)]
		public readonly string WarpOutSequence = null;

		[Desc("Palette to render the warp in/out sprites in.")]
		[PaletteReference]
		public readonly string Palette = "effect";

		[Desc("Sound played where the harvester jumped from.")]
		public readonly string WarpInSound = null;

		[Desc("Sound where the harvester jumped to.")]
		public readonly string WarpOutSound = null;

		public override object Create(ActorInitializer init) { return new ChronoResourceDelivery(this); }
	}

	public sealed class ChronoResourceDelivery : INotifyCreated, INotifyHarvestAction, INotifyDockClientMoving, ITick
	{
		readonly ChronoResourceDeliveryInfo info;

		IPositionable positionable;
		Mobile mobile;
		DockClientManager dockClient;
		CPos? destination;
		Actor dockHostActor;
		IDockHost dockHost;
		int ticksTillCheck;

		public ChronoResourceDelivery(ChronoResourceDeliveryInfo info)
		{
			this.info = info;
		}

		void INotifyCreated.Created(Actor self)
		{
			positionable = self.Trait<IPositionable>();
			mobile = self.TraitOrDefault<Mobile>();
			dockClient = self.Trait<DockClientManager>();
		}

		void ITick.Tick(Actor self)
		{
			if (!destination.HasValue)
				return;

			// The jump stands in for the drive to the refinery, so it waits whenever the drive would: while the
			// miner can't move, as while it is held frozen.
			if (mobile != null && (mobile.IsTraitDisabled || mobile.IsTraitPaused))
				return;

			if (ticksTillCheck <= 0)
			{
				ticksTillCheck = info.CheckTeleportDelay;

				TeleportIfPossible(self);
			}
			else
				ticksTillCheck--;
		}

		void INotifyHarvestAction.Harvested(Actor self, string resourceType) { }

		void INotifyHarvestAction.MovingToResources(Actor self, CPos targetCell)
		{
			Reset();
		}

		void INotifyHarvestAction.MovementCancelled(Actor self)
		{
			Reset();
		}

		void INotifyDockClientMoving.MovingToDock(Actor self, Actor hostActor, IDockHost host)
		{
			var targetCell = self.World.Map.CellContaining(host.DockPosition);
			if (destination != null && destination.Value != targetCell)
				ticksTillCheck = 0;

			dockHostActor = hostActor;
			dockHost = host;
			destination = targetCell;
		}

		void INotifyDockClientMoving.MovementCancelled(Actor self)
		{
			Reset();
		}

		void TeleportIfPossible(Actor self)
		{
			// We're already here; no need to interfere.
			if (self.Location == destination.Value)
			{
				Reset();
				return;
			}

			// The refinery may have been destroyed, put up for sale or captured by an enemy since the
			// trip began. Don't jump there. Start the delivery again instead: the harvester's own dock
			// activity keeps waiting for a captured refinery, while a new one picks a refinery we can
			// still use. forceEnter skips the load check, so a player's order to dock empty stands.
			if (!dockHost.IsEnabledAndInWorld || !dockClient.CanDockAt(dockHostActor, dockHost, forceEnter: true, ignoreOccupancy: true))
			{
				self.CancelActivity();
				self.QueueActivity(new FindAndDeliverResources(self));
				Reset();

				// The engine may pick a refinery being sold again; wait before checking it once more.
				ticksTillCheck = info.CheckTeleportDelay;
				return;
			}

			if (!positionable.CanEnterCell(destination.Value))
				return;

			// Cancelling the current activity calls Reset, so keep the target first.
			var cell = destination.Value;
			var hostActor = dockHostActor;
			var host = dockHost;

			self.CancelActivity();
			self.QueueActivity(new ChronoResourceTeleport(self, cell, info));

			// The cancel dropped the harvester's own activities: dock here, then go back to harvesting.
			self.QueueActivity(new MoveToDock(self, hostActor, host));
			self.QueueActivity(new FindAndDeliverResources(self));
			Reset();
		}

		void Reset()
		{
			ticksTillCheck = 0;
			destination = null;
			dockHostActor = null;
			dockHost = null;
		}
	}
}
