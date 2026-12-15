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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The dock of a slave miner: it takes its own slaves only, any number at once, as soon as each comes within the",
		"miner's DockRange, following it while it moves, and has each wait ReloadDelay after it unloads, as",
		"docs/design/slave-miner.md describes.")]
	public class SlaveDockInfo : DockHostInfo, Requires<SlaveMinerParentInfo>
	{
		public override object Create(ActorInitializer init) { return new SlaveDock(init.Self, this); }
	}

	public class SlaveDock : DockHost
	{
		SlaveMinerParent miner;

		public SlaveDock(Actor self, SlaveDockInfo info)
			: base(self, info) { }

		protected override void Created(Actor self)
		{
			base.Created(self);
			miner = self.Trait<SlaveMinerParent>();
		}

		// Every slave of the miner may dock at once: the queue limit is for clients that unload one after another.
		public override bool IsDockingPossible(Actor clientActor, IDockClient client, bool ignoreReservations = false)
		{
			return !IsTraitDisabled && miner.IsOwnSlave(clientActor);
		}

		// As the base reserves, without its queue limit, for the same reason.
		public override bool Reserve(Actor self, DockClientManager client)
		{
			if (ReservedDockClients.Contains(client))
				return false;

			ReservedDockClients.Add(client);
			client.ReserveHost(self, this);
			return true;
		}

		// The base moves a client onto the dock's own cell and facing, which a moving miner never holds still for.
		public override bool QueueMoveActivity(Activity moveToDockActivity, Actor self, Actor clientActor, DockClientManager client,
			MoveCooldownHelper moveCooldownHelper)
		{
			if (miner.IsWithinDockRange(clientActor))
				return false;

			// The move paths again whenever the miner's cell changes.
			moveCooldownHelper.NotifyMoveQueued();
			moveToDockActivity.QueueChild(clientActor.Trait<IMove>().MoveWithinRange(Target.FromActor(self), miner.DockRange));
			return true;
		}

		public override void QueueDockActivity(Activity moveToDockActivity, Actor self, Actor clientActor, DockClientManager client)
		{
			base.QueueDockActivity(moveToDockActivity, self, clientActor, client);
			if (miner.ReloadDelay > 0)
				moveToDockActivity.QueueChild(new Wait(miner.ReloadDelay));
		}

		// The engine's dock sequence goes on unloading into a host that has been disabled, so a held miner would still take
		// a load: the slaves bound for it stop, and dock again once it takes loads.
		protected override void TraitDisabled(Actor self)
		{
			foreach (var slave in miner.Slaves())
				if (slave.IsInWorld && slave.Trait<DockClientManager>().ReservedHostActor == self)
					slave.CancelActivity();

			base.TraitDisabled(self);
		}
	}
}
