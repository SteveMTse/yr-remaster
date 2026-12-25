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

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// The inverse DFT of a real signal of a power-of-two length N, from its N/2 + 1 lowest bins, by a radix-2 FFT. It
	/// computes x[n] = scale · Σ X[k]·e^(2πi·kn/N) over all N bins, the upper ones the conjugates of the lower, with no
	/// division by N: the transform FFmpeg's av_tx calls an unnormalized complex-to-real DFT.
	/// </summary>
	public sealed class InverseRealDft
	{
		readonly int length;
		readonly int[] bitReversed;
		readonly float[] twiddleCos;
		readonly float[] twiddleSin;
		readonly float[] real;
		readonly float[] imaginary;

		public InverseRealDft(int length)
		{
			if (length < 4 || (length & (length - 1)) != 0)
				throw new ArgumentOutOfRangeException(nameof(length), "The length is a power of two from 4.");

			this.length = length;
			real = new float[length];
			imaginary = new float[length];
			twiddleCos = new float[length / 2];
			twiddleSin = new float[length / 2];
			for (var k = 0; k < length / 2; k++)
			{
				var angle = 2 * Math.PI * k / length;
				twiddleCos[k] = (float)Math.Cos(angle);
				twiddleSin[k] = (float)Math.Sin(angle);
			}

			bitReversed = new int[length];
			var bits = System.Numerics.BitOperations.Log2((uint)length);
			for (var i = 0; i < length; i++)
			{
				var reversed = 0;
				for (var b = 0; b < bits; b++)
					reversed |= ((i >> b) & 1) << (bits - 1 - b);

				bitReversed[i] = reversed;
			}
		}

		/// <summary>
		/// Transforms <paramref name="bins"/>, N/2 + 1 complex values as real and imaginary pairs, into the N samples of
		/// <paramref name="samples"/>. The imaginary parts of the lowest and highest bins are taken as 0.
		/// </summary>
		public void Transform(float[] bins, float[] samples, float scale)
		{
			var half = length / 2;
			for (var k = 0; k <= half; k++)
			{
				real[bitReversed[k]] = bins[2 * k];
				imaginary[bitReversed[k]] = k == 0 || k == half ? 0 : bins[2 * k + 1];
			}

			for (var k = half + 1; k < length; k++)
			{
				real[bitReversed[k]] = bins[2 * (length - k)];
				imaginary[bitReversed[k]] = -bins[2 * (length - k) + 1];
			}

			for (var size = 2; size <= length; size <<= 1)
			{
				var step = length / size;
				for (var start = 0; start < length; start += size)
				{
					for (var j = 0; j < size / 2; j++)
					{
						var c = twiddleCos[j * step];
						var s = twiddleSin[j * step];
						var even = start + j;
						var odd = even + size / 2;
						var oddReal = real[odd] * c - imaginary[odd] * s;
						var oddImaginary = real[odd] * s + imaginary[odd] * c;
						real[odd] = real[even] - oddReal;
						imaginary[odd] = imaginary[even] - oddImaginary;
						real[even] += oddReal;
						imaginary[even] += oddImaginary;
					}
				}
			}

			for (var n = 0; n < length; n++)
				samples[n] = real[n] * scale;
		}
	}
}
