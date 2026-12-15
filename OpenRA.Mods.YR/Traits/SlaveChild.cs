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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("A slave of a SlaveMinerParent: it gathers ore for its miner while it has one, and goes free as ordinary",
		"infantry when the miner is destroyed or sold, or when it changes hands alone, as docs/design/slave-miner.md",
		"describes. A slave that changes hands alone leaves its miner, whatever AllowOwnerChange says.")]
	public class SlaveChildInfo : BaseSpawnerChildInfo, Requires<HarvesterInfo>
	{
		[GrantedConditionReference]
		[FieldLoader.Require]
		[Desc("The condition granted while the slave has a miner. Its Harvester and dock client require it.")]
		public readonly string EnslavedCondition = null;

		public override object Create(ActorInitializer init) { return new SlaveChild(this); }
	}

	public class SlaveChild : BaseSpawnerChild, INotifyIdle, INotifyOwnerChanged
	{
		readonly SlaveChildInfo info;
		int enslavedToken = Actor.InvalidConditionToken;

		public SlaveChild(SlaveChildInfo info)
			: base(info)
		{
			this.info = info;
		}

		/// <summary>The miner the slave gathers for, or null once it is free.</summary>
		public SlaveMinerParent Miner { get; private set; }

		public override void LinkParent(Actor self, Actor parent, BaseSpawnerParent spawnerParent)
		{
			base.LinkParent(self, parent, spawnerParent);
			Miner = spawnerParent as SlaveMinerParent;

			// The slave's Harvester and dock client require the condition, so it lasts exactly as long as the bond: a miner
			// that relinks its slave, as after a transform, keeps the grant it has.
			if (Miner != null && enslavedToken == Actor.InvalidConditionToken)
				enslavedToken = self.GrantCondition(info.EnslavedCondition);
			else if (Miner == null && enslavedToken != Actor.InvalidConditionToken)
				enslavedToken = self.RevokeCondition(enslavedToken);
		}

		void Unlink(Actor self)
		{
			LinkParent(self, null, null);
			self.CancelActivity();

			// A disabled harvester keeps its load, which would slow the soldier and show it carrying ore for good.
			var resourceTypes = self.Info.TraitInfo<HarvesterInfo>().Resources;
			foreach (var store in self.TraitsImplementing<IStoresResources>())
				foreach (var resourceType in resourceTypes)
					store.RemoveResource(resourceType, store.ContentsSum);
		}

		/// <summary>
		/// Frees the slave to <paramref name="newOwner"/> as ordinary infantry: it gives up its harvesting and its load, and
		/// no longer has a miner.
		/// </summary>
		public void Free(Actor self, Player newOwner)
		{
			// A slave freed already has no miner to leave.
			if (Miner == null)
				return;

			Unlink(self);
			if (self.Owner != newOwner)
				self.ChangeOwner(newOwner);
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			// An enslaved slave goes back to work whenever it is idle, after a player's order too.
			if (Miner == null)
				return;

			self.QueueActivity(new SlaveHarvest(self));
		}

		// Replaces the base's handling, which kills a child that changes hands without its parent.
		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			if (Miner == null)
				return;

			// It has followed its miner to the new owner.
			if (Parent.Owner == newOwner)
				return;

			// It has changed hands alone, as by mind control. The miner forgets it while the slave still knows its miner.
			Miner.Release(Parent, self);
			Unlink(self);
		}
	}
}
