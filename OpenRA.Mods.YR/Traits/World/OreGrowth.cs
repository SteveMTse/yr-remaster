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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Traits;
using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("Ore grows and spreads as in the original: the map is scanned cell by cell over ScanTicks; of the cells seen, a",
		"sample grows a step denser and another sample, of dense ore, seeds a neighbour.")]
	[TraitLocation(SystemActors.World)]
	public class OreGrowthInfo : TraitInfo, Requires<IResourceLayerInfo>, IRulesetLoaded
	{
		[FieldLoader.Require]
		[Desc("The resource type that grows and spreads.")]
		public readonly string ResourceType = null;

		[Desc("How long one scan of the whole map takes, in ticks; its samples grow and spread at its end.")]
		public readonly int ScanTicks = 7500;

		[Desc("Whether ore grows denser.")]
		public readonly bool Grows = true;

		[Desc("Whether dense ore seeds a neighbouring cell.")]
		public readonly bool Spreads = true;

		[Desc("The least density of ore that seeds a neighbour.")]
		public readonly int SpreadDensity = 8;

		[Desc("The density of ore that a neighbour is seeded with.")]
		public readonly int SeedDensity = 1;

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo ai)
		{
			var resources = ai.TraitInfoOrDefault<IResourceLayerInfo>();
			if (resources == null || !resources.TryGetResourceIndex(ResourceType, out _))
				throw new YamlException($"{nameof(OreGrowth)}: the world has no resource named {ResourceType}.");

			if (ScanTicks < 1)
				throw new YamlException($"{nameof(OreGrowth)}: {nameof(ScanTicks)} must be at least 1, but was {ScanTicks}.");

			if (SpreadDensity < 1 || SeedDensity < 1)
				throw new YamlException($"{nameof(OreGrowth)}: {nameof(SpreadDensity)} and {nameof(SeedDensity)} must be at " +
					$"least 1, but were {SpreadDensity} and {SeedDensity}.");
		}

		public override object Create(ActorInitializer init) { return new OreGrowth(init.World, this); }
	}

	public class OreGrowth : IWorldLoaded, ITick, ISync
	{
		// The eight neighbours of a cell, clockwise from the north.
		static readonly CVec[] Neighbours =
		{
			new(0, -1), new(1, -1), new(1, 0), new(1, 1), new(0, 1), new(-1, 1), new(-1, 0), new(-1, -1)
		};

		readonly OreGrowthInfo info;
		readonly World world;
		IResourceLayer resources;
		int maxDensity;
		CPos[] cells;
		OreSample growing;
		OreSample spreading;

		// The cells looked at in this scan, and its ticks gone by.
		[Sync]
		int scanned;
		int scanTick;

		public OreGrowth(World world, OreGrowthInfo info)
		{
			this.world = world;
			this.info = info;
		}

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			resources = w.WorldActor.Trait<IResourceLayer>();
			maxDensity = resources.GetMaxDensity(info.ResourceType);

			var map = w.Map;
			var count = 0;
			foreach (var cell in map.AllCells)
				if (map.Contains(cell))
					count++;

			cells = new CPos[count];
			count = 0;
			foreach (var cell in map.AllCells)
				if (map.Contains(cell))
					cells[count++] = cell;

			// The original keeps half a row of the map's cells of each.
			var capacity = Math.Max(1, map.MapSize.X / 2);
			growing = new OreSample(capacity);
			spreading = new OreSample(capacity);
		}

		void ITick.Tick(Actor self)
		{
			if ((!info.Grows && !info.Spreads) || cells.Length == 0)
				return;

			var random = world.SharedRandom;
			var lookedAt = OreGrowthRules.CellsLookedAt(cells.Length, info.ScanTicks, ++scanTick);
			while (scanned < lookedAt)
				Look(cells[scanned++], random);

			if (scanTick == info.ScanTicks)
			{
				scanned = 0;
				scanTick = 0;
				GrowAndSpread(random);
			}
		}

		void Look(CPos cell, MersenneTwister random)
		{
			var content = resources.GetResource(cell);
			if (content.Type != info.ResourceType)
				return;

			if (info.Grows && OreGrowthRules.CanGrow(content.Density, maxDensity))
				growing.Offer(cell, random);

			if (info.Spreads && OreGrowthRules.CanSpread(content.Density, info.SpreadDensity))
				spreading.Offer(cell, random);
		}

		// The samples are looked at again, as ore may have been harvested since the scan saw it.
		void GrowAndSpread(MersenneTwister random)
		{
			for (var i = 0; i < growing.Count; i++)
			{
				var cell = growing[i];
				var content = resources.GetResource(cell);
				if (content.Type == info.ResourceType && OreGrowthRules.CanGrow(content.Density, maxDensity))
					resources.AddResource(info.ResourceType, cell, 1);
			}

			for (var i = 0; i < spreading.Count; i++)
			{
				var cell = spreading[i];
				var content = resources.GetResource(cell);
				if (content.Type == info.ResourceType && OreGrowthRules.CanSpread(content.Density, info.SpreadDensity))
					Seed(cell, random);
			}

			growing.Clear();
			spreading.Clear();
		}

		// The first neighbour that ore may lie on, going round from one picked at random, takes a seed.
		void Seed(CPos cell, MersenneTwister random)
		{
			var first = random.Next(Neighbours.Length);
			for (var i = 0; i < Neighbours.Length; i++)
			{
				var neighbour = cell + Neighbours[(first + i) % Neighbours.Length];
				if (resources.GetResource(neighbour).Type == null && resources.CanAddResource(info.ResourceType, neighbour, info.SeedDensity))
				{
					// The layer makes a new patch a step dense before it adds to it.
					resources.AddResource(info.ResourceType, neighbour, info.SeedDensity - 1);
					return;
				}
			}
		}
	}

	/// <summary>The cells a scan keeps of all those it offers, by the original's rule: every cell while there is room, then
	/// each with a chance that falls as more are offered, in place of one picked at random. A long scan keeps cells from
	/// all of it, slightly favouring its later ones.</summary>
	public sealed class OreSample
	{
		readonly CPos[] cells;
		int offered;

		public OreSample(int capacity)
		{
			cells = new CPos[capacity];
		}

		public int Count { get; private set; }

		public CPos this[int index] => cells[index];

		public void Offer(CPos cell, MersenneTwister random)
		{
			var roll = random.Next(offered + 1);
			offered++;
			if (!OreGrowthRules.Keeps(roll, Count))
				return;

			if (Count < cells.Length)
				cells[Count++] = cell;
			else
				cells[random.Next(Count)] = cell;
		}

		public void Clear()
		{
			Count = 0;
			offered = 0;
		}
	}

	/// <summary>The original's rules for growing ore, apart from the world, for the unit tests.</summary>
	public static class OreGrowthRules
	{
		/// <summary>How many cells a scan has looked at by the end of its given tick, spread evenly so that the last tick of
		/// the scan looks at the map's last cell, whatever the map's size.</summary>
		public static int CellsLookedAt(int cells, int scanTicks, int tick)
		{
			return (int)((long)cells * tick / scanTicks);
		}

		/// <summary>Ore grows a step until it is as dense as it gets.</summary>
		public static bool CanGrow(int density, int maxDensity)
		{
			return density > 0 && density < maxDensity;
		}

		public static bool CanSpread(int density, int spreadDensity)
		{
			return density >= spreadDensity;
		}

		/// <summary>Whether the sample keeps a cell for a roll from 0 to the number offered before it, both included: the
		/// original keeps it when the roll is no more than the number kept, so every cell is kept until the sample is full.</summary>
		public static bool Keeps(int roll, int kept)
		{
			return roll <= kept;
		}
	}
}
