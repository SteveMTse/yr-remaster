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

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class OreGrowthTest
	{
		// A scan takes ScanTicks whatever the map's size, so the imported rate means the same on every map.
		[TestCase(1000, 50)]
		[TestCase(1001, 50)]
		[TestCase(14000, 7500)]
		[TestCase(50, 50)]
		[TestCase(10, 50)]
		[TestCase(0, 50)]
		public void AScanLooksAtEveryCellOnceInItsTicks(int cells, int scanTicks)
		{
			var looked = 0;
			for (var tick = 1; tick <= scanTicks; tick++)
			{
				var lookedAt = OreGrowthRules.CellsLookedAt(cells, scanTicks, tick);
				Assert.That(lookedAt, Is.GreaterThanOrEqualTo(looked));
				Assert.That(lookedAt - looked, Is.LessThanOrEqualTo(cells / scanTicks + 1));
				looked = lookedAt;
			}

			Assert.That(looked, Is.EqualTo(cells));
		}

		[Test]
		public void AHugeMapDoesNotOverflow()
		{
			Assert.That(OreGrowthRules.CellsLookedAt(int.MaxValue, 7500, 7500), Is.EqualTo(int.MaxValue));
		}

		[TestCase(0, false)]
		[TestCase(1, true)]
		[TestCase(11, true)]
		[TestCase(12, false)]
		public void OreGrowsUntilItIsFull(int density, bool grows)
		{
			Assert.That(OreGrowthRules.CanGrow(density, 12), Is.EqualTo(grows));
		}

		[TestCase(7, false)]
		[TestCase(8, true)]
		[TestCase(12, true)]
		public void DenseOreSpreads(int density, bool spreads)
		{
			Assert.That(OreGrowthRules.CanSpread(density, 8), Is.EqualTo(spreads));
		}

		[Test]
		public void ASampleKeepsEveryCellUntilItIsFull()
		{
			var sample = new OreSample(3);
			var random = new MersenneTwister(1);
			for (var i = 0; i < 3; i++)
				sample.Offer(new CPos(i, 0), random);

			Assert.That(sample.Count, Is.EqualTo(3));
			for (var i = 0; i < 3; i++)
				Assert.That(sample[i], Is.EqualTo(new CPos(i, 0)));
		}

		[Test]
		public void AFullSampleKeepsNoMoreThanItHolds()
		{
			var sample = new OreSample(4);
			var random = new MersenneTwister(2);
			for (var i = 0; i < 500; i++)
				sample.Offer(new CPos(i, 0), random);

			Assert.That(sample.Count, Is.EqualTo(4));
		}

		// The map's first rows and its last both grow; the original's rule favours the later cells slightly.
		[Test]
		public void ALongScanKeepsCellsFromAllOfIt()
		{
			var random = new MersenneTwister(3);
			int early = 0, late = 0;
			for (var run = 0; run < 400; run++)
			{
				var sample = new OreSample(4);
				for (var i = 0; i < 100; i++)
					sample.Offer(new CPos(i, 0), random);

				for (var i = 0; i < sample.Count; i++)
				{
					if (sample[i].X < 50)
						early++;
					else
						late++;
				}
			}

			Assert.That(late, Is.GreaterThan(early / 2));
			Assert.That(early, Is.GreaterThan(late / 2));
		}

		[Test]
		public void AClearedSampleStartsAgain()
		{
			var sample = new OreSample(2);
			var random = new MersenneTwister(4);
			for (var i = 0; i < 10; i++)
				sample.Offer(new CPos(i, 0), random);

			sample.Clear();
			sample.Offer(new CPos(7, 7), random);
			Assert.That(sample.Count, Is.EqualTo(1));
			Assert.That(sample[0], Is.EqualTo(new CPos(7, 7)));
		}

		[Test]
		public void TheSameSeedKeepsTheSameCells()
		{
			static List<CPos> Kept(int seed)
			{
				var sample = new OreSample(5);
				var random = new MersenneTwister(seed);
				for (var i = 0; i < 200; i++)
					sample.Offer(new CPos(i, i), random);

				var kept = new List<CPos>();
				for (var i = 0; i < sample.Count; i++)
					kept.Add(sample[i]);

				return kept;
			}

			Assert.That(Kept(9), Is.EqualTo(Kept(9)));
		}

		// A world whose resource layer knows ore alone.
		sealed class OreLayerInfo : TraitInfo, IResourceLayerInfo
		{
			public bool TryGetTerrainType(string resourceType, out string terrainType)
			{
				terrainType = resourceType;
				return resourceType == "Ore";
			}

			public bool TryGetResourceIndex(string resourceType, out byte index)
			{
				index = 1;
				return resourceType == "Ore";
			}

			public override object Create(ActorInitializer init) { return null; }
		}

		static void Load(params (string Key, string Value)[] fields)
		{
			var all = new List<(string Key, string Value)>(fields);
			if (!all.Exists(field => field.Key == "ResourceType"))
				all.Add(("ResourceType", "Ore"));
			var info = TraitYaml.Load<OreGrowthInfo>(all.ToArray());
			var rules = new Ruleset(new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(),
				null, null, null, null, null);
			((IRulesetLoaded)info).RulesetLoaded(rules, new ActorInfo("world", info, new OreLayerInfo()));
		}

		[Test]
		public void AResourceTheWorldDoesNotHaveIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Load(("ResourceType", "Oer")));
			Assert.That(error.Message, Does.Contain("Oer"));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Load());
		}

		[TestCase("ScanTicks", "0", "ScanTicks")]
		[TestCase("SpreadDensity", "0", "SpreadDensity")]
		[TestCase("SeedDensity", "0", "SeedDensity")]
		public void ANumberBelowOneIsRefused(string key, string value, string named)
		{
			var error = Assert.Throws<YamlException>(() => Load((key, value)));
			Assert.That(error.Message, Does.Contain(named));
		}
	}
}
