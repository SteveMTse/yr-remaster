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

using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class LiftMotionTests
	{
		[TestCase(0, 2000, 20, 20)]
		[TestCase(1000, 2000, 20, 1020)]
		[TestCase(1990, 2000, 20, 2000)]
		[TestCase(2000, 2000, 20, 2000)]
		public void AVehicleRisesByItsClimbSpeedUpToTheLiftHeight(int height, int liftHeight, int climbSpeed, int after)
		{
			Assert.That(LiftMotion.Rise(height, liftHeight, climbSpeed), Is.EqualTo(after));
		}

		[Test]
		public void RisingNeverLowersAVehicle()
		{
			Assert.That(LiftMotion.Rise(2500, 2000, 20), Is.EqualTo(2500));
		}

		[TestCase(2000, 40, 1960)]
		[TestCase(30, 40, 0)]
		[TestCase(40, 40, 0)]
		[TestCase(0, 40, 0)]
		public void AVehicleFallsByItsFallSpeedDownToTheGround(int height, int fallSpeed, int after)
		{
			Assert.That(LiftMotion.Fall(height, fallSpeed), Is.EqualTo(after));
		}

		[TestCase(1536, 0, 1536)]
		[TestCase(0, 0, 0)]
		[TestCase(1536, 1535, 1536)]
		[TestCase(1536, 1536, 1537)]
		[TestCase(1536, 2560, 2561)]
		public void AVehicleHangsWhereTheBeamCanStillFireAtIt(int hangDistance, int minRange, int drawnTo)
		{
			Assert.That(LiftMotion.HangDistance(hangDistance, minRange), Is.EqualTo(drawnTo));
		}

		[Test]
		public void AFarVehicleIsDrawnAFullStepStraightTowardsTheFirer()
		{
			Assert.Multiple(() =>
			{
				Assert.That(LiftMotion.Drag(new WVec(10240, 0, 0), 56, 1536), Is.EqualTo(new WVec(56, 0, 0)));
				Assert.That(LiftMotion.Drag(new WVec(0, -10240, 0), 56, 1536), Is.EqualTo(new WVec(0, -56, 0)));
			});
		}

		[Test]
		public void AVehicleNearTheHangDistanceIsDrawnOnlyThatFar()
		{
			Assert.That(LiftMotion.Drag(new WVec(1560, 0, 0), 56, 1536), Is.EqualTo(new WVec(24, 0, 0)));
		}

		[TestCase(1536)]
		[TestCase(1000)]
		[TestCase(0)]
		public void AVehicleAtOrWithinTheHangDistanceIsNotDrawn(int distance)
		{
			Assert.That(LiftMotion.Drag(new WVec(0, distance, 0), 56, 1536), Is.EqualTo(WVec.Zero));
		}

		[Test]
		public void ADiagonalStepKeepsItsDirectionAndNeverOvershoots()
		{
			// 3000 by 4000 is 5000 away: a step of 50 is 30 by 40.
			Assert.That(LiftMotion.Drag(new WVec(3000, 4000, 0), 50, 1536), Is.EqualTo(new WVec(30, 40, 0)));

			// 7000 by 7000 is 9899 away, its distance's whole root: each part, 7000 * 70 / 9899, is 49.5 rounded
			// towards zero.
			var step = LiftMotion.Drag(new WVec(7000, 7000, 0), 70, 1536);
			Assert.That(step, Is.EqualTo(new WVec(49, 49, 0)));
			Assert.That(step.HorizontalLengthSquared, Is.LessThanOrEqualTo(70 * 70));
		}

		[Test]
		public void TheFirersHeightDoesNotCount()
		{
			Assert.Multiple(() =>
			{
				Assert.That(LiftMotion.Drag(new WVec(10240, 0, -2000), 56, 1536), Is.EqualTo(new WVec(56, 0, 0)));
				Assert.That(LiftMotion.Drag(new WVec(0, 1000, 9000), 56, 1536), Is.EqualTo(WVec.Zero));
			});
		}

		[Test]
		public void ADragSpeedOfZeroLeavesTheVehicleWhereItIs()
		{
			Assert.That(LiftMotion.Drag(new WVec(10240, 0, 0), 0, 1536), Is.EqualTo(WVec.Zero));
		}

		[Test]
		public void AStepAcrossTheWholeMapDoesNotOverflow()
		{
			// The parts are multiplied before they are divided, which needs more than an int here.
			var step = LiftMotion.Drag(new WVec(300000, 400000, 0), 100000, 0);
			Assert.That(step, Is.EqualTo(new WVec(60000, 80000, 0)));
		}
	}
}
