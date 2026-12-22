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
	public class CameraGlideTest
	{
		static readonly WPos From = new(1000, 2000, 0);
		static readonly WPos To = new(5000, 2000, 0);

		static CameraGlide Aged(CameraGlide glide, int ticks)
		{
			for (var i = 0; i < ticks; i++)
				glide.Tick();

			return glide;
		}

		[Test]
		public void TheViewGoesItsSpeedInEveryTick()
		{
			var glide = new CameraGlide(From, To, new WDist(1000));
			Assert.That(glide.PositionAfter(0), Is.EqualTo(From));
			Assert.That(Aged(glide, 1).PositionAfter(0), Is.EqualTo(new WPos(2000, 2000, 0)));
			Assert.That(Aged(glide, 2).PositionAfter(0), Is.EqualTo(new WPos(4000, 2000, 0)));
			Assert.That(glide.IsOver, Is.False);
			Assert.That(Aged(glide, 1).PositionAfter(0), Is.EqualTo(To));
			Assert.That(glide.IsOver, Is.True);
		}

		[Test]
		public void BetweenTwoTicksTheViewMovesOn()
		{
			var glide = Aged(new CameraGlide(From, To, new WDist(1000)), 1);
			Assert.That(glide.PositionAfter(0.25f), Is.EqualTo(new WPos(2250, 2000, 0)));
			Assert.That(glide.PositionAfter(1), Is.EqualTo(new WPos(3000, 2000, 0)), "where the next tick finds it");
		}

		[Test]
		public void TheViewNeverPassesItsEnd()
		{
			var glide = Aged(new CameraGlide(From, To, new WDist(1000)), 4);
			Assert.That(glide.PositionAfter(0.5f), Is.EqualTo(To));
			Assert.That(Aged(glide, 9).PositionAfter(1), Is.EqualTo(To));
		}

		[Test]
		public void AWayThatIsNoWholeNumberOfTicksLongTakesTheLastTickToo()
		{
			var glide = new CameraGlide(From, To, new WDist(3000));
			Assert.That(Aged(glide, 1).IsOver, Is.False);
			Assert.That(glide.PositionAfter(0), Is.EqualTo(new WPos(3000, 2000, 0)), "at one steady speed");
			Assert.That(Aged(glide, 1).IsOver, Is.True);
		}

		[Test]
		public void AGlideToWhereTheViewIsIsOverInATick()
		{
			var glide = new CameraGlide(From, From, new WDist(1000));
			Assert.That(glide.PositionAfter(0.5f), Is.EqualTo(From));
			Assert.That(Aged(glide, 1).IsOver, Is.True);
		}

		[Test]
		public void AcrossAWholeMapTheViewStaysOnItsWay()
		{
			var glide = Aged(new CameraGlide(WPos.Zero, new WPos(256000, 0, 0), new WDist(128)), 1000);
			Assert.That(glide.PositionAfter(0.5f), Is.EqualTo(new WPos(128064, 0, 0)));
		}
	}
}
