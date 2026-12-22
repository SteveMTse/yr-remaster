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
	public class TimedHoldsTests
	{
		static bool AllCanHold<TFirer>(TFirer firer) => true;
		static bool NoneCanHold<TFirer>(TFirer firer) => false;

		[Test]
		public void TheFirstHitHolds()
		{
			var holds = new TimedHolds<string, int>();
			var hold = holds.Take("a", 10, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(1));
				Assert.That(holds[0].Firer, Is.EqualTo("a"));
				Assert.That(holds[0].State, Is.EqualTo(0));
				Assert.That(hold, Is.SameAs(holds[0]));
			});
		}

		[Test]
		public void TheHoldsStandInTheOrderInWhichTheFirersTookTheTarget()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);
			holds.Take("b", 10, AllCanHold);
			holds.Take("c", 10, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(3));
				Assert.That(holds[0].Firer, Is.EqualTo("a"));
				Assert.That(holds[1].Firer, Is.EqualTo("b"));
				Assert.That(holds[2].Firer, Is.EqualTo("c"));
			});
		}

		[Test]
		public void AFirerThatHitsAgainKeepsItsPlaceAndItsState()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);
			holds.Take("b", 10, AllCanHold);
			holds[0].State = 7;
			holds.Take("a", 15, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(2));
				Assert.That(holds[0].Firer, Is.EqualTo("a"));
				Assert.That(holds[1].Firer, Is.EqualTo("b"));
				Assert.That(holds[0].State, Is.EqualTo(7));
			});
		}

		[TestCase(9, 1)]
		[TestCase(10, 0)]
		[TestCase(12, 0)]
		public void AHoldLastsUntilItsWindowEnds(int tick, int held)
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);
			holds.LetGoOfEnded(tick, AllCanHold);

			Assert.That(holds.Count, Is.EqualTo(held));
		}

		[TestCase(5, 20)]
		[TestCase(20, 5)]
		public void AHitsWindowReplacesTheOneBefore(int before, int after)
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", before, AllCanHold);
			holds.Take("a", after, AllCanHold);

			holds.LetGoOfEnded(after - 1, AllCanHold);
			Assert.That(holds.Count, Is.EqualTo(1), "it is held until the new window ends");

			holds.LetGoOfEnded(after, AllCanHold);
			Assert.That(holds.Count, Is.Zero, "it is let go as the new window ends");
		}

		[Test]
		public void AFirerThatComesBackAfterItWasLetGoStandsLastAndStartsWithAFreshState()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 5, AllCanHold);
			holds[0].State = 7;
			holds.Take("b", 20, AllCanHold);

			holds.LetGoOfEnded(5, AllCanHold);
			Assert.That(holds.Count, Is.EqualTo(1), "a is let go at tick 5");
			Assert.That(holds[0].Firer, Is.EqualTo("b"));

			holds.Take("a", 10, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(2));
				Assert.That(holds[0].Firer, Is.EqualTo("b"));
				Assert.That(holds[1].Firer, Is.EqualTo("a"));
				Assert.That(holds[1].State, Is.EqualTo(0));
			});
		}

		[Test]
		public void AFirerThatCantHoldTheTargetGetsNoHold()
		{
			var holds = new TimedHolds<string, int>();
			var hold = holds.Take("a", 10, NoneCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(hold, Is.Null);
				Assert.That(holds.Count, Is.Zero);
			});
		}

		[Test]
		public void ARefusedHitDoesNotLengthenTheHold()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);

			Assert.That(holds.Take("a", 20, NoneCanHold), Is.Null);

			holds.LetGoOfEnded(10, AllCanHold);
			Assert.That(holds.Count, Is.Zero);
		}

		[Test]
		public void AFirerThatCanNoLongerHoldTheTargetIsLetGoBeforeItsWindowEnds()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);
			holds.LetGoOfEnded(1, NoneCanHold);

			Assert.That(holds.Count, Is.Zero);
		}

		[Test]
		public void LettingGoInTheMiddleKeepsTheOthersOrder()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 20, AllCanHold);
			holds.Take("b", 20, AllCanHold);
			holds.Take("c", 20, AllCanHold);
			holds.Take("d", 20, AllCanHold);

			holds.LetGoOfEnded(1, firer => firer != "b");

			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(3));
				Assert.That(holds[0].Firer, Is.EqualTo("a"));
				Assert.That(holds[1].Firer, Is.EqualTo("c"));
				Assert.That(holds[2].Firer, Is.EqualTo("d"));
			});
		}

		[Test]
		public void LetGoEndsEveryHold()
		{
			var holds = new TimedHolds<string, int>();
			holds.Take("a", 10, AllCanHold);
			holds.Take("b", 10, AllCanHold);
			holds.LetGo();

			Assert.That(holds.Count, Is.Zero, "target is not held");

			holds.Take("c", 20, AllCanHold);
			Assert.That(holds.Count, Is.EqualTo(1), "target can be taken again");
		}

		[Test]
		public void NoFirerAtAllIsRefusedWithAnArgumentNullException()
		{
			var holds = new TimedHolds<string, int>();
			Assert.Throws<ArgumentNullException>(() => holds.Take(null, 10, AllCanHold));
		}

		[Test]
		public void FirersThatAreEqualCountAsOne()
		{
			var holds = new TimedHolds<(string, int), int>();
			var hold = holds.Take(("a", 1), 10, AllCanHold);
			var holdOfItsEqual = holds.Take(("a", 1), 20, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(holds.Count, Is.EqualTo(1));
				Assert.That(holdOfItsEqual, Is.SameAs(hold));
			});
		}
	}
}
