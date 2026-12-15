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
	public class GrinderPaymentTests
	{
		static readonly int[] NoMultipliers = Array.Empty<int>();

		[TestCase(false)]
		[TestCase(true)]
		public void AUnitsOwnValueIsPaidAsItStands(bool ownerIsBot)
		{
			Assert.That(GrinderPayment.Value(700, 1000, new[] { 75 }, 50, ownerIsBot), Is.EqualTo(700));
		}

		[Test]
		public void AHumanPlayerIsPaidItsShareOfTheCost()
		{
			Assert.That(GrinderPayment.Value(0, 1000, NoMultipliers, 50, false), Is.EqualTo(500));
		}

		[Test]
		public void AComputerPlayerIsPaidTheWholeCost()
		{
			Assert.That(GrinderPayment.Value(0, 1000, NoMultipliers, 50, true), Is.EqualTo(1000));
		}

		[Test]
		public void TheMultipliersInForceApplyBeforeTheShare()
		{
			// 1000 under 75 % and 90 % is 675, as production would charge; half of that rounds down.
			Assert.That(GrinderPayment.Value(0, 1000, new[] { 75, 90 }, 50, false), Is.EqualTo(337));
		}

		[Test]
		public void AComputerPlayerIsPaidTheCostUnderTheMultipliers()
		{
			Assert.That(GrinderPayment.Value(0, 1000, new[] { 75 }, 50, true), Is.EqualTo(750));
		}

		[Test]
		public void TheShareRoundsDown()
		{
			Assert.That(GrinderPayment.Value(0, 999, NoMultipliers, 50, false), Is.EqualTo(499));
		}

		[Test]
		public void ALargeCostDoesNotOverflowTheShare()
		{
			Assert.That(GrinderPayment.Value(0, 2_000_000_000, NoMultipliers, 100, false), Is.EqualTo(2_000_000_000));
		}

		[Test]
		public void ANoShareLeavesAComputerPlayerItsWholeCost()
		{
			Assert.Multiple(() =>
			{
				Assert.That(GrinderPayment.Value(0, 1000, NoMultipliers, 0, false), Is.Zero);
				Assert.That(GrinderPayment.Value(0, 1000, NoMultipliers, 0, true), Is.EqualTo(1000));
			});
		}

		[TestCase(false)]
		[TestCase(true)]
		public void AUnitWithNoCostAndNoValueOfItsOwnPaysNothing(bool ownerIsBot)
		{
			Assert.That(GrinderPayment.Value(0, 0, new[] { 75 }, 50, ownerIsBot), Is.Zero);
		}
	}
}
