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
using OpenRA.Mods.YR.Traits;
using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class OreGrowthTest
	{
		[TestCase(1000, 50, 20)]
		[TestCase(1001, 50, 20)]
		[TestCase(10, 50, 1)]
		[TestCase(0, 50, 1)]
		public void AScanLooksAtEnoughCellsEachTick(int cells, int scanTicks, int expected)
		{
			Assert.That(OreGrowthRules.ScanBudget(cells, scanTicks), Is.EqualTo(expected));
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

		// A cell late in the scan stands about the same chance as an early one, so the map's last rows grow too.
		[Test]
		public void ALongScanDoesNotFavourItsFirstCells()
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

		static void Load(params (string Key, string Value)[] fields)
		{
			var all = new List<(string, string)> { ("ResourceType", "Ore") };
			all.AddRange(fields);
			var info = TraitYaml.Load<OreGrowthInfo>(all.ToArray());
			var rules = new Ruleset(new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(),
				null, null, null, null, null);
			((IRulesetLoaded)info).RulesetLoaded(rules, new ActorInfo("world", info));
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
