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
using System.Numerics;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// The nine streams of values a plane's blocks draw on: block types, colours, patterns, motion, DC values and runs.
	/// Each is refilled at the start of a row of blocks, but only once the values it decoded before are all taken, so an
	/// encoder may decode values for later rows early. A row that refills a stream with no values ends it for the plane.
	/// </summary>
	public sealed class BinkBundles
	{
		const int FirstDcBits = 11;

		// The runs of the last block type that the block type symbols from 12 up stand for.
		static readonly int[] BlockTypeRuns = { 4, 8, 12, 32 };

		readonly Bundle blockTypes;
		readonly Bundle subBlockTypes;
		readonly Bundle colors;
		readonly Bundle patterns;
		readonly Bundle xOffsets;
		readonly Bundle yOffsets;
		readonly Bundle intraDcs;
		readonly Bundle interDcs;
		readonly Bundle runs;

		// A colour's high nibble is coded by the tree that the high nibble before it picks.
		readonly BinkTree[] colorHighTrees = new BinkTree[16];
		readonly bool signMagnitudeColors;
		int lastColorHigh;

		/// <summary>
		/// Streams for planes of at most <paramref name="lumaBlocks"/> 8×8 blocks, the luma plane's count, whose colours
		/// are stored as sign and magnitude if <paramref name="signMagnitudeColors"/>, as before revision i.
		/// </summary>
		public BinkBundles(int lumaBlocks, bool signMagnitudeColors)
		{
			var capacity = lumaBlocks * 64;
			blockTypes = new Bundle(capacity);
			subBlockTypes = new Bundle(capacity);
			colors = new Bundle(capacity);
			patterns = new Bundle(capacity);
			xOffsets = new Bundle(capacity);
			yOffsets = new Bundle(capacity);
			intraDcs = new Bundle(capacity);
			interDcs = new Bundle(capacity);
			runs = new Bundle(capacity);
			for (var i = 0; i < colorHighTrees.Length; i++)
				colorHighTrees[i] = new BinkTree();

			this.signMagnitudeColors = signMagnitudeColors;
		}

		/// <summary>
		/// Reads the trees at a plane's start and empties every stream. A row's counts take as many bits as the plane's
		/// size needs.
		/// </summary>
		public void StartPlane(BinkBitReader reader, int planeWidth, int blocksWide)
		{
			var width = (Math.Max(planeWidth, 8) + 7) & ~7;
			var perBlock = BitsFor((width >> 3) + 511);
			blockTypes.Start(reader, perBlock);
			subBlockTypes.Start(reader, BitsFor((width >> 4) + 511));
			foreach (var tree in colorHighTrees)
				tree.Read(reader);

			lastColorHigh = 0;
			colors.Start(reader, BitsFor(blocksWide * 64 + 511));
			patterns.Start(reader, BitsFor((blocksWide << 3) + 511));
			xOffsets.Start(reader, perBlock);
			yOffsets.Start(reader, perBlock);
			intraDcs.Start(null, perBlock);
			interDcs.Start(null, perBlock);
			runs.Start(reader, BitsFor(blocksWide * 48 + 511));
		}

		/// <summary>Refills the streams for the next row of blocks.</summary>
		public void ReadRow(BinkBitReader reader)
		{
			ReadBlockTypes(reader, blockTypes);
			ReadBlockTypes(reader, subBlockTypes);
			ReadColors(reader);
			ReadPatterns(reader);
			ReadOffsets(reader, xOffsets);
			ReadOffsets(reader, yOffsets);
			ReadDcs(reader, intraDcs, false);
			ReadDcs(reader, interDcs, true);
			ReadRuns(reader);
		}

		public int NextBlockType() => blockTypes.Take();
		public int NextSubBlockType() => subBlockTypes.Take();
		public byte NextColor() => (byte)colors.Take();

		/// <summary>The next row of a pattern block: a bit per pixel, the leftmost lowest.</summary>
		public int NextPattern() => patterns.Take();
		public int NextXOffset() => (sbyte)xOffsets.Take();
		public int NextYOffset() => (sbyte)yOffsets.Take();
		public int NextIntraDc() => intraDcs.TakeShort();
		public int NextInterDc() => interDcs.TakeShort();

		/// <summary>The next run of a run block, less one.</summary>
		public int NextRun() => runs.Take();

		/// <summary>Writes the next 64 colours over the 8×8 pixels at <paramref name="offset"/>, row by row.</summary>
		public void TakeBlockOfColors(byte[] pixels, int offset, int stride) => colors.TakeBlock(pixels, offset, stride);

		static int BitsFor(int value) => BitOperations.Log2((uint)value) + 1;

		static InvalidDataException Broken(string what) => new($"A Bink frame's {what} run past their stream.");

		// A nonzero magnitude is followed by its sign: set for negative.
		static int Signed(BinkBitReader reader, int magnitude) => magnitude != 0 && reader.ReadBit() ? -magnitude : magnitude;

		static void ReadBlockTypes(BinkBitReader reader, Bundle types)
		{
			if (!types.TryStartRow(reader, out var count))
				return;

			var end = types.EndOfRow(count, "block types");
			if (reader.BitsLeft < 1)
				throw Broken("block types");

			if (reader.ReadBit())
			{
				types.Fill((byte)reader.Read(4), count);
				return;
			}

			var last = 0;
			while (types.Decoded < end)
			{
				var type = types.Tree.Decode(reader);
				if (type < 12)
				{
					last = type;
					types.Put((byte)type);
					continue;
				}

				var run = BlockTypeRuns[type - 12];
				if (end - types.Decoded < run)
					throw Broken("block types");

				types.Fill((byte)last, run);
			}
		}

		void ReadColors(BinkBitReader reader)
		{
			if (!colors.TryStartRow(reader, out var count))
				return;

			var end = colors.EndOfRow(count, "colours");
			if (reader.BitsLeft < 1)
				throw Broken("colours");

			if (reader.ReadBit())
			{
				colors.Fill(ReadColor(reader), count);
				return;
			}

			while (colors.Decoded < end)
			{
				if (reader.BitsLeft < 2)
					throw Broken("colours");

				colors.Put(ReadColor(reader));
			}
		}

		byte ReadColor(BinkBitReader reader)
		{
			lastColorHigh = colorHighTrees[lastColorHigh].Decode(reader);
			var color = lastColorHigh << 4 | colors.Tree.Decode(reader);
			if (signMagnitudeColors)
			{
				// Sign and magnitude, with the sign the top bit, to the offset binary of later revisions.
				var sign = unchecked((sbyte)color) >> 7;
				color = ((color & 0x7F) ^ sign) - sign + 0x80;
			}

			return unchecked((byte)color);
		}

		void ReadPatterns(BinkBitReader reader)
		{
			if (!patterns.TryStartRow(reader, out var count))
				return;

			var end = patterns.EndOfRow(count, "patterns");
			while (patterns.Decoded < end)
			{
				if (reader.BitsLeft < 2)
					throw Broken("patterns");

				var low = patterns.Tree.Decode(reader);
				patterns.Put((byte)(low | patterns.Tree.Decode(reader) << 4));
			}
		}

		static void ReadOffsets(BinkBitReader reader, Bundle offsets)
		{
			if (!offsets.TryStartRow(reader, out var count))
				return;

			var end = offsets.EndOfRow(count, "motion offsets");
			if (reader.BitsLeft < 1)
				throw Broken("motion offsets");

			if (reader.ReadBit())
			{
				offsets.Fill(unchecked((byte)Signed(reader, reader.Read(4))), count);
				return;
			}

			while (offsets.Decoded < end)
				offsets.Put(unchecked((byte)Signed(reader, offsets.Tree.Decode(reader))));
		}

		// The first value whole, then the rest as differences, eight to a group whose differences share a bit width.
		static void ReadDcs(BinkBitReader reader, Bundle dcs, bool signed)
		{
			if (!dcs.TryStartRow(reader, out var count))
				return;

			var firstBits = signed ? FirstDcBits - 1 : FirstDcBits;
			if (reader.BitsLeft < firstBits)
				throw Broken("DC values");

			var dc = reader.Read(firstBits);
			if (signed)
				dc = Signed(reader, dc);

			if (dcs.ShortsLeft < 1)
				throw Broken("DC values");

			dcs.PutShort(dc);
			count--;
			for (var i = 0; i < count; i += 8)
			{
				var group = Math.Min(count - i, 8);
				if (dcs.ShortsLeft < group)
					throw Broken("DC values");

				var bits = reader.Read(4);
				for (var j = 0; j < group; j++)
				{
					if (bits != 0)
						dc += Signed(reader, reader.Read(bits));

					dcs.PutShort(dc);
					if (dc < short.MinValue || dc > short.MaxValue)
						throw new InvalidDataException("A Bink frame's DC value leaves its range.");
				}
			}
		}

		void ReadRuns(BinkBitReader reader)
		{
			if (!runs.TryStartRow(reader, out var count))
				return;

			var end = runs.EndOfRow(count, "runs");
			if (reader.BitsLeft < 1)
				throw Broken("runs");

			if (reader.ReadBit())
			{
				runs.Fill((byte)reader.Read(4), count);
				return;
			}

			while (runs.Decoded < end)
				runs.Put((byte)runs.Tree.Decode(reader));
		}

		/// <summary>One stream: the values decoded so far for the plane, and the next one to take.</summary>
		sealed class Bundle
		{
			public readonly BinkTree Tree = new();

			// Bytes, as in FFmpeg: a DC value takes two, low first, so the bounds are the same for every stream.
			readonly byte[] values;
			int countBits;
			int next;

			public Bundle(int capacity)
			{
				values = new byte[capacity];
			}

			/// <summary>Where the next decoded value goes; -1 once a row has ended the stream for the plane.</summary>
			public int Decoded { get; private set; }

			public int ShortsLeft => (values.Length - Decoded) / 2;

			public void Start(BinkBitReader reader, int countBits)
			{
				if (reader != null)
					Tree.Read(reader);

				this.countBits = countBits;
				Decoded = next = 0;
			}

			/// <summary>Reads how many values the row adds, unless the stream holds values not yet taken or has ended.</summary>
			public bool TryStartRow(BinkBitReader reader, out int count)
			{
				count = 0;
				if (Decoded < 0 || Decoded > next)
					return false;

				count = reader.Read(countBits);
				if (count == 0)
					Decoded = -1;

				return count != 0;
			}

			public int EndOfRow(int count, string what)
			{
				if (count > values.Length - Decoded)
					throw Broken(what);

				return Decoded + count;
			}

			public void Put(byte value) => values[Decoded++] = value;

			public void Fill(byte value, int count)
			{
				Array.Fill(values, value, Decoded, count);
				Decoded += count;
			}

			public void PutShort(int value)
			{
				values[Decoded++] = unchecked((byte)value);
				values[Decoded++] = unchecked((byte)(value >> 8));
			}

			public int Take()
			{
				if (next >= values.Length)
					throw Broken("blocks");

				return values[next++];
			}

			public int TakeShort()
			{
				if (next > values.Length - 2)
					throw Broken("blocks");

				var value = (short)(values[next] | values[next + 1] << 8);
				next += 2;
				return value;
			}

			public void TakeBlock(byte[] pixels, int offset, int stride)
			{
				if (next > values.Length - 64)
					throw Broken("blocks");

				for (var y = 0; y < 8; y++)
					Array.Copy(values, next + 8 * y, pixels, offset + y * stride, 8);

				next += 64;
			}
		}
	}
}
