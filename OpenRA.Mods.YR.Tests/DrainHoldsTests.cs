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
using System.Collections.Generic;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class DrainHoldsTests
	{
		const string First = "first";
		const string Second = "second";
		static readonly Func<string, bool> AllCanHold = _ => true;
		static readonly Func<string, bool> NoneCanHold = _ => false;

		// Ticks the holds from tick `from` to tick `to`, both included, and returns the payments in the order made.
		static List<string> Run(DrainHolds<string> holds, int from, int to, Func<string, bool> canHold = null)
		{
			var paid = new List<string>();
			for (var tick = from; tick <= to; tick++)
				holds.Tick(tick, canHold ?? AllCanHold, paid.Add);

			return paid;
		}

		[Test]
		public void NewHoldsHoldNothing()
		{
			var holds = new DrainHolds<string>(5);
			Assert.Multiple(() =>
			{
				Assert.That(holds.IsHeld, Is.False);
				Assert.That(holds.Count, Is.Zero);
				Assert.That(holds.CashInterval, Is.EqualTo(5));
				Assert.That(Run(holds, 0, 20), Is.Empty);
			});
		}

		[Test]
		public void ACashIntervalBelowZeroIsRefused()
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new DrainHolds<string>(-1));
		}

		[Test]
		public void AMissingFirerIsRefused()
		{
			var holds = new DrainHolds<string>(5);
			Assert.Throws<ArgumentNullException>(() => holds.Hold(null, 10, AllCanHold));
		}

		[Test]
		public void AHoldLastsUntilItsWindowEnds()
		{
			var holds = new DrainHolds<string>(0);
			holds.Hold(First, 3, AllCanHold);
			Run(holds, 0, 2);
			Assert.That(holds.IsHeld, Is.True, "the window ends on tick 3");
			Run(holds, 3, 3);
			Assert.That(holds.IsHeld, Is.False);
		}

		[Test]
		public void AFirerThatCantHoldIsNotTaken()
		{
			var holds = new DrainHolds<string>(1);
			holds.Hold(First, 10, NoneCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(holds.IsHeld, Is.False);
				Assert.That(Run(holds, 0, 5), Is.Empty);
			});
		}

		[Test]
		public void AFirerThatCanNoLongerHoldLetsGoOnTheNextTick()
		{
			var holds = new DrainHolds<string>(1);
			holds.Hold(First, 100, AllCanHold);
			var paid = Run(holds, 0, 0, NoneCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(holds.IsHeld, Is.False);
				Assert.That(paid, Is.Empty, "a drain let go on a tick is owed nothing for it");
			});
		}

		[Test]
		public void AHitAgainTakesTheNewWindowAndKeepsOneHold()
		{
			var holds = new DrainHolds<string>(0);
			holds.Hold(First, 3, AllCanHold);
			holds.Hold(First, 8, AllCanHold);
			Run(holds, 0, 7);
			Assert.Multiple(() =>
			{
				Assert.That(holds.IsHeld, Is.True, "the second hit's window ends on tick 8");
				Assert.That(holds.Count, Is.EqualTo(1));
			});
			Run(holds, 8, 8);
			Assert.That(holds.IsHeld, Is.False);
		}

		[Test]
		public void PaymentsFallDueEveryIntervalOfTheHold()
		{
			var holds = new DrainHolds<string>(3);
			holds.Hold(First, 100, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(Run(holds, 0, 1), Is.Empty, "the first payment is due on the third tick");
				Assert.That(Run(holds, 2, 2), Is.EqualTo(new[] { First }));
				Assert.That(Run(holds, 3, 8), Is.EqualTo(new[] { First, First }));
			});
		}

		[Test]
		public void AHitAgainKeepsTheCountTowardsTheNextPayment()
		{
			var holds = new DrainHolds<string>(3);
			holds.Hold(First, 2, AllCanHold);
			Run(holds, 0, 1);
			holds.Hold(First, 20, AllCanHold);
			Assert.That(Run(holds, 2, 2), Is.EqualTo(new[] { First }));
		}

		[Test]
		public void ADrainThatHoldsAgainAfterLettingGoCountsAnew()
		{
			var holds = new DrainHolds<string>(3);
			holds.Hold(First, 2, AllCanHold);
			Run(holds, 0, 2);
			Assert.That(holds.IsHeld, Is.False, "the window ended on tick 2");
			holds.Hold(First, 50, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(Run(holds, 3, 4), Is.Empty);
				Assert.That(Run(holds, 5, 5), Is.EqualTo(new[] { First }));
			});
		}

		[Test]
		public void ADrainWhoseWindowEndsOnItsPaymentTickIsNotPaid()
		{
			var holds = new DrainHolds<string>(2);
			holds.Hold(First, 1, AllCanHold);
			Assert.That(Run(holds, 0, 1), Is.Empty);
		}

		[Test]
		public void EachDrainIsPaidInTheOrderItFirstHeld()
		{
			var holds = new DrainHolds<string>(2);
			holds.Hold(Second, 100, AllCanHold);
			holds.Hold(First, 100, AllCanHold);
			holds.Hold(Second, 100, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(2));
				Assert.That(Run(holds, 0, 1), Is.EqualTo(new[] { Second, First }));
			});
		}

		[Test]
		public void TwoDrainsThatBeganApartArePaidApart()
		{
			var holds = new DrainHolds<string>(3);
			holds.Hold(First, 100, AllCanHold);
			Run(holds, 0, 0);
			holds.Hold(Second, 100, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(Run(holds, 1, 2), Is.EqualTo(new[] { First }));
				Assert.That(Run(holds, 3, 3), Is.EqualTo(new[] { Second }));
			});
		}

		[Test]
		public void OnlyTheDrainThatCanNoLongerHoldLetsGo()
		{
			var holds = new DrainHolds<string>(1);
			holds.Hold(First, 100, AllCanHold);
			holds.Hold(Second, 100, AllCanHold);
			var paid = Run(holds, 0, 0, firer => firer != First);
			Assert.Multiple(() =>
			{
				Assert.That(paid, Is.EqualTo(new[] { Second }));
				Assert.That(holds.Count, Is.EqualTo(1));
			});
		}

		[Test]
		public void ABuildingThatPaysNothingIsHeldButNeverPays()
		{
			var holds = new DrainHolds<string>(0);
			holds.Hold(First, 100, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(Run(holds, 0, 50), Is.Empty);
				Assert.That(holds.IsHeld, Is.True);
			});
		}

		[Test]
		public void LettingGoReleasesEveryDrain()
		{
			var holds = new DrainHolds<string>(1);
			holds.Hold(First, 100, AllCanHold);
			holds.Hold(Second, 100, AllCanHold);
			holds.LetGo();
			Assert.Multiple(() =>
			{
				Assert.That(holds.IsHeld, Is.False);
				Assert.That(Run(holds, 0, 5), Is.Empty);
			});
		}
	}
}
