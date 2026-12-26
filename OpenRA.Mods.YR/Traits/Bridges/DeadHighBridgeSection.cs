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
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Where a section of a high bridge has been destroyed (D-415): a bridge hut finds it, and its repair brings the",
		"section back.")]
	public class DeadHighBridgeSectionInfo : TraitInfo
	{
		[FieldLoader.Require]
		[Desc("The way that the deck leads, which the section lay across.")]
		public readonly HighBridgeWay Way = HighBridgeWay.X;

		[ActorReference]
		[FieldLoader.Require]
		[Desc("The section that a repair brings back.")]
		public readonly string RepairedActor = null;

		[Desc("The bridge type, by which a bridge hut finds its sections.")]
		public readonly string Type = HighBridgeSections.Type;

		public override object Create(ActorInitializer init) { return new DeadHighBridgeSection(init.Self, this); }
	}

	public class DeadHighBridgeSection : IBridgeSegment, INotifyAddedToWorld, INotifyRemovedFromWorld
	{
		readonly DeadHighBridgeSectionInfo info;
		readonly Actor self;
		readonly BridgeLayer bridges;
		readonly CPos[] cells;
		readonly CVec[] neighbourOffsets;

		public DeadHighBridgeSection(Actor self, DeadHighBridgeSectionInfo info)
		{
			this.self = self;
			this.info = info;
			bridges = self.World.WorldActor.Trait<BridgeLayer>();
			cells = HighBridgeSections.Cells(self.Location, info.Way);
			neighbourOffsets = HighBridgeSections.NeighbourOffsets(info.Way);
		}

		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			bridges.Add(self, cells);
		}

		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			bridges.Remove(self, cells);
		}

		void IBridgeSegment.Repair(Actor repairer)
		{
			self.World.AddFrameEndTask(w =>
			{
				if (self.Disposed)
					return;

				self.Dispose();
				w.CreateActor(info.RepairedActor, new TypeDictionary
				{
					new LocationInit(self.Location),
					new OwnerInit(self.Owner)
				});
			});
		}

		void IBridgeSegment.Demolish(Actor saboteur, BitSet<DamageType> damageTypes) { }

		string IBridgeSegment.Type => info.Type;
		DamageState IBridgeSegment.DamageState => DamageState.Dead;
		bool IBridgeSegment.Valid => self.IsInWorld;
		CVec[] IBridgeSegment.NeighbourOffsets => neighbourOffsets;
		CPos IBridgeSegment.Location => self.Location;
	}
}
