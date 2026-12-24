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
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class SparkColorsTests
	{
		static readonly Color Yellow = Color.FromArgb(255, 255, 0);
		static readonly Color Red = Color.FromArgb(255, 0, 0);
		static readonly Color Black = Color.FromArgb(0, 0, 0);
		static readonly Color[] Fading = { Yellow, Red, Black };

		// The colour after each of the first ticks.
		static Color[] After(Color[] colors, int speed, int ticks)
		{
			var spark = new SparkColors(colors, speed);
			var seen = new Color[ticks];
			for (var i = 0; i < ticks; i++)
			{
				spark.Tick();
				seen[i] = spark.Current;
			}

			return seen;
		}

		[Test]
		public void ANewSparkHasItsFirstColour()
		{
			Assert.That(new SparkColors(Fading, 250).Current, Is.EqualTo(Yellow));
		}

		[Test]
		public void ItGoesItsShareOfTheWayOnEachTick()
		{
			Assert.That(After(Fading, 250, 5), Is.EqualTo(new[]
			{
				Color.FromArgb(255, 192, 0), Color.FromArgb(255, 128, 0), Color.FromArgb(255, 64, 0), Red, Color.FromArgb(192, 0, 0)
			}));
		}

		[Test]
		public void ItKeepsTheLastColour()
		{
			var seen = After(Fading, 250, 9);
			Assert.That(new[] { seen[7], seen[8] }, Is.EqualTo(new[] { Black, Black }));
		}

		[Test]
		public void WhatGoesPastTheNextColourCountsOn()
		{
			Assert.That(
				After(Fading, 400, 3),
				Is.EqualTo(new[] { Color.FromArgb(255, 153, 0), Color.FromArgb(255, 51, 0), Color.FromArgb(204, 0, 0) }));
		}

		[Test]
		public void AWholeWayATickIsAColourATick()
		{
			Assert.That(After(Fading, 1000, 3), Is.EqualTo(new[] { Red, Black, Black }));
		}

		[Test]
		public void AFastSparkPassesSeveralColoursInATick()
		{
			Assert.That(After(Fading, 2500, 1), Is.EqualTo(new[] { Black }));
		}

		[Test]
		public void ASparkOfOneColourKeepsIt()
		{
			Assert.That(After(new[] { Red }, 300, 2), Is.EqualTo(new[] { Red, Red }));
		}

		[Test]
		public void WithoutSpeedItKeepsItsFirstColour()
		{
			Assert.That(After(new[] { Yellow, Red }, 0, 3)[2], Is.EqualTo(Yellow));
		}

		[Test]
		public void NoColoursAreRefused()
		{
			Assert.Throws<ArgumentException>(() => new SparkColors(Array.Empty<Color>(), 250));
		}

		[Test]
		public void ColoursThatGoBackAreRefused()
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new SparkColors(Fading, -1));
		}
	}
}
