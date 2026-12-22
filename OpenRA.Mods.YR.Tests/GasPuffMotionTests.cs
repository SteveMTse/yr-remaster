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
	public class GasPuffMotionTests
	{
		static readonly WPos Start = new(1024, 2048, 0);
		static readonly WVec Step = new(8, -16, 0);

		// Lives the puff's ticks until it is over, and returns the ages at which it pulsed.
		static List<int> PulseAges(GasPuffMotion puff)
		{
			var ages = new List<int>();
			while (!puff.IsOver)
				if (puff.Tick())
					ages.Add(puff.Age);

			return ages;
		}

		[TestCase(0)]
		[TestCase(-5)]
		public void ALifetimeBelowOneIsRefused(int lifetime)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new GasPuffMotion(Start, Step, lifetime, 3));
		}

		[TestCase(0)]
		[TestCase(-2)]
		public void APulseIntervalBelowOneIsRefused(int pulseInterval)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new GasPuffMotion(Start, Step, 10, pulseInterval));
		}

		[Test]
		public void ANewPuffIsWhereItStartsAndHasLivedNoTick()
		{
			var puff = new GasPuffMotion(Start, Step, 10, 3);
			Assert.Multiple(() =>
			{
				Assert.That(puff.Position, Is.EqualTo(Start));
				Assert.That(puff.Age, Is.Zero);
				Assert.That(puff.IsOver, Is.False);
				Assert.That(puff.Step, Is.EqualTo(Step));
				Assert.That(puff.Lifetime, Is.EqualTo(10));
				Assert.That(puff.PulseInterval, Is.EqualTo(3));
			});
		}

		[Test]
		public void APuffMovesByItsStepOnEachTick()
		{
			var puff = new GasPuffMotion(Start, Step, 10, 3);
			puff.Tick();
			puff.Tick();
			puff.Tick();
			Assert.Multiple(() =>
			{
				Assert.That(puff.Position, Is.EqualTo(Start + 3 * Step));
				Assert.That(puff.Age, Is.EqualTo(3));
			});
		}

		[Test]
		public void APuffPulsesOnEveryIntervalOfItsLife()
		{
			Assert.That(PulseAges(new GasPuffMotion(Start, Step, 10, 3)), Is.EqualTo(new[] { 3, 6, 9 }));
		}

		[Test]
		public void APuffWhoseLifeIsAMultipleOfItsIntervalPulsesOnItsLastTick()
		{
			Assert.That(PulseAges(new GasPuffMotion(Start, Step, 6, 3)), Is.EqualTo(new[] { 3, 6 }));
		}

		[Test]
		public void APuffWhoseIntervalOutlastsItsLifeNeverPulses()
		{
			Assert.That(PulseAges(new GasPuffMotion(Start, Step, 4, 5)), Is.Empty);
		}

		[Test]
		public void TheShortestPuffLivesOneTickAndPulsesOnIt()
		{
			var puff = new GasPuffMotion(Start, Step, 1, 1);
			Assert.Multiple(() =>
			{
				Assert.That(PulseAges(puff), Is.EqualTo(new[] { 1 }));
				Assert.That(puff.Position, Is.EqualTo(Start + Step));
			});
		}

		[Test]
		public void AnIntervalOfOnePulsesOnEveryTick()
		{
			Assert.That(PulseAges(new GasPuffMotion(Start, Step, 3, 1)), Is.EqualTo(new[] { 1, 2, 3 }));
		}

		[Test]
		public void APuffIsOverOnceItHasLivedItsLifetime()
		{
			var puff = new GasPuffMotion(Start, Step, 2, 5);
			puff.Tick();
			Assert.That(puff.IsOver, Is.False);
			puff.Tick();
			Assert.That(puff.IsOver, Is.True);
		}

		[Test]
		public void APuffThatIsOverNeitherMovesNorPulses()
		{
			var puff = new GasPuffMotion(Start, Step, 2, 1);
			puff.Tick();
			puff.Tick();
			var end = puff.Position;
			Assert.Multiple(() =>
			{
				Assert.That(puff.Tick(), Is.False);
				Assert.That(puff.Position, Is.EqualTo(end));
				Assert.That(puff.Age, Is.EqualTo(2));
			});
		}

		[Test]
		public void AStillPuffStaysWhereItStarts()
		{
			var puff = new GasPuffMotion(Start, WVec.Zero, 5, 2);
			PulseAges(puff);
			Assert.That(puff.Position, Is.EqualTo(Start));
		}
	}
}
