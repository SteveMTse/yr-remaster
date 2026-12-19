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
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GattlingRateTests
	{
		static readonly int[] ThreeStages = { 10, 20, 30 };

		// Ticks the rate the given number of times and returns the stage after each tick.
		static int[] Stages(GattlingRate rate, bool aiming, int ticks)
		{
			var stages = new int[ticks];
			for (var i = 0; i < ticks; i++)
			{
				rate.Tick(aiming);
				stages[i] = rate.Stage;
			}

			return stages;
		}

		[Test]
		public void ANewRateIsZeroInTheFirstStage()
		{
			var rate = new GattlingRate(3, 2, ThreeStages);

			Assert.Multiple(() =>
			{
				Assert.That(rate.Value, Is.Zero);
				Assert.That(rate.Stage, Is.Zero);
			});
		}

		[Test]
		public void AimingRaisesTheRateByRateUpEachTick()
		{
			var rate = new GattlingRate(3, 2, ThreeStages);
			rate.Tick(true);
			rate.Tick(true);

			Assert.That(rate.Value, Is.EqualTo(6));
		}

		[Test]
		public void TheRateRisesNoHigherThanTheLastStageEnd()
		{
			var rate = new GattlingRate(7, 2, ThreeStages);
			Stages(rate, true, 10);

			Assert.That(rate.Value, Is.EqualTo(30));
		}

		[Test]
		public void NotAimingLowersTheRateByRateDownEachTick()
		{
			var rate = new GattlingRate(5, 2, ThreeStages);
			Stages(rate, true, 4);
			rate.Tick(false);

			Assert.That(rate.Value, Is.EqualTo(18));
		}

		[Test]
		public void TheRateFallsNoLowerThanZero()
		{
			var rate = new GattlingRate(3, 2, ThreeStages);
			rate.Tick(true);
			rate.Tick(false);
			rate.Tick(false);

			Assert.That(rate.Value, Is.Zero);
		}

		[Test]
		public void TheStageAdvancesWhenTheRateReachesAStageEnd()
		{
			var rate = new GattlingRate(5, 1, ThreeStages);

			// 5, 10, 15, 20, 25, 30, 30: stage 1 at 10, stage 2 at 20, and the last end adds no stage.
			Assert.That(Stages(rate, true, 7), Is.EqualTo(new[] { 0, 1, 1, 2, 2, 2, 2 }));
		}

		[Test]
		public void TheStageFallsWhenTheRateDropsBelowAStageEnd()
		{
			var rate = new GattlingRate(10, 5, ThreeStages);
			Stages(rate, true, 3);

			// 25, 20, 15, 10, 5, 0.
			Assert.That(Stages(rate, false, 6), Is.EqualTo(new[] { 2, 2, 1, 1, 0, 0 }));
		}

		[Test]
		public void TickSaysWhetherTheStageChanged()
		{
			var rate = new GattlingRate(5, 5, ThreeStages);

			Assert.Multiple(() =>
			{
				Assert.That(rate.Tick(true), Is.False, "5");
				Assert.That(rate.Tick(true), Is.True, "10");
				Assert.That(rate.Tick(true), Is.False, "15");
				Assert.That(rate.Tick(false), Is.False, "10");
				Assert.That(rate.Tick(false), Is.True, "5");
				Assert.That(rate.Tick(false), Is.False, "0");
			});
		}

		[Test]
		public void ARateThatClimbsPastSeveralEndsInOneTickSkipsStages()
		{
			var rate = new GattlingRate(25, 25, ThreeStages);

			Assert.Multiple(() =>
			{
				Assert.That(rate.Tick(true), Is.True);
				Assert.That(rate.Stage, Is.EqualTo(2));
				Assert.That(rate.Tick(false), Is.True);
				Assert.That(rate.Stage, Is.Zero);
			});
		}

		[Test]
		public void ZeroRatesNeverMoveTheRate()
		{
			var rate = new GattlingRate(0, 0, ThreeStages);

			Assert.Multiple(() =>
			{
				Assert.That(Stages(rate, true, 3), Is.EqualTo(new[] { 0, 0, 0 }));
				Assert.That(rate.Value, Is.Zero);
			});
		}

		[Test]
		public void ASingleStageIsOnlyTheCap()
		{
			var rate = new GattlingRate(4, 1, new[] { 10 });

			Assert.Multiple(() =>
			{
				Assert.That(Stages(rate, true, 5), Is.EqualTo(new[] { 0, 0, 0, 0, 0 }));
				Assert.That(rate.Value, Is.EqualTo(10));
			});
		}

		[Test]
		public void OtherStageEndsKeepTheRateAndWorkOutTheStageAgain()
		{
			var rate = new GattlingRate(3, 1, ThreeStages);
			Stages(rate, true, 4);

			Assert.Multiple(() =>
			{
				Assert.That(rate.UseStageEnds(new[] { 5, 15, 40 }), Is.False, "12 is in the second stage of both");
				Assert.That(rate.Value, Is.EqualTo(12));
				Assert.That(rate.Stage, Is.EqualTo(1));
				Assert.That(rate.UseStageEnds(new[] { 4, 8, 50 }), Is.True, "12 is in the third stage of these");
				Assert.That(rate.Stage, Is.EqualTo(2));
			});
		}

		[Test]
		public void OtherStageEndsCutTheRateToTheirLastEnd()
		{
			var rate = new GattlingRate(10, 1, ThreeStages);
			Stages(rate, true, 3);

			Assert.Multiple(() =>
			{
				Assert.That(rate.UseStageEnds(new[] { 5, 25 }), Is.True);
				Assert.That(rate.Value, Is.EqualTo(25));
				Assert.That(rate.Stage, Is.EqualTo(1));
			});
		}

		[Test]
		public void TheRateRisesToTheNewLastEndAfterOtherStageEnds()
		{
			var rate = new GattlingRate(10, 1, ThreeStages);
			Stages(rate, true, 3);
			rate.UseStageEnds(new[] { 20, 40, 60 });
			Stages(rate, true, 4);

			Assert.Multiple(() =>
			{
				Assert.That(rate.Value, Is.EqualTo(60));
				Assert.That(rate.Stage, Is.EqualTo(2));
			});
		}

		[Test]
		public void ResetGoesBackToZeroAndSaysWhetherTheStageChanged()
		{
			var rate = new GattlingRate(10, 1, ThreeStages);

			Assert.Multiple(() =>
			{
				Assert.That(rate.Reset(), Is.False, "already in the first stage");
				rate.Tick(true);
				rate.Tick(true);
				Assert.That(rate.Reset(), Is.True);
				Assert.That(rate.Value, Is.Zero);
				Assert.That(rate.Stage, Is.Zero);
			});
		}

		[Test]
		public void CheckStageEndsAcceptsRisingPositiveEnds()
		{
			Assert.Multiple(() =>
			{
				Assert.That(GattlingRate.CheckStageEnds(ThreeStages), Is.Null);
				Assert.That(GattlingRate.CheckStageEnds(new[] { 1 }), Is.Null);
			});
		}

		[TestCase(null, TestName = "no array")]
		[TestCase(new int[0], TestName = "no ends")]
		[TestCase(new[] { 0, 10 }, TestName = "an end at zero")]
		[TestCase(new[] { -5, 10 }, TestName = "an end below zero")]
		[TestCase(new[] { 10, 10 }, TestName = "an end no higher than the one before")]
		[TestCase(new[] { 10, 30, 20 }, TestName = "an end lower than the one before")]
		public void CheckStageEndsRefusesOtherEnds(int[] ends)
		{
			Assert.That(GattlingRate.CheckStageEnds(ends), Is.Not.Null.And.Not.Empty);
		}

		[Test]
		public void TheConstructorRefusesBadRatesAndEnds()
		{
			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentOutOfRangeException>(() => new GattlingRate(-1, 1, ThreeStages));
				Assert.Throws<ArgumentOutOfRangeException>(() => new GattlingRate(1, -1, ThreeStages));
				Assert.Throws<ArgumentException>(() => new GattlingRate(1, 1, new[] { 20, 10 }));
			});
		}

		[Test]
		public void UseStageEndsRefusesBadEnds()
		{
			var rate = new GattlingRate(1, 1, ThreeStages);

			Assert.Throws<ArgumentException>(() => rate.UseStageEnds(Array.Empty<int>()));
		}

		[Test]
		public void TheRateKeepsNoReferenceToTheEndsItWasGiven()
		{
			var ends = new[] { 10, 20, 30 };
			var rate = new GattlingRate(10, 1, ends);
			ends[0] = 15;
			rate.Tick(true);

			Assert.That(rate.Stage, Is.EqualTo(1));
		}
	}
}
