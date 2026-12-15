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

using System;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("A slave of a SlaveMinerParent: it gathers ore for its miner while it has one, and goes free as ordinary",
		"infantry when the miner is destroyed or sold, or when it changes hands alone, as docs/design/slave-miner.md",
		"describes. AllowOwnerChange must be set: a slave that changes hands alone leaves its miner instead of dying.")]
	public class SlaveChildInfo : BaseSpawnerChildInfo
	{
		[GrantedConditionReference]
		[FieldLoader.Require]
		[Desc("The condition granted while the slave has a miner. Its Harvester and dock client require it.")]
		public readonly string EnslavedCondition = null;

		public override object Create(ActorInitializer init) { return new SlaveChild(this); }
	}

	public class SlaveChild : BaseSpawnerChild, INotifyIdle, INotifyOwnerChanged
	{
		public SlaveChild(SlaveChildInfo info)
			: base(info) { }

		/// <summary>The miner the slave gathers for, or null once it is free.</summary>
		public SlaveMinerParent Miner => throw new NotImplementedException();

		public override void LinkParent(Actor self, Actor parent, BaseSpawnerParent spawnerParent)
		{
			throw new NotImplementedException();
		}

		/// <summary>
		/// Frees the slave to <paramref name="newOwner"/> as ordinary infantry: it gives up its harvesting and its load, and
		/// no longer has a miner.
		/// </summary>
		public void Free(Actor self, Player newOwner)
		{
			throw new NotImplementedException();
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			throw new NotImplementedException();
		}

		void INotifyOwnerChanged.OnOwnerChanged(Actor self, Player oldOwner, Player newOwner)
		{
			throw new NotImplementedException();
		}
	}
}
