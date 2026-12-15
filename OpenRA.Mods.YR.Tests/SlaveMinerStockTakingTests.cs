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
	public class SlaveMinerStockTakingTests
	{
		// Made-up values: ore within 6 cells looked at, and moves of more than 2 cells only.
		const int ShortScan = 6;
		const int Correction = 2;

		static SlaveMinerStockTaking NewStockTaking() { return new SlaveMinerStockTaking(ShortScan, Correction); }

		[TestCase(null, false)]
		[TestCase(0, false)]
		[TestCase(Correction, false)]
		[TestCase(Correction + 1, true)]
		[TestCase(ShortScan, true)]
		[TestCase(ShortScan + 1, false)]
		public void AMinerMovesUpOnlyToOreBeyondTheCorrectionWithinTheShortScan(int? nearestOreDistance, bool movesUp)
		{
			Assert.That(NewStockTaking().MovesUp(nearestOreDistance), Is.EqualTo(movesUp));
		}

		// A miner deploys where it would stay before anywhere else: one that deployed where it would move up would undeploy
		// again at its first stock-take.
		[TestCase(null, 5, false)]
		[TestCase(1, 5, true)]
		[TestCase(Correction, 5, true)]
		[TestCase(Correction + 1, 5, false)]
		[TestCase(ShortScan + 1, 9, true)]
		[TestCase(ShortScan + 1, ShortScan, false)]
		public void AMinerWouldStayOnlyByOreInItsSlavesScanThatItWouldntMoveUpTo(int? nearestOreDistance, int slaveScan,
			bool wouldStay)
		{
			Assert.That(SlaveMinerStockTaking.WouldStay(nearestOreDistance, slaveScan, NewStockTaking()), Is.EqualTo(wouldStay));
		}

		[TestCase(Correction + 1, 5, true)]
		[TestCase(5, 5, true)]
		[TestCase(6, 5, false)]
		public void AMinerThatNeverTakesStockWouldStayByAnyOreInItsSlavesScan(int? nearestOreDistance, int slaveScan,
			bool wouldStay)
		{
			Assert.That(SlaveMinerStockTaking.WouldStay(nearestOreDistance, slaveScan, null), Is.EqualTo(wouldStay));
		}

		// A miner deploys where it would only gather when no site would let it stay, as among sparse ore, so the ore it
		// would move up to counts.
		[TestCase(null, 5, false)]
		[TestCase(1, 5, true)]
		[TestCase(Correction + 1, 5, true)]
		[TestCase(5, 5, true)]
		[TestCase(6, 5, false)]
		public void AMinerWouldGatherByAnyOreInItsSlavesScan(int? nearestOreDistance, int slaveScan, bool wouldGather)
		{
			Assert.That(SlaveMinerStockTaking.WouldGather(nearestOreDistance, slaveScan), Is.EqualTo(wouldGather));
		}

		[TestCase(-1, Correction)]
		[TestCase(ShortScan, -1)]
		public void TheRulesRefuseNegativeDistances(int shortScan, int correction)
		{
			Assert.That(() => new SlaveMinerStockTaking(shortScan, correction), Throws.InstanceOf<ArgumentOutOfRangeException>());
		}
	}
}
