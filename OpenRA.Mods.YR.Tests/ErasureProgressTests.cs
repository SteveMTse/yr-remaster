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
	public class ErasureProgressTests
	{
		const string Rookie = "rookie";
		const string Elite = "elite";

		static readonly Func<string, bool> AllCanHold = _ => true;

		// Plays one legionnaire that hits every reload ticks, each hit holding for twice that, from tick 0, and returns
		// the number of ticks the target took to be erased.
		static int TicksToErase(int required, int rate, int reload)
		{
			var progress = new ErasureProgress<string>(required);
			for (var tick = 0; tick < 100000; tick++)
			{
				if (tick % reload == 0)
					progress.Hold(Rookie, rate, tick + 2 * reload, AllCanHold);

				if (progress.Tick(tick, AllCanHold))
					return tick + 1;
			}

			throw new InvalidOperationException("The target was never erased.");
		}

		[Test]
		public void ANewProgressHoldsNothing()
		{
			var progress = new ErasureProgress<string>(100);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Tick(0, AllCanHold), Is.False);
				Assert.That(progress.Progress, Is.Zero);
				Assert.That(progress.IsHeld, Is.False);
				Assert.That(progress.LongestHolder, Is.Null);
				Assert.That(progress.Required, Is.EqualTo(100));
			});
		}

		[Test]
		public void ABeamAddsItsRateOnEachTickBeforeItsWindowEnds()
		{
			var progress = new ErasureProgress<string>(100);
			progress.Hold(Rookie, 7, 3, AllCanHold);

			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);
			progress.Tick(2, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(progress.Progress, Is.EqualTo(21));
				Assert.That(progress.IsHeld, Is.True);
				Assert.That(progress.LongestHolder, Is.EqualTo(Rookie));
			});

			Assert.That(progress.Tick(3, AllCanHold), Is.False);
			Assert.Multiple(() =>
			{
				Assert.That(progress.IsHeld, Is.False, "the window ended on tick 3");
				Assert.That(progress.Progress, Is.Zero, "a target no beam holds is let go unharmed");
				Assert.That(progress.LongestHolder, Is.Null);
			});
		}

		[Test]
		public void TheTargetIsErasedOnTheTickTheSumReachesTheRequiredAmount()
		{
			var progress = new ErasureProgress<string>(30);
			progress.Hold(Rookie, 10, 1000, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Tick(0, AllCanHold), Is.False);
				Assert.That(progress.Tick(1, AllCanHold), Is.False);
				Assert.That(progress.Tick(2, AllCanHold), Is.True);
				Assert.That(progress.Progress, Is.EqualTo(30));
			});
		}

		[Test]
		public void TheProgressNeverPassesTheRequiredAmount()
		{
			var progress = new ErasureProgress<string>(25);
			progress.Hold(Rookie, 10, 1000, AllCanHold);
			progress.Hold(Elite, int.MaxValue, 1000, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Tick(0, AllCanHold), Is.True);
				Assert.That(progress.Progress, Is.EqualTo(25));
			});
		}

		[TestCase(600, 10, 60)]
		[TestCase(1200, 10, 120)]
		[TestCase(1201, 10, 121)]
		[TestCase(5, 10, 1)]
		public void TheEraseTimeIsTheRequiredAmountOverTheRateRoundedUp(int required, int rate, int ticks)
		{
			Assert.That(TicksToErase(required, rate, 5), Is.EqualTo(ticks));
		}

		[TestCase(1)]
		[TestCase(3)]
		[TestCase(7)]
		[TestCase(40)]
		public void TheEraseTimeDoesNotDependOnHowOftenTheBeamHits(int reload)
		{
			Assert.That(TicksToErase(900, 10, reload), Is.EqualTo(90));
		}

		[Test]
		public void TwoBeamsAddUp()
		{
			var progress = new ErasureProgress<string>(100);
			progress.Hold(Rookie, 10, 1000, AllCanHold);
			progress.Hold(Elite, 15, 1000, AllCanHold);

			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);
			Assert.That(progress.Progress, Is.EqualTo(50));
		}

		[Test]
		public void ABeamThatHitsAgainTakesItsNewRateAndWindowInsteadOfAddingASecondBeam()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 2, AllCanHold);
			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);

			// A hit on the tick its window ends, before the target ticks, keeps the beam holding.
			progress.Hold(Rookie, 20, 4, AllCanHold);
			progress.Tick(2, AllCanHold);
			progress.Tick(3, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Progress, Is.EqualTo(10 + 10 + 20 + 20));
				Assert.That(progress.Tick(4, AllCanHold), Is.False);
				Assert.That(progress.IsHeld, Is.False);
			});
		}

		[Test]
		public void TheBeamThatHasHeldTheTargetLongestIsCredited()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 2, AllCanHold);
			progress.Hold(Elite, 10, 100, AllCanHold);
			progress.Hold(Rookie, 10, 3, AllCanHold);
			Assert.That(progress.LongestHolder, Is.EqualTo(Rookie), "a beam that hits again keeps its place");

			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);
			progress.Tick(2, AllCanHold);
			progress.Tick(3, AllCanHold);
			Assert.That(progress.LongestHolder, Is.EqualTo(Elite), "the first beam let go on tick 3");

			progress.Hold(Rookie, 10, 100, AllCanHold);
			Assert.That(progress.LongestHolder, Is.EqualTo(Elite), "a beam that holds again comes after the others");
		}

		[Test]
		public void WhatABeamAddedStaysWhileAnotherHoldsTheTarget()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 2, AllCanHold);
			progress.Hold(Elite, 1, 100, AllCanHold);

			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);
			progress.Tick(2, AllCanHold);
			Assert.Multiple(() =>
			{
				Assert.That(progress.IsHeld, Is.True);
				Assert.That(progress.Progress, Is.EqualTo(11 + 11 + 1));
			});
		}

		[Test]
		public void ATargetLetGoStartsFromZeroWhenABeamHoldsItAgain()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 2, AllCanHold);
			progress.Tick(0, AllCanHold);
			progress.Tick(1, AllCanHold);
			progress.Tick(2, AllCanHold);

			progress.Hold(Rookie, 10, 10, AllCanHold);
			progress.Tick(5, AllCanHold);
			Assert.That(progress.Progress, Is.EqualTo(10));
		}

		[Test]
		public void ABeamWhoseWindowEndsByTheTickAddsNothing()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 4, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.IsHeld, Is.True, "the beam holds the target from its hit");
				Assert.That(progress.Tick(4, AllCanHold), Is.False);
				Assert.That(progress.IsHeld, Is.False);
				Assert.That(progress.Progress, Is.Zero);
			});
		}

		[Test]
		public void ABeamWhoseFirerCanNoLongerHoldLetsGoAtOnce()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 100, AllCanHold);
			progress.Hold(Elite, 1, 100, AllCanHold);
			progress.Tick(0, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Tick(1, firer => firer != Rookie), Is.False);
				Assert.That(progress.LongestHolder, Is.EqualTo(Elite), "the rookie's beam let go though its window goes on");
				Assert.That(progress.Progress, Is.EqualTo(11 + 1));
				Assert.That(progress.Tick(2, _ => false), Is.False);
				Assert.That(progress.IsHeld, Is.False);
				Assert.That(progress.Progress, Is.Zero, "a target its last firer can no longer hold is let go unharmed");
			});
		}

		[Test]
		public void AHitFromAFirerThatCanNoLongerHoldHoldsNothing()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 100, _ => false);

			Assert.Multiple(() =>
			{
				Assert.That(progress.IsHeld, Is.False, "a firer that died before its beam landed holds nothing");
				Assert.That(progress.Tick(0, AllCanHold), Is.False);
				Assert.That(progress.Progress, Is.Zero);
			});
		}

		[Test]
		public void AHitFromAFirerThatCanNoLongerHoldLeavesTheOtherBeamsAsTheyWere()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 100, AllCanHold);
			progress.Tick(0, AllCanHold);
			progress.Hold(Elite, 20, 100, firer => firer != Elite);

			Assert.Multiple(() =>
			{
				Assert.That(progress.LongestHolder, Is.EqualTo(Rookie));
				Assert.That(progress.Tick(1, AllCanHold), Is.False);
				Assert.That(progress.Progress, Is.EqualTo(20), "only the rookie's beam adds");
			});
		}

		[Test]
		public void LettingGoFreesTheTargetAndSetsItsProgressBackToZero()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 100, AllCanHold);
			progress.Hold(Elite, 20, 100, AllCanHold);
			progress.Tick(0, AllCanHold);

			progress.LetGo();

			Assert.Multiple(() =>
			{
				Assert.That(progress.IsHeld, Is.False);
				Assert.That(progress.LongestHolder, Is.Null);
				Assert.That(progress.Progress, Is.Zero);
				Assert.That(progress.Tick(1, AllCanHold), Is.False, "no beam holds the target, whatever its window");
				Assert.That(progress.Progress, Is.Zero);
			});
		}

		[Test]
		public void ABeamAfterLettingGoStartsFromZeroAfterTheBeamsThatHoldAnew()
		{
			var progress = new ErasureProgress<string>(1000);
			progress.Hold(Rookie, 10, 100, AllCanHold);
			progress.Tick(0, AllCanHold);
			progress.LetGo();

			progress.Hold(Elite, 20, 100, AllCanHold);
			progress.Hold(Rookie, 10, 100, AllCanHold);
			progress.Tick(1, AllCanHold);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Progress, Is.EqualTo(30));
				Assert.That(progress.LongestHolder, Is.EqualTo(Elite), "the rookie's beam from before the target was let go counts for nothing");
			});
		}

		// A firer may be a value that holds only while what it stands for is unchanged, as a target of an actor does until
		// the actor changes hands: a hit with the new value is a new beam, which comes after the others, and the old value's
		// beam lets go once it can no longer hold, though its window runs on.
		[Test]
		public void AHitFromAFirerInNewHandsIsANewBeamAndTheOldOneLetsGo()
		{
			var progress = new ErasureProgress<(string Name, int Hands)>(1000);
			progress.Hold((Rookie, 1), 10, 100, _ => true);
			progress.Hold((Elite, 1), 20, 100, _ => true);
			progress.Hold((Rookie, 2), 10, 100, _ => true);
			progress.Tick(0, _ => true);
			var addedByThree = progress.Progress;

			progress.Tick(1, firer => firer != (Rookie, 1));

			Assert.Multiple(() =>
			{
				Assert.That(addedByThree, Is.EqualTo(40), "the rookie's two hits, from different hands, are two beams");
				Assert.That(progress.Progress, Is.EqualTo(70));
				Assert.That(progress.LongestHolder, Is.EqualTo((Elite, 1)), "the beam from the rookie's new hands came last");
			});
		}

		[Test]
		public void AValueFirerThatCanNoLongerHoldFreesTheTarget()
		{
			var progress = new ErasureProgress<(string Name, int Hands)>(1000);
			progress.Hold((Rookie, 1), 10, 100, _ => true);
			progress.Tick(0, _ => true);

			Assert.Multiple(() =>
			{
				Assert.That(progress.Tick(1, firer => firer.Hands != 1), Is.False);
				Assert.That(progress.IsHeld, Is.False);
				Assert.That(progress.Progress, Is.Zero);
				Assert.That(progress.LongestHolder, Is.EqualTo(default((string, int))));
			});
		}

		[TestCase(0)]
		[TestCase(-1)]
		public void ARequiredAmountBelowOneIsRefused(int required)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new ErasureProgress<string>(required));
		}

		[Test]
		public void ABeamWithoutAFirerOrARateIsRefused()
		{
			var progress = new ErasureProgress<string>(100);

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentNullException>(() => progress.Hold(null, 10, 10, AllCanHold));
				Assert.Throws<ArgumentOutOfRangeException>(() => progress.Hold(Rookie, 0, 10, AllCanHold));
				Assert.That(progress.IsHeld, Is.False);
			});
		}
	}
}
