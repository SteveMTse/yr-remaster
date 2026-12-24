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
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ActorEyesTest
	{
		static readonly CPos Cell = new(10, 4);
		static readonly WPos Spot = new(5000, 7000, 0);
		static readonly WDist Threshold = new(256);

		[Test]
		public void ASightLooksAgainInAnotherCellOfTheShroud()
		{
			Assert.That(ActorEyes.LooksAgain(Cell, Spot, new CPos(11, 4), Spot, Threshold), Is.True);
		}

		[TestCase(0, 0, 0, false)]
		[TestCase(256, 0, 0, false)]
		[TestCase(257, 0, 0, true)]
		[TestCase(181, -181, 0, false)]
		[TestCase(-182, 181, 0, true)]
		[TestCase(0, 0, 257, true)]
		public void WithinACellASightLooksAgainOnlyBeyondItsThreshold(int x, int y, int z, bool looksAgain)
		{
			var moved = Spot + new WVec(x, y, z);
			Assert.That(ActorEyes.LooksAgain(Cell, Spot, Cell, moved, Threshold), Is.EqualTo(looksAgain));
		}

		[Test]
		public void WithoutAThresholdOnlyAnotherCellCounts()
		{
			var farOff = Spot + new WVec(9000, 0, 0);
			Assert.That(ActorEyes.LooksAgain(Cell, Spot, Cell, farOff, WDist.Zero), Is.False);
		}

		[TestCase(5)]
		[TestCase(6)]
		public void WhereAMoveEndsASightLooksFromWhereTheActorStopped(int range)
		{
			Assert.That(LooksInOwnTick(true, false, range, 5), Is.EqualTo(ActorEyes.OwnLook.Stop));
		}

		[TestCase(false, false)]
		[TestCase(true, true)]
		[TestCase(false, true)]
		public void ASightRevealsAsFarAsANewRangeWithoutAStop(bool wasMoving, bool isMoving)
		{
			Assert.That(LooksInOwnTick(wasMoving, isMoving, 6, 5), Is.EqualTo(ActorEyes.OwnLook.NewRange));
			Assert.That(LooksInOwnTick(wasMoving, isMoving, 4, 5), Is.EqualTo(ActorEyes.OwnLook.NewRange));
		}

		[Test]
		public void ASightThatComesBackFromNothingRevealsAgain()
		{
			Assert.That(LooksInOwnTick(false, false, 5, 0), Is.EqualTo(ActorEyes.OwnLook.NewRange));
			Assert.That(LooksInOwnTick(false, false, 0, 5), Is.EqualTo(ActorEyes.OwnLook.NewRange));
		}

		[TestCase(false, false)]
		[TestCase(true, true)]
		[TestCase(false, true)]
		public void ASightWithTheSameRangeLooksOnlyWhereAMoveEnds(bool wasMoving, bool isMoving)
		{
			Assert.That(LooksInOwnTick(wasMoving, isMoving, 5, 5), Is.EqualTo(ActorEyes.OwnLook.None));
		}

		static ActorEyes.OwnLook LooksInOwnTick(bool wasMoving, bool isMoving, int range, int lastRange)
		{
			return ActorEyes.LooksInOwnTick(wasMoving, isMoving, WDist.FromCells(range), WDist.FromCells(lastRange));
		}
	}
}
