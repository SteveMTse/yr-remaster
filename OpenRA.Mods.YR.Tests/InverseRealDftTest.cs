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
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class InverseRealDftTest
	{
		// The sum the transform stands for, term by term: the lowest and highest bins once, the others with their
		// conjugates.
		static double Sum(float[] bins, int length, int n, double scale)
		{
			var sum = bins[0] + bins[length] * (n % 2 == 0 ? 1.0 : -1.0);
			for (var k = 1; k < length / 2; k++)
			{
				var angle = 2 * Math.PI * k * n / length;
				sum += 2 * (bins[2 * k] * Math.Cos(angle) - bins[2 * k + 1] * Math.Sin(angle));
			}

			return sum * scale;
		}

		[TestCase(4)]
		[TestCase(16)]
		[TestCase(512)]
		public void MatchesTheSumItStandsFor(int length)
		{
			var bins = new float[length + 2];
			for (var i = 0; i < bins.Length; i++)
				bins[i] = (float)Math.Sin(i * 1.7 + 0.3);

			var samples = new float[length];
			new InverseRealDft(length).Transform(bins, samples, 0.5f);
			for (var n = 0; n < length; n++)
				Assert.That(samples[n], Is.EqualTo(Sum(bins, length, n, 0.5)).Within(1e-3), $"sample {n}");
		}

		[Test]
		public void ARealBinIsACosineAndAnImaginaryBinANegativeSine()
		{
			const int Length = 32;
			var dft = new InverseRealDft(Length);
			var samples = new float[Length];

			var bins = new float[Length + 2];
			bins[2 * 3] = 1;
			dft.Transform(bins, samples, 1);
			for (var n = 0; n < Length; n++)
				Assert.That(samples[n], Is.EqualTo(2 * Math.Cos(2 * Math.PI * 3 * n / Length)).Within(1e-5));

			bins[2 * 3] = 0;
			bins[2 * 3 + 1] = 1;
			dft.Transform(bins, samples, 1);
			for (var n = 0; n < Length; n++)
				Assert.That(samples[n], Is.EqualTo(-2 * Math.Sin(2 * Math.PI * 3 * n / Length)).Within(1e-5));
		}

		[Test]
		public void TheLowestAndHighestBinsHaveNoImaginaryPart()
		{
			var bins = new float[] { 1, 5, 0, 0, 0, 0, 0, 0, 2, 7 };
			var samples = new float[8];
			new InverseRealDft(8).Transform(bins, samples, 1);
			Assert.That(samples, Is.EqualTo(new float[] { 3, -1, 3, -1, 3, -1, 3, -1 }));
		}

		[TestCase(2)]
		[TestCase(12)]
		public void RefusesLengthsItCantTransform(int length)
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new InverseRealDft(length));
		}
	}
}
