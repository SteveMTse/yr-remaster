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
	public class SlaveMinerSeekingTests
	{
		// Made-up values: a stock-take every 4 ticks, ore within 6 cells looked at, and moves of more than 2 cells only.
		const int KickDelay = 4;
		const int ShortScan = 6;
		const int Correction = 2;

		static SlaveMinerSeeking NewSeeking() { return new SlaveMinerSeeking(KickDelay, ShortScan, Correction); }

		// Ticks a deployed miner through one whole kick delay and returns the step of its stock-take, the last tick.
		static DeployedMinerStep TakeStock(SlaveMinerSeeking seeking, bool slavesLackOre, int? nearestOreDistance)
		{
			for (var i = 1; i < KickDelay; i++)
				Assert.That(seeking.TickDeployed(slavesLackOre, () => nearestOreDistance), Is.EqualTo(DeployedMinerStep.Stay));

			return seeking.TickDeployed(slavesLackOre, () => nearestOreDistance);
		}

		[Test]
		public void AnUndeployedMinerSeeksOreOnceIdleForTheKickDelay()
		{
			var seeking = NewSeeking();
			for (var i = 1; i < KickDelay; i++)
				Assert.That(seeking.TickUndeployed(true), Is.False, $"idle tick {i}");

			Assert.That(seeking.TickUndeployed(true), Is.True);
		}

		[Test]
		public void ABusyTickStartsTheIdleCountAgain()
		{
			var seeking = NewSeeking();
			for (var i = 1; i < KickDelay; i++)
				seeking.TickUndeployed(true);

			Assert.That(seeking.TickUndeployed(false), Is.False);
			for (var i = 1; i < KickDelay; i++)
				Assert.That(seeking.TickUndeployed(true), Is.False, $"idle tick {i} after the busy one");

			Assert.That(seeking.TickUndeployed(true), Is.True);
		}

		[Test]
		public void AnUndeployedMinerSeeksAgainOnlyAfterAnotherWholeDelay()
		{
			var seeking = NewSeeking();
			for (var i = 0; i < KickDelay; i++)
				seeking.TickUndeployed(true);

			for (var i = 1; i < KickDelay; i++)
				Assert.That(seeking.TickUndeployed(true), Is.False, $"idle tick {i} after seeking");

			Assert.That(seeking.TickUndeployed(true), Is.True);
		}

		[Test]
		public void ADeployedMinerLeavesWhenItsSlavesLackedOreOverTheWholeDelay()
		{
			Assert.That(TakeStock(NewSeeking(), true, null), Is.EqualTo(DeployedMinerStep.LeaveForOre));
		}

		[Test]
		public void SlavesThatHadOreDuringTheDelayKeepTheMinerThere()
		{
			var seeking = NewSeeking();
			seeking.TickDeployed(false, () => null);
			for (var i = 2; i < KickDelay; i++)
				seeking.TickDeployed(true, () => null);

			Assert.That(seeking.TickDeployed(true, () => null), Is.EqualTo(DeployedMinerStep.Stay));
		}

		[Test]
		public void ATickWithOreStartsTheLackOfOreAgain()
		{
			// Two whole delays. Counted on without a new start, the ticks lacking ore on either side of each tick with ore
			// would add up to the whole delay by the second stock-take.
			var seeking = NewSeeking();
			foreach (var lacking in new[] { true, true, true, false, true, false, true, true })
				Assert.That(seeking.TickDeployed(lacking, () => null), Is.EqualTo(DeployedMinerStep.Stay));
		}

		[Test]
		public void TheLackOfOreIsCountedAcrossStockTakes()
		{
			// Ore runs out one tick into a delay: the first stock-take finds it lacking for 3 ticks, the next for 7.
			var seeking = NewSeeking();
			seeking.TickDeployed(false, () => null);
			for (var i = 2; i < KickDelay; i++)
				seeking.TickDeployed(true, () => null);

			Assert.That(seeking.TickDeployed(true, () => null), Is.EqualTo(DeployedMinerStep.Stay));
			Assert.That(TakeStock(seeking, true, null), Is.EqualTo(DeployedMinerStep.LeaveForOre));
		}

		[TestCase(Correction + 1)]
		[TestCase(ShortScan)]
		public void ADeployedMinerMovesUpToOreWithinTheShortScanAndBeyondTheCorrection(int distance)
		{
			Assert.That(TakeStock(NewSeeking(), false, distance), Is.EqualTo(DeployedMinerStep.MoveUp));
		}

		[TestCase(0)]
		[TestCase(Correction)]
		[TestCase(ShortScan + 1)]
		public void ADeployedMinerStaysForOreWithinTheCorrectionOrBeyondTheShortScan(int distance)
		{
			Assert.That(TakeStock(NewSeeking(), false, distance), Is.EqualTo(DeployedMinerStep.Stay));
		}

		[Test]
		public void ADeployedMinerThatKnowsOfNoOreStaysWhileItsSlavesHaveSome()
		{
			Assert.That(TakeStock(NewSeeking(), false, null), Is.EqualTo(DeployedMinerStep.Stay));
		}

		[Test]
		public void LeavingTakesThePlaceOfMovingUp()
		{
			Assert.That(TakeStock(NewSeeking(), true, ShortScan), Is.EqualTo(DeployedMinerStep.LeaveForOre));
		}

		[Test]
		public void OnlyAStockTakeAsksForTheNearestOre()
		{
			var seeking = NewSeeking();
			var asked = 0;
			int? Ask()
			{
				asked++;
				return null;
			}

			for (var i = 1; i < KickDelay; i++)
				seeking.TickDeployed(false, Ask);

			Assert.That(asked, Is.Zero);
			seeking.TickDeployed(false, Ask);
			Assert.That(asked, Is.EqualTo(1));
		}

		[Test]
		public void ALeavingMinerDoesntAskForTheNearestOre()
		{
			var seeking = NewSeeking();
			var asked = false;
			for (var i = 0; i < KickDelay; i++)
				seeking.TickDeployed(true, () => { asked = true; return 1; });

			Assert.That(asked, Is.False);
		}

		[TestCase(null, false)]
		[TestCase(0, false)]
		[TestCase(Correction, false)]
		[TestCase(Correction + 1, true)]
		[TestCase(ShortScan, true)]
		[TestCase(ShortScan + 1, false)]
		public void AMinerMovesUpOnlyToOreBeyondTheCorrectionWithinTheShortScan(int? nearestOreDistance, bool movesUp)
		{
			Assert.That(NewSeeking().MovesUp(nearestOreDistance), Is.EqualTo(movesUp));
		}

		// A miner that deployed where it wouldn't stay would undeploy again at its first stock-take, and could go back
		// and forth between two small patches for good.
		[TestCase(null, 5, false)]
		[TestCase(1, 5, true)]
		[TestCase(Correction, 5, true)]
		[TestCase(Correction + 1, 5, false)]
		[TestCase(ShortScan + 1, 9, true)]
		[TestCase(ShortScan + 1, ShortScan, false)]
		public void AMinerWouldStayOnlyByOreInItsSlavesScanThatItWouldntMoveUpTo(int? nearestOreDistance, int slaveScan,
			bool wouldStay)
		{
			Assert.That(SlaveMinerSeeking.WouldStay(nearestOreDistance, slaveScan, NewSeeking()), Is.EqualTo(wouldStay));
		}

		[TestCase(Correction + 1, 5, true)]
		[TestCase(5, 5, true)]
		[TestCase(6, 5, false)]
		public void AMinerThatNeverTakesStockWouldStayByAnyOreInItsSlavesScan(int? nearestOreDistance, int slaveScan,
			bool wouldStay)
		{
			Assert.That(SlaveMinerSeeking.WouldStay(nearestOreDistance, slaveScan, null), Is.EqualTo(wouldStay));
		}

		[Test]
		public void TheHashFollowsTheCounts()
		{
			var seeking = NewSeeking();
			var start = seeking.Hash;
			seeking.TickDeployed(true, () => null);
			Assert.That(seeking.Hash, Is.Not.EqualTo(start));
		}

		[TestCase(0, ShortScan, Correction)]
		[TestCase(KickDelay, -1, Correction)]
		[TestCase(KickDelay, ShortScan, -1)]
		public void TheRulesRefuseAKickDelayBelowOneAndNegativeDistances(int kickDelay, int shortScan, int correction)
		{
			Assert.That(() => new SlaveMinerSeeking(kickDelay, shortScan, correction), Throws.InstanceOf<ArgumentOutOfRangeException>());
		}
	}
}
