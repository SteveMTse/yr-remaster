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

using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkTreeTest
	{
		static BinkBitReader Reader(BinkBitWriter writer)
		{
			var bytes = writer.ToArray();
			var reader = new BinkBitReader();
			reader.Reset(bytes, 0, bytes.Length);
			return reader;
		}

		static int[] DecodeAll(BinkTree tree, BinkBitReader reader) =>
			Enumerable.Range(0, 16).Select(_ => tree.Decode(reader)).ToArray();

		[Test]
		public void ANewTreeCodesEachValueAsItsOwnFourBits()
		{
			var writer = new BinkBitWriter();
			foreach (var v in new[] { 9, 0, 15 })
				writer.Write(v, 4);

			var reader = Reader(writer);
			var tree = new BinkTree();
			Assert.That(new[] { tree.Decode(reader), tree.Decode(reader), tree.Decode(reader) }, Is.EqualTo(new[] { 9, 0, 15 }));
		}

		[Test]
		public void EachFixedCodeDecodesToItsSymbol()
		{
			for (var code = 1; code < 16; code++)
			{
				// A tree of this code whose values are listed in ascending order.
				var writer = new BinkBitWriter().Write(code, 4).Bit(true).Write(7, 3);
				for (var v = 0; v < 8; v++)
					writer.Write(v, 4);

				for (var s = 0; s < 16; s++)
					writer.Write(BinkTables.TreeCodes[code * 16 + s], BinkTables.TreeLengths[code * 16 + s]);

				var reader = Reader(writer);
				var tree = new BinkTree();
				tree.Read(reader);
				Assert.That(DecodeAll(tree, reader), Is.EqualTo(Enumerable.Range(0, 16).ToArray()), $"code {code}");
				Assert.That(reader.BitsLeft, Is.LessThan(8), $"code {code} read exactly its bits");
			}
		}

		[Test]
		public void EveryFixedCodeIsComplete()
		{
			// Kraft's sum of a complete prefix code is 1: no run of bits matches no symbol.
			for (var code = 0; code < 16; code++)
			{
				var longest = BinkTables.TreeLengths[code * 16 + 15];
				var sum = Enumerable.Range(0, 16).Sum(s => 1 << (longest - BinkTables.TreeLengths[code * 16 + s]));
				Assert.That(sum, Is.EqualTo(1 << longest), $"code {code}");
			}
		}

		[Test]
		public void AListedTreePutsTheRestInAscendingOrder()
		{
			// Code 0's bits make Decode read 4 bits per value, so the order can be read back directly.
			var writer = new BinkBitWriter().Write(1, 4).Bit(true).Write(2, 3).Write(9, 4).Write(3, 4).Write(12, 4);
			var reader = Reader(writer);
			var tree = new BinkTree();
			tree.Read(reader);

			var expected = new[] { 9, 3, 12, 0, 1, 2, 4, 5, 6, 7, 8, 10, 11, 13, 14, 15 };
			Assert.That(OrderOf(tree, 1), Is.EqualTo(expected));
		}

		[Test]
		public void MergingWithZerosKeepsTheAscendingOrder()
		{
			// One pass of runs of 1 and one of runs of 2: 8 merges of one bit, then 4 of two bits.
			var writer = new BinkBitWriter().Write(1, 4).Bit(false).Write(1, 2).Write(0, 16);
			var reader = Reader(writer);
			var tree = new BinkTree();
			tree.Read(reader);
			Assert.That(reader.Position, Is.EqualTo(4 + 1 + 2 + 16));
			Assert.That(OrderOf(tree, 1), Is.EqualTo(Enumerable.Range(0, 16).ToArray()));
		}

		[Test]
		public void MergingWithOnesTakesTheSecondRunFirst()
		{
			// Ones swap each pair, then put each pair of pairs the other way round.
			var writer = new BinkBitWriter().Write(1, 4).Bit(false).Write(1, 2).Write(0xFFFF, 16);
			var reader = Reader(writer);
			var tree = new BinkTree();
			tree.Read(reader);

			var expected = new[] { 3, 2, 1, 0, 7, 6, 5, 4, 11, 10, 9, 8, 15, 14, 13, 12 };
			Assert.That(OrderOf(tree, 1), Is.EqualTo(expected));
		}

		[Test]
		public void ATreeOfCodeZeroIsTheIdentityAgain()
		{
			var writer = new BinkBitWriter().Write(1, 4).Bit(false).Write(0, 2).Write(0xFF, 8).Write(0, 4);
			var reader = Reader(writer);
			var tree = new BinkTree();
			tree.Read(reader);
			tree.Read(reader);
			Assert.That(OrderOf(tree, 0), Is.EqualTo(Enumerable.Range(0, 16).ToArray()));
		}

		[Test]
		public void ATreePastTheEndIsAnError()
		{
			var reader = Reader(new BinkBitWriter().Write(0, 8));
			reader.Skip(5);
			Assert.Throws<InvalidDataException>(() => new BinkTree().Read(reader));
		}

		// The tree's values in the order of its symbols, decoded from the fixed code's own codes.
		static int[] OrderOf(BinkTree tree, int code)
		{
			var writer = new BinkBitWriter();
			for (var s = 0; s < 16; s++)
				writer.Write(BinkTables.TreeCodes[code * 16 + s], BinkTables.TreeLengths[code * 16 + s]);

			return DecodeAll(tree, Reader(writer));
		}
	}
}
