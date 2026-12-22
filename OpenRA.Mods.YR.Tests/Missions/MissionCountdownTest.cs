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
	public class MissionCountdownTest
	{
		[Test]
		public void ItStandsUntilItIsSet()
		{
			var countdown = new MissionCountdown();
			Assert.That(countdown.Tick(), Is.False);
			Assert.That(countdown.IsRunning, Is.False);
			Assert.That(countdown.TicksLeft, Is.Zero);
		}

		[Test]
		public void ItRunsOutInTheTickThatTakesTheLastOfItsTime()
		{
			var countdown = new MissionCountdown();
			countdown.Set(1);
			for (var i = 1; i < MissionTime.TicksPerSecond; i++)
				Assert.That(countdown.Tick(), Is.False);

			Assert.That(countdown.Tick(), Is.True);
			Assert.That(countdown.Tick(), Is.False, "it runs out only once");
			Assert.That(countdown.TicksLeft, Is.Zero);
		}

		[Test]
		public void ItKeepsItsTimeWhileItIsStopped()
		{
			var countdown = new MissionCountdown();
			countdown.Set(1);
			countdown.Tick();
			countdown.Stop();
			Assert.That(countdown.Tick(), Is.False);
			Assert.That(countdown.TicksLeft, Is.EqualTo(MissionTime.TicksPerSecond - 1));

			countdown.Start();
			countdown.Tick();
			Assert.That(countdown.TicksLeft, Is.EqualTo(MissionTime.TicksPerSecond - 2));
		}

		[Test]
		public void StartedAgainAfterItRanOutItStands()
		{
			var countdown = new MissionCountdown();
			countdown.Set(1);
			for (var i = 0; i < MissionTime.TicksPerSecond; i++)
				countdown.Tick();

			countdown.Start();
			Assert.That(countdown.IsRunning, Is.False);
			Assert.That(countdown.Tick(), Is.False);

			countdown.Set(1);
			countdown.Stop();
			countdown.Start();
			Assert.That(countdown.IsRunning, Is.True, "it has a time again");
		}

		[Test]
		public void StartedWithoutATimeItRunsOutAtOnce()
		{
			var countdown = new MissionCountdown();
			countdown.Start();
			Assert.That(countdown.Tick(), Is.True);
			Assert.That(countdown.TicksLeft, Is.Zero);
		}

		[TestCase(0, 0)]
		[TestCase(1, 1)]
		[TestCase(15, 1)]
		[TestCase(16, 2)]
		[TestCase(900, 60)]
		public void ASecondShowsUntilItIsOver(int ticks, int seconds)
		{
			Assert.That(MissionTime.SecondsLeft(ticks), Is.EqualTo(seconds));
		}
	}
}
