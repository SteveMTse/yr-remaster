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

// Ported from FFmpeg's libavcodec/bink.c (revision ae122d90), Copyright (c) 2009 Konstantin Shishkov,
// Copyright (C) 2011 Peter Ross.
// FFmpeg licenses it under the LGPL 2.1 or later, whose section 3 lets this port carry the GPL (D-230).
using System;
using System.IO;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// A Huffman tree of 4-bit values: which of the 16 fixed codes it uses, and the order of the 16 values it codes. A
	/// bundle reads one at the start of each plane.
	/// </summary>
	public sealed class BinkTree
	{
		const int Codes = 16;

		// For each of the 16 codes, a lookup by its longest code's worth of bits: the symbol and the bits it takes.
		static readonly byte[][] Symbols = new byte[Codes][];
		static readonly byte[][] Lengths = new byte[Codes][];
		static readonly int[] LongestCode = new int[Codes];

		readonly byte[] values = new byte[Codes];
		int code;

		static BinkTree()
		{
			for (var t = 0; t < Codes; t++)
			{
				var longest = BinkTables.TreeLengths[t * Codes + Codes - 1];
				var symbols = new byte[1 << longest];
				var lengths = new byte[1 << longest];
				for (var s = 0; s < Codes; s++)
				{
					var bits = BinkTables.TreeCodes[t * Codes + s];
					var length = BinkTables.TreeLengths[t * Codes + s];

					// Bits are read least significant first, so a code fills every entry whose low bits it is.
					for (var rest = 0; rest < 1 << (longest - length); rest++)
					{
						symbols[bits | (rest << length)] = (byte)s;
						lengths[bits | (rest << length)] = length;
					}
				}

				Symbols[t] = symbols;
				Lengths[t] = lengths;
				LongestCode[t] = longest;
			}
		}

		/// <summary>The tree that codes each value as its own 4 bits, as a tree of code 0 does.</summary>
		public BinkTree()
		{
			for (var i = 0; i < Codes; i++)
				values[i] = (byte)i;
		}

		/// <summary>Reads the tree: its code, and unless that is 0, the order of its values.</summary>
		public void Read(BinkBitReader reader)
		{
			if (reader.BitsLeft < 4)
				throw new InvalidDataException("A tree starts past the packet's end.");

			code = reader.Read(4);
			if (code == 0)
			{
				for (var i = 0; i < Codes; i++)
					values[i] = (byte)i;

				return;
			}

			if (reader.ReadBit())
				ReadListed(reader);
			else
				ReadMerged(reader);
		}

		/// <summary>Reads one value.</summary>
		public int Decode(BinkBitReader reader)
		{
			var index = reader.Peek(LongestCode[code]);
			reader.Skip(Lengths[code][index]);
			return values[Symbols[code][index]];
		}

		// The first values are listed; the rest follow in ascending order.
		void ReadListed(BinkBitReader reader)
		{
			Span<bool> listed = stackalloc bool[Codes];
			var last = reader.Read(3);
			for (var i = 0; i <= last; i++)
			{
				values[i] = (byte)reader.Read(4);
				listed[values[i]] = true;
			}

			for (var i = 0; i < Codes && last < Codes - 1; i++)
				if (!listed[i])
					values[++last] = (byte)i;
		}

		// The values in ascending order, then merged pairwise as the bits choose: runs of 1, then 2, 4 and 8.
		void ReadMerged(BinkBitReader reader)
		{
			Span<byte> source = stackalloc byte[Codes];
			Span<byte> merged = stackalloc byte[Codes];
			for (var i = 0; i < Codes; i++)
				source[i] = (byte)i;

			var passes = reader.Read(2);
			for (var pass = 0; pass <= passes; pass++)
			{
				var size = 1 << pass;
				for (var t = 0; t < Codes; t += size << 1)
					Merge(reader, merged.Slice(t, size << 1), source.Slice(t, size << 1), size);

				merged.CopyTo(source);
			}

			source.CopyTo(values);
		}

		// Two runs of `size` follow each other in `source`; each bit takes the next value from the first (0) or the second.
		static void Merge(BinkBitReader reader, Span<byte> destination, ReadOnlySpan<byte> source, int size)
		{
			int first = 0, second = size, written = 0;
			do
			{
				destination[written++] = reader.ReadBit() ? source[second++] : source[first++];
			}
			while (first < size && second < size << 1);

			while (first < size)
				destination[written++] = source[first++];

			while (second < size << 1)
				destination[written++] = source[second++];
		}
	}
}
