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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Makes the slaves that gather ore for this actor, lets them out and takes them back in, seeks ore for them and",
		"hands them over when the actor deploys or undeploys, as docs/design/slave-miner.md describes. Its slaves need the",
		"SlaveChild and Harvester traits; the actor needs a SlaveDock, a Refinery and, to seek ore, Transforms.")]
	public class SlaveMinerParentInfo : BaseSpawnerParentInfo, Requires<SlaveDockInfo>
	{
		[Desc("How long a slave waits after it unloads before it goes out again.")]
		public readonly int ReloadDelay = 0;

		[Desc("How near a slave must come to the actor to unload there or be taken in.")]
		public readonly WDist DockRange = WDist.FromCells(2);

		[Desc("Whether the slaves ride inside while the actor moves, and come out only while it stands still.")]
		public readonly bool CarriesSlaves = false;

		[Desc("How far an idle actor that carries its slaves looks for ore to deploy by, in cells. 0 for one that doesn't.")]
		public readonly int LongScan = 0;

		[Desc("How far a deployed actor looks for ore nearer than its own, in cells. 0 for one that doesn't.")]
		public readonly int ShortScan = 0;

		[Desc("How much nearer than its own ore, in cells, the ore within ShortScan must be before a deployed actor moves",
			"up to it.")]
		public readonly int ScanCorrection = 0;

		[Desc("How long an idle actor that carries its slaves waits before it seeks ore, and how long a deployed one's",
			"slaves may find none before it calls them in and undeploys.")]
		public readonly int KickDelay = 0;

		[Desc("The sound played where the slaves are freed.")]
		public readonly string FreeSound = null;

		public override void RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			throw new NotImplementedException();
		}

		public override object Create(ActorInitializer init) { return new SlaveMinerParent(init, this); }
	}

	public class SlaveMinerParent : BaseSpawnerParent, ITick, INotifyIdle, INotifyMoving, INotifySold, ITransformActorInitModifier
	{
		readonly Actor self;
		readonly SlaveMinerParentInfo info;

		public SlaveMinerParent(ActorInitializer init, SlaveMinerParentInfo info)
			: base(init, info)
		{
			self = init.Self;
			this.info = info;
		}

		/// <summary>How near a slave must come to unload here or be taken in.</summary>
		public WDist DockRange => info.DockRange;

		/// <summary>How long a slave waits after it unloads before it goes out again.</summary>
		public int ReloadDelay => info.ReloadDelay;

		/// <summary>
		/// Whether <paramref name="slave"/> is near enough to unload here or be taken in: within DockRange of the actor as a
		/// move to it measures range, so that a slave that such a move has brought in range counts as near enough.
		/// </summary>
		public bool IsWithinDockRange(Actor slave)
		{
			return Target.FromActor(self).IsInRange(slave.CenterPosition, info.DockRange);
		}

		/// <summary>Whether <paramref name="slave"/> is one of this actor's slaves now.</summary>
		public bool IsOwnSlave(Actor slave)
		{
			throw new NotImplementedException();
		}

		/// <summary>
		/// Whether the actor calls its slaves in now: it carries them and is moving, or is about to undeploy. A slave that
		/// is out runs <see cref="Activities.ReturnToSlaveMiner"/> while it does.
		/// </summary>
		public bool IsCallingSlavesIn => throw new NotImplementedException();

		/// <summary>Takes <paramref name="slave"/> in, out of the world, once it is within DockRange.</summary>
		public void TakeIn(Actor self, Actor slave)
		{
			throw new NotImplementedException();
		}

		/// <summary>
		/// Forgets <paramref name="slave"/>, which leaves the actor for good, as when it changes hands alone: its place is
		/// filled again after RespawnTicks.
		/// </summary>
		public void Release(Actor self, Actor slave)
		{
			throw new NotImplementedException();
		}

		/// <summary>Records that <paramref name="slave"/> looked for ore and found none, or found some.</summary>
		public void ReportSearch(Actor slave, bool foundOre)
		{
			throw new NotImplementedException();
		}

		void ITick.Tick(Actor self)
		{
			throw new NotImplementedException();
		}

		void INotifyIdle.TickIdle(Actor self)
		{
			throw new NotImplementedException();
		}

		void INotifyMoving.MovementTypeChanged(Actor self, MovementType type)
		{
			throw new NotImplementedException();
		}

		void INotifySold.Selling(Actor self)
		{
			throw new NotImplementedException();
		}

		void INotifySold.Sold(Actor self) { }

		void ITransformActorInitModifier.ModifyTransformActorInit(Actor self, TypeDictionary init)
		{
			throw new NotImplementedException();
		}

		protected override void Killed(Actor self, AttackInfo e)
		{
			throw new NotImplementedException();
		}
	}

	/// <summary>The slaves a slave miner hands to the actor it deploys or undeploys into.</summary>
	public class SlavesInit : ValueActorInit<Actor[]>, ISuppressInitExport
	{
		public SlavesInit(TraitInfo info, Actor[] value)
			: base(info, value) { }
	}
}
