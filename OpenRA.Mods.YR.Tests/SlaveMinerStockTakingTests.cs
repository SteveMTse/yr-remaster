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

		// The seek brings a miner down where it would move up at once only where no site would let it stay, so that form
		// never moves up: moving up could only bring it down where it would only gather again, or where it stood.
		[TestCase(Correction + 1)]
		[TestCase(ShortScan)]
		public void AFormTheSeekBroughtDownWhereItWouldMoveUpAtOnceNeverMovesUp(int nearestOreDistance)
		{
			Assert.That(SlaveMinerStockTaking.ForDeployedForm(ShortScan, Correction, true, () => nearestOreDistance), Is.Null);
		}

		[TestCase(null)]
		[TestCase(Correction)]
		[TestCase(ShortScan + 1)]
		public void AFormTheSeekBroughtDownWhereItWouldNotMoveUpKeepsItsRules(int? nearestOreDistance)
		{
			var rules = SlaveMinerStockTaking.ForDeployedForm(ShortScan, Correction, true, () => nearestOreDistance);

			Assert.That(rules, Is.Not.Null);
			Assert.That(rules.MovesUp(Correction + 1), Is.True);
		}

		// A player, a script or a map may bring a miner down short of a field, and it moves up into the field. A map makes
		// its actors before the path finder can measure anything, so such a form is never measured.
		[Test]
		public void AFormNoSeekBroughtDownMovesUpAndIsNeverMeasured()
		{
			var measured = 0;
			int? Measure()
			{
				measured++;
				return Correction + 1;
			}

			var rules = SlaveMinerStockTaking.ForDeployedForm(ShortScan, Correction, false, Measure);

			Assert.That(rules, Is.Not.Null);
			Assert.That(rules.MovesUp(Correction + 1), Is.True);
			Assert.That(measured, Is.Zero);
		}

		[TestCase(-1, Correction)]
		[TestCase(ShortScan, -1)]
		public void TheRulesRefuseNegativeDistances(int shortScan, int correction)
		{
			Assert.That(() => new SlaveMinerStockTaking(shortScan, correction), Throws.InstanceOf<ArgumentOutOfRangeException>());
		}
	}
}
