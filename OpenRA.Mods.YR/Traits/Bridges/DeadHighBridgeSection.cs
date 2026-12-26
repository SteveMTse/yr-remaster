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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Where a section of a high bridge has been destroyed (D-415): a bridge hut finds it, and its repair brings the",
		"section back.")]
	public class DeadHighBridgeSectionInfo : TraitInfo, Requires<IOccupySpaceInfo>, IRulesetLoaded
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

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			var repaired = rules.Actors[RepairedActor].TraitInfoOrDefault<HighBridgeSectionInfo>();
			if (repaired == null || repaired.Way != Way || repaired.Type != Type)
				throw new YamlException($"{ai.Name}: {RepairedActor} must be a section of the same way and type.");
		}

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
			cells = HighBridgeSections.Cells(self.Location, info.Way).Where(self.World.Map.Tiles.Contains).ToArray();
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

		// Two repairs can reach it in one tick, from two huts or two engineers in one; only the first brings it back. Its
		// disposal waits for the end of the frame, after the second's task, so the second asks whether it is to go.
		void IBridgeSegment.Repair(Actor repairer)
		{
			self.World.AddFrameEndTask(w =>
			{
				if (self.WillDispose)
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
