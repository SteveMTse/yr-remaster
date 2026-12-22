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
	public class SmokeMotionTests
	{
		// The heights after each of the first ticks.
		static int[] Heights(int riseSpeed, int slowing, int ticks)
		{
			var motion = new SmokeMotion(new WDist(riseSpeed), slowing);
			var heights = new List<int>();
			for (var i = 0; i < ticks; i++)
			{
				motion.Tick();
				heights.Add(motion.Height.Length);
			}

			return heights.ToArray();
		}

		[Test]
		public void ANewParticleHasNotRisen()
		{
			Assert.That(new SmokeMotion(new WDist(40), 100).Height, Is.EqualTo(WDist.Zero));
		}

		[Test]
		public void ItRisesByItsSpeedAndThenLosesAShareOfIt()
		{
			Assert.That(Heights(40, 100, 5), Is.EqualTo(new[] { 40, 76, 108, 137, 163 }));
		}

		[Test]
		public void ASlowParticleStillSlows()
		{
			Assert.That(Heights(3, 80, 4), Is.EqualTo(new[] { 3, 5, 8, 10 }));
		}

		[Test]
		public void WithoutSlowingItRisesEvenly()
		{
			Assert.That(Heights(12, 0, 3), Is.EqualTo(new[] { 12, 24, 36 }));
		}

		[Test]
		public void ItStopsWhenItLosesAllItsSpeed()
		{
			Assert.That(Heights(30, 1000, 3), Is.EqualTo(new[] { 30, 30, 30 }));
		}

		[Test]
		public void WithoutSpeedItStaysDown()
		{
			Assert.That(Heights(0, 500, 2), Is.EqualTo(new[] { 0, 0 }));
		}

		[TestCase(-1, 100, TestName = "A sinking particle")]
		[TestCase(40, -1, TestName = "A slowing below none")]
		[TestCase(40, 1001, TestName = "A slowing above all")]
		public void ItRefuses(int riseSpeed, int slowing)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new SmokeMotion(new WDist(riseSpeed), slowing));
		}
	}
}
