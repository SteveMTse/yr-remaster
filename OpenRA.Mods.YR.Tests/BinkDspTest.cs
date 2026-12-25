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

using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkDspTest
	{
		const int Stride = 16;

		static int[] Block(int index, int value)
		{
			var block = new int[64];
			block[index] = value;
			return block;
		}

		static byte[] Row(byte[] pixels, int y, int offset = 0) => pixels.Skip(offset + y * Stride).Take(8).ToArray();

		[Test]
		public void ADcOnlyBlockIsItsDcOver256Throughout()
		{
			var pixels = new byte[Stride * 8];
			new BinkDsp().IdctPut(pixels, 0, Stride, Block(0, 128 * 256));
			for (var y = 0; y < 8; y++)
				Assert.That(Row(pixels, y), Is.All.EqualTo(128));
		}

		[Test]
		public void APixelPast255WrapsAsFFmpegsDoes()
		{
			var pixels = new byte[Stride * 8];
			new BinkDsp().IdctPut(pixels, 0, Stride, Block(0, 300 * 256));
			Assert.That(Row(pixels, 3), Is.All.EqualTo(300 - 256));
		}

		[Test]
		public void TheFirstAcTermFallsAcrossEachRow()
		{
			// Worked by hand from the transform: an x term of 2048 gives 2048, 1736, 1160, 407 and their negatives,
			// rounded by (v + 127) >> 8 to 8, 7, 5, 2, -2, -5, -7, -8.
			var pixels = new byte[Stride * 8];
			new BinkDsp().IdctPut(pixels, 0, Stride, Block(1, 2048));
			var expected = new byte[] { 8, 7, 5, 2, 254, 251, 249, 248 };
			for (var y = 0; y < 8; y++)
				Assert.That(Row(pixels, y), Is.EqualTo(expected), $"row {y}");
		}

		[Test]
		public void TheFirstAcTermDownAColumnFallsAcrossEachColumn()
		{
			var pixels = new byte[Stride * 8];
			new BinkDsp().IdctPut(pixels, 0, Stride, Block(8, 2048));
			var expected = new byte[] { 8, 7, 5, 2, 254, 251, 249, 248 };
			for (var y = 0; y < 8; y++)
				Assert.That(Row(pixels, y), Is.All.EqualTo(expected[y]), $"row {y}");
		}

		[Test]
		public void IdctAddAddsToWhatIsThere()
		{
			var pixels = Enumerable.Repeat((byte)100, Stride * 8).ToArray();
			new BinkDsp().IdctAdd(pixels, 0, Stride, Block(1, 2048));
			Assert.That(Row(pixels, 5), Is.EqualTo(new byte[] { 108, 107, 105, 102, 98, 95, 93, 92 }));
			Assert.That(pixels[8], Is.EqualTo(100), "the pixels beside the block stay");
		}

		[Test]
		public void IdctAddWrapsToo()
		{
			var pixels = Enumerable.Repeat((byte)250, Stride * 8).ToArray();
			new BinkDsp().IdctAdd(pixels, 0, Stride, Block(0, 10 * 256));
			Assert.That(Row(pixels, 0), Is.All.EqualTo(4));
		}

		[Test]
		public void AResidueIsAddedAndWraps()
		{
			var pixels = Enumerable.Repeat((byte)10, Stride * 8).ToArray();
			var residue = new short[64];
			residue[0] = -20;
			residue[9] = 5;
			BinkDsp.AddResidue(pixels, 0, Stride, residue);
			Assert.That(pixels[0], Is.EqualTo(246));
			Assert.That(pixels[Stride + 1], Is.EqualTo(15));
			Assert.That(pixels[2], Is.EqualTo(10));
		}

		[Test]
		public void ScalingUpDoublesEachValue()
		{
			var block = Enumerable.Range(0, 64).Select(i => (byte)i).ToArray();
			var pixels = new byte[Stride * 16];
			BinkDsp.ScaleUp(block, pixels, 0, Stride);
			for (var y = 0; y < 16; y++)
				for (var x = 0; x < 16; x++)
					Assert.That(pixels[y * Stride + x], Is.EqualTo(block[y / 2 * 8 + x / 2]), $"({x}, {y})");
		}

		[Test]
		public void CopyAndFillTouchOnlyTheirBlock()
		{
			var source = Enumerable.Range(0, Stride * 9).Select(i => (byte)i).ToArray();
			var destination = new byte[Stride * 9];
			BinkDsp.Copy(source, 1, destination, Stride, Stride);
			Assert.That(destination[Stride], Is.EqualTo(1));
			Assert.That(destination[Stride * 8 + 7], Is.EqualTo(Stride * 7 + 8));
			Assert.That(destination[Stride + 8], Is.Zero);

			BinkDsp.Fill(destination, 0, Stride, 8, 7);
			Assert.That(destination[Stride * 7 + 7], Is.EqualTo(7));
			Assert.That(destination[8], Is.Zero);
		}
	}
}
