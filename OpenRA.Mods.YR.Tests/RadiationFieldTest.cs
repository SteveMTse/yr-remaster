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
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// The original's radiation (D-157): a site's share of each cell, its even fall to nothing in steps, a shot that adds
	// to it, and the rules that refuse numbers the layer can't count exactly.
	[TestFixture]
	public class RadiationFieldTest
	{
		// A site lasts twice its level in ticks, falling a step each ten, and holds at most a hundred.
		const int Multiple = 2;
		const int Delay = 10;
		const int Most = 100;
		const int Reach = 1024;

		static readonly CPos Center = new(10, 10);
		static readonly CPos Middle = new(11, 10);
		static readonly CPos Edge = new(12, 10);

		// The site's own cell, one half its reach away and one just within it.
		static readonly ReachedCell[] Cells =
		{
			new(Center, Reach),
			new(Middle, Reach - 512),
			new(Edge, Reach - 1000),
		};

		readonly List<CPos> changed = new();

		RadiationField NewField(int multiple = Multiple, int delay = Delay)
		{
			changed.Clear();
			return new RadiationField(multiple, delay, Most, changed.Add);
		}

		static void Tick(RadiationField field, int ticks)
		{
			for (var i = 0; i < ticks; i++)
				field.Tick();
		}

		static int[] Levels(RadiationField field)
		{
			return new[] { field.LevelAt(Center), field.LevelAt(Middle), field.LevelAt(Edge) };
		}

		[Test]
		public void ACellHasTheShareOfTheLevelThatItsDistanceLeaves()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);

			// 50 × 24 ÷ 1024 drops its fraction.
			Assert.That(Levels(field), Is.EqualTo(new[] { 50, 25, 1 }));
			Assert.That(changed, Is.EquivalentTo(new[] { Center, Middle, Edge }));
		}

		[Test]
		public void ACellBeyondTheSiteHasNone()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);
			Assert.That(field.LevelAt(new CPos(14, 10)), Is.Zero);
		}

		[Test]
		public void ASiteFallsAStepEachDelayAndNothingBetween()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);

			Tick(field, Delay - 1);
			Assert.That(Levels(field), Is.EqualTo(new[] { 50, 25, 1 }));

			// Nine of ten steps are left: 22.5 and 1.05 drop their fractions.
			Tick(field, 1);
			Assert.That(Levels(field), Is.EqualTo(new[] { 45, 22, 1 }));

			Tick(field, Delay * 5);
			Assert.That(Levels(field), Is.EqualTo(new[] { 20, 10, 0 }));
		}

		[Test]
		public void ASiteIsGoneWhenItsTimeIsUp()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);

			Tick(field, 50 * Multiple - 1);
			Assert.That(field.SiteCount, Is.EqualTo(1));
			Assert.That(field.LevelAt(Center), Is.EqualTo(5));

			Tick(field, 1);
			Assert.That(field.SiteCount, Is.Zero);
			Assert.That(Levels(field), Is.EqualTo(new[] { 0, 0, 0 }));
		}

		[Test]
		public void ALevelAboveTheMostIsHeldToIt()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 300, Cells);
			Assert.That(field.LevelAt(Center), Is.EqualTo(Most));

			// The site lasts as long as the most, not as the shot's level.
			Tick(field, Most * Multiple);
			Assert.That(field.SiteCount, Is.Zero);
		}

		[Test]
		public void AShotAddsToWhatIsLeftOfTheSiteAndStartsItsTimeAnew()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);
			Tick(field, Delay * 3);

			// 50 × 70 ÷ 100 is left, and 30 more make 65.
			Assert.That(field.Strengthen(Center, 1, 30), Is.True);
			Assert.That(field.SiteCount, Is.EqualTo(1));
			Assert.That(Levels(field), Is.EqualTo(new[] { 65, 32, 1 }));

			Tick(field, 65 * Multiple - 1);
			Assert.That(field.SiteCount, Is.EqualTo(1));
			Tick(field, 1);
			Assert.That(field.SiteCount, Is.Zero);
		}

		[Test]
		public void AShotBetweenStepsAddsToWhatIsLeftToTheTick()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);
			Tick(field, 5);

			// 50 × 95 ÷ 100 is left, though the level hasn't stepped down yet, and 30 more make 77.
			Assert.That(field.Strengthen(Center, 1, 30), Is.True);
			Assert.That(field.LevelAt(Center), Is.EqualTo(77));
		}

		[Test]
		public void ASiteBetweenItsLastStepAndItsEndIsStillStrengthened()
		{
			// 25 × 2 lasts 50 ticks: three steps of fifteen, and five ticks more.
			var field = NewField(delay: 15);
			field.Create(Center, 1, Reach, 25, Cells);

			// Three steps of fifteen leave 5 ticks, no whole step: the level is already nothing.
			Tick(field, 45);
			Assert.That(field.SiteCount, Is.EqualTo(1));
			Assert.That(field.LevelAt(Center), Is.Zero);

			Tick(field, 4);
			Assert.That(field.Strengthen(Center, 1, 30), Is.True);
			Assert.That(field.LevelAt(Center), Is.EqualTo(30));
		}

		[Test]
		public void ASiteWhoseTimeIsUpBetweenStepsCantBeStrengthened()
		{
			var field = NewField(delay: 15);
			field.Create(Center, 1, Reach, 25, Cells);
			Tick(field, 50);
			Assert.That(field.SiteCount, Is.Zero);
			Assert.That(field.Strengthen(Center, 1, 30), Is.False);
		}

		[Test]
		public void TheSumOfManySitesAtTheMostIsHeldToIt()
		{
			const int Large = 2000000000;
			var field = new RadiationField(1, Large, Large, _ => { });
			field.Create(Center, 1, Reach, Large, new[] { new ReachedCell(Center, Reach) });
			field.Create(Center, 2, Reach, Large, new[] { new ReachedCell(Center, Reach) });
			field.Create(Middle, 1, Reach, Large, new[] { new ReachedCell(Center, Reach) });
			Assert.That(field.SiteCount, Is.EqualTo(3));
			Assert.That(field.LevelAt(Center), Is.EqualTo(Large));
		}

		// The offset in cells, the reach, and how much nearer than the reach the cell is.
		[TestCase(0, 0, 1024, ExpectedResult = 1024)]
		[TestCase(1, 0, 2048, ExpectedResult = 1024)]
		[TestCase(0, -1, 2048, ExpectedResult = 1024)]
		[TestCase(1, 1, 2048, ExpectedResult = 600)]
		[TestCase(1, 0, 1024, ExpectedResult = 0)]
		[TestCase(2, 0, 2048, ExpectedResult = 0)]
		[TestCase(3, 4, 6144, ExpectedResult = 1024)]
		[TestCase(32, 32, 32768, ExpectedResult = 0)]
		public int ACellsShareRunsOverTheGridOfCells(int x, int y, int reach)
		{
			return RadiationField.ShareAt(new CVec(x, y), reach);
		}

		[Test]
		public void AShotAddsNoMoreThanTheMostLeavesRoomFor()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 80, Cells);
			Assert.That(field.Strengthen(Center, 1, 80), Is.True);
			Assert.That(field.LevelAt(Center), Is.EqualTo(Most));
		}

		[Test]
		public void AShotOfAnotherReachOrOnAnotherCellMakesNoneStronger()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 50, Cells);
			Assert.That(field.Strengthen(Center, 2, 30), Is.False);
			Assert.That(field.Strengthen(Middle, 1, 30), Is.False);
			Assert.That(field.LevelAt(Center), Is.EqualTo(50));
		}

		[Test]
		public void TwoSitesGiveACellTheirSumHeldToTheMost()
		{
			var field = NewField();
			field.Create(Center, 1, Reach, 40, Cells);
			field.Create(Center, 2, Reach * 2, 40, new[] { new ReachedCell(Center, Reach * 2), new ReachedCell(Edge, Reach) });
			Assert.That(field.SiteCount, Is.EqualTo(2));
			Assert.That(field.LevelAt(Edge), Is.EqualTo(20));

			field.Create(Middle, 1, Reach, 80, new[] { new ReachedCell(Center, Reach - 10) });
			Assert.That(field.LevelAt(Center), Is.EqualTo(Most));
		}

		[Test]
		public void ALevelTooShortForAStepMakesNoSite()
		{
			var field = NewField(multiple: 1);
			field.Create(Center, 1, Reach, Delay - 1, Cells);
			Assert.That(field.SiteCount, Is.Zero);
			Assert.That(Levels(field), Is.EqualTo(new[] { 0, 0, 0 }));
			Assert.That(changed, Is.Empty);
		}

		static void CheckLayer(params (string Key, string Value)[] fields)
		{
			IRulesetLoaded<ActorInfo> info = TraitYaml.Load<RadiationLayerInfo>(fields);
			info.RulesetLoaded(null, new ActorInfo("world", (TraitInfo)info));
		}

		[Test]
		public void TheLayerTakesNumbersItCanCount()
		{
			Assert.DoesNotThrow(() => CheckLayer(("LevelMax", "500"), ("DurationMultiple", "3"), ("LevelDelay", "60"),
				("LevelFactor", "35"), ("Darkest", "4"), ("Brightest", "64")));
		}

		[TestCase("DurationMultiple", "0", "DurationMultiple must be at least 1, was 0.")]
		[TestCase("LevelDelay", "0", "LevelDelay must be at least 1, was 0.")]
		[TestCase("LevelMax", "0", "LevelMax must be at least 1, was 0.")]
		[TestCase("ApplicationDelay", "0", "ApplicationDelay must be at least 1, was 0.")]
		[TestCase("LevelFactor", "-1", "LevelFactor must be at least 0, was -1.")]
		[TestCase("Darkest", "256", "Darkest must be from 0 to 255, was 256.")]
		public void TheLayerRefusesANumberOutOfItsRange(string field, string value, string message)
		{
			var error = Assert.Throws<YamlException>(() => CheckLayer((field, value)));
			Assert.That(error.Message, Is.EqualTo("RadiationLayer's " + message));
		}

		[Test]
		public void TheLayerRefusesATintBrighterAtItsLeastThanAtItsMost()
		{
			var error = Assert.Throws<YamlException>(() => CheckLayer(("Darkest", "10"), ("Brightest", "9")));
			Assert.That(error.Message, Is.EqualTo("RadiationLayer's Brightest must be from 10 to 255, was 9."));
		}

		[Test]
		public void TheLayerTakesATintAsBrightAtItsLeastAsAtItsMost()
		{
			Assert.DoesNotThrow(() => CheckLayer(("Darkest", "10"), ("Brightest", "10")));
		}

		[TestCase("LevelMax", "1073741824", "DurationMultiple", "2")]
		[TestCase("LevelMax", "100000", "DurationMultiple", "100000")]
		[TestCase("LevelMax", "100000", "LevelFactor", "100000")]
		public void TheLayerRefusesNumbersTooLargeToCountExactly(string field, string value, string other, string otherValue)
		{
			var error = Assert.Throws<YamlException>(() => CheckLayer((field, value), (other, otherValue)));
			Assert.That(error.Message, Does.EndWith("are too large to count exactly."));
		}

		[TestCase("Level", "0", "Level must be at least 1, but was 0.")]
		[TestCase("Spread", "0", "Spread must be from 1 to 32, but was 0.")]
		[TestCase("Spread", "33", "Spread must be from 1 to 32, but was 33.")]
		public void TheWarheadRefusesALevelOrReachOutOfItsRange(string field, string value, string message)
		{
			IRulesetLoaded<WeaponInfo> warhead = TraitYaml.Load<CreateRadiationWarhead>((field, value));
			var error = Assert.Throws<YamlException>(() => warhead.RulesetLoaded(null, null));
			Assert.That(error.Message, Is.EqualTo("CreateRadiationWarhead: " + message));
		}
	}
}
