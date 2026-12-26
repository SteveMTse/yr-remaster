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
	[Desc("A step of a high bridge's deck that can be destroyed, and repaired from a bridge hut (D-415). Destroyed, it takes",
		"the deck over its cells away, and what stood on them falls with it, and its dead actor takes its place.")]
	public class HighBridgeSectionInfo : TraitInfo, Requires<IHealthInfo>, Requires<IOccupySpaceInfo>, IRulesetLoaded
	{
		[FieldLoader.Require]
		[Desc("The way that the deck leads, which the section lies across.")]
		public readonly HighBridgeWay Way = HighBridgeWay.X;

		[ActorReference]
		[FieldLoader.Require]
		[Desc("The actor that takes the section's place when it is destroyed.")]
		public readonly string DeadActor = null;

		[Desc("The bridge type, by which a bridge hut finds its sections.")]
		public readonly string Type = HighBridgeSections.Type;

		[Desc("The types of damage that kill what stands on the section as it falls.")]
		public readonly BitSet<DamageType> DamageTypes = default;

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			var dead = rules.Actors[DeadActor].TraitInfoOrDefault<DeadHighBridgeSectionInfo>();
			if (dead == null || dead.Way != Way || dead.Type != Type)
				throw new YamlException($"{ai.Name}: {DeadActor} must be a dead section of the same way and type.");
		}

		public override object Create(ActorInitializer init) { return new HighBridgeSection(init.Self, this); }
	}

	public class HighBridgeSection : IBridgeSegment, INotifyAddedToWorld, INotifyRemovedFromWorld, INotifyKilled
	{
		readonly HighBridgeSectionInfo info;
		readonly Actor self;
		readonly IHealth health;
		readonly BridgeLayer bridges;

		// A map whose decks all lead nowhere has their pieces but no layer for them.
		readonly ElevatedBridgeLayer deck;
		readonly CPos[] cells;
		readonly CVec[] neighbourOffsets;

		public HighBridgeSection(Actor self, HighBridgeSectionInfo info)
		{
			this.self = self;
			this.info = info;
			health = self.Trait<IHealth>();
			bridges = self.World.WorldActor.Trait<BridgeLayer>();
			deck = self.World.WorldActor.TraitOrDefault<ElevatedBridgeLayer>();
			cells = HighBridgeSections.Cells(self.Location, info.Way).Where(self.World.Map.Tiles.Contains).ToArray();
			neighbourOffsets = HighBridgeSections.NeighbourOffsets(info.Way);
		}

		void INotifyAddedToWorld.AddedToWorld(Actor self)
		{
			bridges.Add(self, cells);
			deck?.SetDestroyed(cells, false);
		}

		// The deck over it goes with it, whether it dies, leaving a dead section to repair, or a script takes it away.
		void INotifyRemovedFromWorld.RemovedFromWorld(Actor self)
		{
			bridges.Remove(self, cells);
			if (!self.World.Disposing)
				deck?.SetDestroyed(cells, true);
		}

		void INotifyKilled.Killed(Actor self, AttackInfo e)
		{
			if (deck != null)
				KillWhatStandsOnIt(e.Attacker);

			var owner = self.Owner;
			var location = self.Location;
			self.World.AddFrameEndTask(w => w.CreateActor(info.DeadActor, new TypeDictionary
			{
				new LocationInit(location),
				new OwnerInit(owner)
			}));
		}

		void KillWhatStandsOnIt(Actor attacker)
		{
			foreach (var cell in cells)
			{
				var onDeck = new CPos(cell.X, cell.Y, CustomMovementLayerType.ElevatedBridge);
				foreach (var actor in self.World.ActorMap.GetActorsAt(onDeck).ToArray())
					actor.Kill(attacker, info.DamageTypes);
			}
		}

		void IBridgeSegment.Repair(Actor repairer)
		{
			health.InflictDamage(self, repairer, new Damage(-health.MaxHP), true);
		}

		void IBridgeSegment.Demolish(Actor saboteur, BitSet<DamageType> damageTypes)
		{
			self.World.AddFrameEndTask(w =>
			{
				if (!self.IsDead)
					self.Kill(saboteur, damageTypes);
			});
		}

		string IBridgeSegment.Type => info.Type;
		DamageState IBridgeSegment.DamageState => self.GetDamageState();
		bool IBridgeSegment.Valid => self.IsInWorld;
		CVec[] IBridgeSegment.NeighbourOffsets => neighbourOffsets;
		CPos IBridgeSegment.Location => self.Location;
	}

	/// <summary>Where a section of a high bridge lies: the middle of its deck's row across, as the map's overlay has it.</summary>
	public static class HighBridgeSections
	{
		public const string Type = "HighBridge";

		/// <summary>The cells that a section lies across, as the deck is three cells wide.</summary>
		public static CPos[] Cells(CPos middle, HighBridgeWay way)
		{
			var across = way == HighBridgeWay.X ? new CVec(0, 1) : new CVec(1, 0);
			return new[] { middle - across, middle, middle + across };
		}

		/// <summary>Where the sections before and after this one lie, along the deck.</summary>
		public static CVec[] NeighbourOffsets(HighBridgeWay way)
		{
			var along = HighBridgeDecks.Along(way);
			return new[] { -along, along };
		}
	}
}
