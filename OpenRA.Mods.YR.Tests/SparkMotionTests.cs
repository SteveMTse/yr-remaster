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
	public class SparkMotionTests
	{
		static readonly WVec Thrown = new(10, -6, 40);
		static readonly WDist Gravity = new(24);

		[Test]
		public void ANewSparkIsWhereItStartedAtItsFirstSpeed()
		{
			var spark = new SparkMotion(Thrown, Gravity);
			Assert.Multiple(() =>
			{
				Assert.That(spark.Offset, Is.EqualTo(WVec.Zero));
				Assert.That(spark.Speed, Is.EqualTo(Thrown));
			});
		}

		[Test]
		public void ItMovesByItsSpeedAndThenFalls()
		{
			var spark = new SparkMotion(Thrown, Gravity);
			var expected = new[]
			{
				new WVec(10, -6, 40), new WVec(20, -12, 56), new WVec(30, -18, 48), new WVec(40, -24, 16), new WVec(50, -30, -40)
			};
			foreach (var offset in expected)
			{
				spark.Tick();
				Assert.That(spark.Offset, Is.EqualTo(offset));
			}
		}

		[Test]
		public void GravityTakesFromItsUpwardSpeedAfterEachTick()
		{
			var spark = new SparkMotion(Thrown, Gravity);
			spark.Tick();
			Assert.That(spark.Speed, Is.EqualTo(new WVec(10, -6, 16)));
			spark.Tick();
			Assert.That(spark.Speed, Is.EqualTo(new WVec(10, -6, -8)));
		}

		[Test]
		public void WithoutGravityItsSpeedStays()
		{
			var spark = new SparkMotion(new WVec(5, 5, 5), WDist.Zero);
			spark.Tick();
			spark.Tick();
			Assert.That(spark.Speed, Is.EqualTo(new WVec(5, 5, 5)));
		}

		[Test]
		public void GravityThatPullsUpIsRefused()
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new SparkMotion(Thrown, new WDist(-1)));
		}

		[TestCase(100, 0, 7, 70, 70, 7)]
		[TestCase(0, 100, 0, -70, 70, 0)]
		[TestCase(100, 100, 0, 0, 141, 0)]
		[TestCase(-100, 0, 0, -70, -70, 0)]
		[TestCase(50, -30, 5, 56, 14, 5)]
		[TestCase(37, -91, 3, 90, -38, 3)]
		public void ASpeedAlongTheCellAxesIsTurnedIntoTheWorlds(int alongX, int alongY, int up, int x, int y, int z)
		{
			Assert.That(SparkMotion.FromCellAxes(alongX, alongY, up), Is.EqualTo(new WVec(x, y, z)));
		}

		[Test]
		public void OppositeSpeedsStayOpposite()
		{
			Assert.That(SparkMotion.FromCellAxes(-37, 91, -3), Is.EqualTo(-SparkMotion.FromCellAxes(37, -91, 3)));
		}
	}
}
