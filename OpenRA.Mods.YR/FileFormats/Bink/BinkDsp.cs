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

// Ported from FFmpeg's libavcodec/binkdsp.c (revision ae122d90), Copyright (c) 2009 Konstantin Shishkov.
// FFmpeg licenses it under the LGPL 2.1 or later, whose section 3 lets this port carry the GPL (D-230).
using System;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// Bink's pixel arithmetic on 8×8 blocks: its integer inverse DCT, the doubling of a block to 16×16 and the
	/// addition of a residue. Like FFmpeg's C code, every result is stored into its byte as it is, so a sum past 255
	/// wraps round; the encoder keeps them in range.
	/// </summary>
	public sealed class BinkDsp
	{
		// The inverse DCT's constants, in 1/4096ths: cos(pi/4) and its combinations.
		const int A1 = 2896;
		const int A2 = 2217;
		const int A3 = 3784;
		const int A4 = -5352;

		readonly int[] columns = new int[64];
		readonly int[] row = new int[8];

		/// <summary>Writes the inverse DCT of <paramref name="block"/> over the 8×8 pixels at <paramref name="offset"/>.</summary>
		public void IdctPut(byte[] pixels, int offset, int stride, int[] block)
		{
			TransformColumns(block);
			for (var y = 0; y < 8; y++)
			{
				TransformRow(y);
				var line = offset + y * stride;
				for (var x = 0; x < 8; x++)
					pixels[line + x] = unchecked((byte)Rounded(row[x]));
			}
		}

		/// <summary>Adds the inverse DCT of <paramref name="block"/> to the 8×8 pixels at <paramref name="offset"/>.</summary>
		public void IdctAdd(byte[] pixels, int offset, int stride, int[] block)
		{
			TransformColumns(block);
			for (var y = 0; y < 8; y++)
			{
				TransformRow(y);
				var line = offset + y * stride;
				for (var x = 0; x < 8; x++)
					pixels[line + x] = unchecked((byte)(pixels[line + x] + Rounded(row[x])));
			}
		}

		/// <summary>Adds <paramref name="residue"/> to the 8×8 pixels at <paramref name="offset"/>.</summary>
		public static void AddResidue(byte[] pixels, int offset, int stride, short[] residue)
		{
			for (var y = 0; y < 8; y++)
			{
				var line = offset + y * stride;
				for (var x = 0; x < 8; x++)
					pixels[line + x] = unchecked((byte)(pixels[line + x] + residue[y * 8 + x]));
			}
		}

		/// <summary>Writes the 8×8 <paramref name="block"/> over the 16×16 pixels at <paramref name="offset"/>, each value as 2×2.</summary>
		public static void ScaleUp(byte[] block, byte[] pixels, int offset, int stride)
		{
			for (var y = 0; y < 8; y++)
			{
				var top = offset + 2 * y * stride;
				for (var x = 0; x < 8; x++)
				{
					var value = block[y * 8 + x];
					pixels[top + 2 * x] = pixels[top + 2 * x + 1] = value;
					pixels[top + stride + 2 * x] = pixels[top + stride + 2 * x + 1] = value;
				}
			}
		}

		/// <summary>Copies the 8×8 pixels at <paramref name="from"/> to those at <paramref name="to"/>, row by row.</summary>
		public static void Copy(byte[] source, int from, byte[] destination, int to, int stride)
		{
			for (var y = 0; y < 8; y++)
				Array.Copy(source, from + y * stride, destination, to + y * stride, 8);
		}

		/// <summary>Fills the <paramref name="size"/>×<paramref name="size"/> pixels at <paramref name="offset"/> with one value.</summary>
		public static void Fill(byte[] pixels, int offset, int stride, int size, byte value)
		{
			for (var y = 0; y < size; y++)
				Array.Fill(pixels, value, offset + y * stride, size);
		}

		static int Multiply(int x, int y) => unchecked(x * y) >> 11;

		static int Rounded(int x) => (x + 0x7F) >> 8;

		void TransformColumns(int[] block)
		{
			for (var x = 0; x < 8; x++)
			{
				// A column with no AC coefficients is its DC throughout.
				if ((block[x + 8] | block[x + 16] | block[x + 24] | block[x + 32] | block[x + 40] | block[x + 48] | block[x + 56]) == 0)
				{
					for (var y = 0; y < 8; y++)
						columns[x + 8 * y] = block[x];

					continue;
				}

				Transform(block, x, 8);
				for (var y = 0; y < 8; y++)
					columns[x + 8 * y] = row[y];
			}
		}

		void TransformRow(int y) => Transform(columns, 8 * y, 1);

		// One-dimensional transform of the 8 values from `start`, `step` apart, into `row`.
		void Transform(int[] values, int start, int step)
		{
			var s0 = values[start];
			var s1 = values[start + step];
			var s2 = values[start + 2 * step];
			var s3 = values[start + 3 * step];
			var s4 = values[start + 4 * step];
			var s5 = values[start + 5 * step];
			var s6 = values[start + 6 * step];
			var s7 = values[start + 7 * step];

			unchecked
			{
				var a0 = s0 + s4;
				var a1 = s0 - s4;
				var a2 = s2 + s6;
				var a3 = Multiply(A1, s2 - s6);
				var a4 = s5 + s3;
				var a5 = s5 - s3;
				var a6 = s1 + s7;
				var a7 = s1 - s7;
				var b0 = a4 + a6;
				var b1 = Multiply(A3, a5 + a7);
				var b2 = Multiply(A4, a5) - b0 + b1;
				var b3 = Multiply(A1, a6 - a4) - b2;
				var b4 = Multiply(A2, a7) + b3 - b1;
				row[0] = a0 + a2 + b0;
				row[1] = a1 + a3 - a2 + b2;
				row[2] = a1 - a3 + a2 + b3;
				row[3] = a0 - a2 - b4;
				row[4] = a0 - a2 + b4;
				row[5] = a1 - a3 + a2 - b3;
				row[6] = a1 + a3 - a2 - b2;
				row[7] = a0 + a2 - b0;
			}
		}
	}
}
