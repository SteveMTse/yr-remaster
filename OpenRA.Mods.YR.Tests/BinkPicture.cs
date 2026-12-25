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
using System.Linq;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Writes the picture packets of Bink frames bit by bit, for the tests.</summary>
	static class BinkPicture
	{
		public const int Skip = 0;
		public const int Scaled = 1;
		public const int Motion = 2;
		public const int Run = 3;
		public const int Residue = 4;
		public const int Intra = 5;
		public const int Fill = 6;
		public const int Inter = 7;
		public const int Pattern = 8;
		public const int Raw = 9;

		public const int Luma = BinkVideoDecoder.LumaPlane;
		public const int Blue = BinkVideoDecoder.BlueChromaPlane;
		public const int Red = BinkVideoDecoder.RedChromaPlane;

		// From 16 to 4095 pixels across, a count of a row takes 10 bits; see Narrow for the one exception.
		public const int CountBits = 10;

		public static readonly Action<BinkBitWriter> Nothing = _ => { };
		public static readonly Action<BinkBitWriter> None = w => w.Write(0, CountBits);
		public static readonly Action<BinkBitWriter> NoneInNineBits = w => w.Write(0, 9);

		/// <summary>
		/// The bits of one row of a plane: each stream's refill, in the order the decoder reads them, then the bits its
		/// blocks read. <see cref="None"/> refills a stream with nothing, which ends it for the plane; <see cref="Nothing"/>
		/// writes no bits, for a stream the decoder doesn't refill.
		/// </summary>
		public sealed class Row
		{
			public Action<BinkBitWriter> Types = None;
			public Action<BinkBitWriter> SubTypes = None;
			public Action<BinkBitWriter> Colors = None;
			public Action<BinkBitWriter> Patterns = None;
			public Action<BinkBitWriter> X = None;
			public Action<BinkBitWriter> Y = None;
			public Action<BinkBitWriter> IntraDcs = None;
			public Action<BinkBitWriter> InterDcs = None;
			public Action<BinkBitWriter> Runs = None;
			public Action<BinkBitWriter> Blocks = Nothing;
		}

		// Every tree of the plane is of code 0, which codes each value as its own 4 bits.
		public static BinkBitWriter Trees(BinkBitWriter w)
		{
			for (var i = 0; i < 23; i++)
				w.Write(0, 4);

			return w;
		}

		public static void WritePlane(BinkBitWriter w, params Row[] rows)
		{
			Trees(w);
			foreach (var row in rows)
			{
				row.Types(w);
				row.SubTypes(w);
				row.Colors(w);
				row.Patterns(w);
				row.X(w);
				row.Y(w);
				row.IntraDcs(w);
				row.InterDcs(w);
				row.Runs(w);
				row.Blocks(w);
			}

			w.AlignTo32();
		}

		public static Action<BinkBitWriter> Listed(params int[] values) => w =>
		{
			w.Write(values.Length, CountBits).Bit(false);
			foreach (var value in values)
				w.Write(value, 4);
		};

		public static Action<BinkBitWriter> Same(int count, int value) => w => w.Write(count, CountBits).Bit(true).Write(value, 4);

		public static Action<BinkBitWriter> ColorList(params int[] colors) => w =>
		{
			w.Write(colors.Length, CountBits).Bit(false);
			foreach (var color in colors)
				w.Write(color >> 4, 4).Write(color & 15, 4);
		};

		public static Action<BinkBitWriter> SameColor(int count, int color) =>
			w => w.Write(count, CountBits).Bit(true).Write(color >> 4, 4).Write(color & 15, 4);

		// Patterns have no mode bit: each is its low nibble, then its high.
		public static Action<BinkBitWriter> PatternList(params int[] patterns) => w =>
		{
			w.Write(patterns.Length, CountBits);
			foreach (var pattern in patterns)
				w.Write(pattern & 15, 4).Write(pattern >> 4, 4);
		};

		public static Action<BinkBitWriter> OffsetList(params int[] offsets) => w =>
		{
			w.Write(offsets.Length, CountBits).Bit(false);
			foreach (var offset in offsets)
				Signed(w, offset, 4);
		};

		public static Action<BinkBitWriter> SameOffset(int count, int offset) => w => Signed(w.Write(count, CountBits).Bit(true), offset, 4);

		// The first value whole, then differences in groups of eight, each group at the width of its largest.
		public static Action<BinkBitWriter> DcList(bool signed, params int[] dcs) => w =>
		{
			w.Write(dcs.Length, CountBits);
			if (signed)
				Signed(w, dcs[0], 10);
			else
				w.Write(dcs[0], 11);

			for (var i = 1; i < dcs.Length; i += 8)
			{
				var differences = Enumerable.Range(i, Math.Min(8, dcs.Length - i)).Select(j => dcs[j] - dcs[j - 1]).ToArray();
				var width = differences.Max(d => BitsOf(Math.Abs(d)));
				w.Write(width, 4);
				if (width > 0)
					foreach (var difference in differences)
						Signed(w, difference, width);
			}
		};

		// A magnitude, then its sign if it isn't zero.
		public static BinkBitWriter Signed(BinkBitWriter w, int value, int bits)
		{
			w.Write(Math.Abs(value), bits);
			return value != 0 ? w.Bit(value < 0) : w;
		}

		public static int BitsOf(int value)
		{
			var bits = 0;
			while (value >> bits != 0)
				bits++;

			return bits;
		}

		// The chroma planes of a picture 16 pixels across are 8 across, where a count of sub block types takes 9 bits.
		public static Row Narrow(Row row)
		{
			if (row.SubTypes == None)
				row.SubTypes = NoneInNineBits;

			return row;
		}

		public static Row FillRow(params int[] colors) => new() { Types = Listed(colors.Select(_ => Fill).ToArray()), Colors = ColorList(colors) };

		// A frame of a 16×8 picture of revision i: two luma blocks, then one block of each chroma, red first.
		public static byte[] Frame(Row luma, Row blue = null, Row red = null)
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, luma);
			WritePlane(w, Narrow(red ?? FillRow(0x80)));
			WritePlane(w, Narrow(blue ?? FillRow(0x80)));
			return w.ToArray();
		}
	}
}
