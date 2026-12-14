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
	public class BallisticArcTests
	{
		static readonly WPos Origin = new(0, 0, 0);
		static readonly WAngle Diagonal = new(128);

		[TestCase(100, -200, 50, 9000, 4000, 700, 100, 0, 1448)]
		[TestCase(100, -200, 50, 9000, 4000, 700, 100, 333, 1448)]
		[TestCase(100, -200, 50, 9000, 4000, 700, 100, 724, 1448)]
		[TestCase(100, -200, 50, 9000, 4000, 700, 100, 1447, 1448)]
		[TestCase(100, -200, 50, 9000, 4000, 700, 100, 1448, 1448)]
		[TestCase(9000, 4000, 700, 100, -200, 50, 60, 517, 1000)]
		[TestCase(9000, 4000, 700, 100, -200, 50, 0, 517, 1000)]
		[TestCase(0, 0, 0, 20480, 0, 0, 128, 7, 20)]
		public void PositionMatchesLerpQuadraticWhereItDoesNotOverflow(
			int sx, int sy, int sz, int tx, int ty, int tz, int pitch, int travelled, int total)
		{
			var source = new WPos(sx, sy, sz);
			var target = new WPos(tx, ty, tz);
			var launchPitch = new WAngle(pitch);

			Assert.That(BallisticArc.Position(source, target, launchPitch, travelled, total),
				Is.EqualTo(WPos.LerpQuadratic(source, target, launchPitch, travelled, total)));
		}

		[Test]
		public void PositionAtRealDistancesIsOnTheArc()
		{
			var target = new WPos(20480, 0, 0);

			Assert.Multiple(() =>
			{
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 0, 20480), Is.EqualTo(Origin));
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 5120, 20480), Is.EqualTo(new WPos(5120, 0, 3836)));
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 10240, 20480), Is.EqualTo(new WPos(10240, 0, 5115)));
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 20480, 20480), Is.EqualTo(target));
			});
		}

		[Test]
		public void PitchAtRealDistancesFollowsTheArc()
		{
			var target = new WPos(20480, 0, 0);

			Assert.Multiple(() =>
			{
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 0, 20480), Is.EqualTo(Diagonal));
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 10240, 20480), Is.EqualTo(WAngle.Zero));
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 20480, 20480), Is.EqualTo(new WAngle(896)));
			});
		}

		// Both of the engine's methods overflow at this length: LerpQuadratic's divisor and ArcTan's scaled y.
		[Test]
		public void AnArcLongerThanTheEnginesMethodsTakeKeepsItsShape()
		{
			var target = new WPos(2000000, 0, 0);

			Assert.Multiple(() =>
			{
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 500000, 2000000),
					Is.EqualTo(new WPos(500000, 0, 374633)));
				Assert.That(BallisticArc.Position(Origin, target, Diagonal, 1000000, 2000000),
					Is.EqualTo(new WPos(1000000, 0, 499511)));
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 0, 2000000), Is.EqualTo(Diagonal));
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 1000000, 2000000), Is.EqualTo(WAngle.Zero));
				Assert.That(BallisticArc.Pitch(Origin, target, Diagonal, 2000000, 2000000), Is.EqualTo(new WAngle(896)));
			});
		}

		[Test]
		public void AnArcLaunchedLevelIsAStraightLineAtItsSlope()
		{
			var target = new WPos(10240, 0, 10240);

			Assert.Multiple(() =>
			{
				Assert.That(BallisticArc.Pitch(Origin, target, WAngle.Zero, 0, 20), Is.EqualTo(Diagonal));
				Assert.That(BallisticArc.Pitch(Origin, target, WAngle.Zero, 10, 20), Is.EqualTo(Diagonal));
				Assert.That(BallisticArc.Pitch(Origin, target, WAngle.Zero, 20, 20), Is.EqualTo(Diagonal));
			});
		}

		[Test]
		public void PitchToATargetStraightAboveIsVertical()
		{
			Assert.That(BallisticArc.Pitch(Origin, new WPos(0, 0, 10240), Diagonal, 0, 20), Is.EqualTo(new WAngle(256)));
		}

		[TestCase(0)]
		[TestCase(-1)]
		public void ThrowsForAnArcWithoutLength(int total)
		{
			var target = new WPos(10240, 0, 10240);

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Position(Origin, target, Diagonal, 0, total));
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Pitch(Origin, target, Diagonal, 0, total));
			});
		}

		[TestCase(-1)]
		[TestCase(21)]
		public void ThrowsWhenTravelledIsOffTheArc(int travelled)
		{
			var target = new WPos(10240, 0, 10240);

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Position(Origin, target, Diagonal, travelled, 20));
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Pitch(Origin, target, Diagonal, travelled, 20));
			});
		}

		[TestCase(256)]
		[TestCase(768)]
		public void ThrowsForAVerticalLaunch(int pitch)
		{
			var target = new WPos(10240, 0, 0);
			var launchPitch = new WAngle(pitch);

			Assert.Multiple(() =>
			{
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Position(Origin, target, launchPitch, 5, 20));
				Assert.Throws<ArgumentOutOfRangeException>(() => BallisticArc.Pitch(Origin, target, launchPitch, 5, 20));
			});
		}
	}
}
