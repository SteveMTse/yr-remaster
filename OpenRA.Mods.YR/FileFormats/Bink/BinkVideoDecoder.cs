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
	/// Decodes the pictures of a Bink 1 film, revisions f to i, into planes: luma, the blue and red chroma at half size
	/// each way, and alpha. Each frame builds on the one before; a frame that fails to decode leaves the last one shown.
	/// </summary>
	public sealed class BinkVideoDecoder
	{
		public const int LumaPlane = 0;
		public const int BlueChromaPlane = 1;
		public const int RedChromaPlane = 2;
		public const int AlphaPlane = 3;

		const int SkipBlock = 0;
		const int ScaledBlock = 1;
		const int MotionBlock = 2;
		const int RunBlock = 3;
		const int ResidueBlock = 4;
		const int IntraBlock = 5;
		const int FillBlock = 6;
		const int InterBlock = 7;
		const int PatternBlock = 8;
		const int RawBlock = 9;

		readonly int width;
		readonly int height;
		readonly char revision;
		readonly bool hasAlpha;
		readonly int[] strides = new int[4];
		readonly BinkBitReader reader = new();
		readonly BinkBundles bundles;
		readonly BinkCoefficients coefficients = new();
		readonly BinkDsp dsp = new();
		readonly int[] dct = new int[64];
		readonly short[] residue = new short[64];

		// The 8×8 block a scaled block builds before doubling it.
		readonly byte[] small = new byte[64];

		// The last frame decoded, and the one the next frame is decoded into.
		byte[][] frame = new byte[4][];
		byte[][] next = new byte[4][];
		bool hasFrame;

		public BinkVideoDecoder(int width, int height, char revision, bool hasAlpha)
		{
			if (width <= 0 || height <= 0)
				throw new ArgumentOutOfRangeException(nameof(width), "A picture has a size.");

			if (!BinkHeader.IsReadableRevision(revision))
				throw new ArgumentOutOfRangeException(nameof(revision), "The decoder reads revisions f to i.");

			this.width = width;
			this.height = height;
			this.revision = revision;
			this.hasAlpha = hasAlpha;
			bundles = new BinkBundles(((width + 7) >> 3) * ((height + 7) >> 3), revision < 'i');
			for (var plane = 0; plane < (hasAlpha ? 4 : 3); plane++)
			{
				// Rounded up to whole 16×16 blocks, which a scaled block at the last row or column writes.
				var chroma = plane == BlueChromaPlane || plane == RedChromaPlane;
				strides[plane] = Align16(BlocksWide(chroma) * 8);
				var size = strides[plane] * Align16(BlocksHigh(chroma) * 8);
				frame[plane] = new byte[size];
				next[plane] = new byte[size];
			}
		}

		/// <summary>The last frame's plane, <see cref="Stride"/> bytes to a row, chroma at half the picture's size.</summary>
		public byte[] Plane(int plane) => frame[plane];

		public int Stride(int plane) => strides[plane];

		/// <summary>Decodes a frame's picture. Returns false, keeping the last frame, if the picture is broken.</summary>
		public bool TryDecode(ArraySegment<byte> picture)
		{
			reader.Reset(picture.Array, picture.Offset, picture.Count);
			try
			{
				DecodeFrame();
			}
			catch (InvalidDataException)
			{
				return false;
			}

			(frame, next) = (next, frame);
			hasFrame = true;
			return true;
		}

		static int Align16(int value) => (value + 15) & ~15;

		int BlocksWide(bool chroma) => chroma ? (width + 15) >> 4 : (width + 7) >> 3;

		int BlocksHigh(bool chroma) => chroma ? (height + 15) >> 4 : (height + 7) >> 3;

		void DecodeFrame()
		{
			// The first frame has no frame before it: its moved blocks come from itself.
			var previous = hasFrame ? frame : next;
			if (hasAlpha)
			{
				if (revision >= 'i')
					reader.Skip(32);

				DecodePlane(AlphaPlane, false, previous[AlphaPlane]);
			}

			if (revision >= 'i')
				reader.Skip(32);

			// From revision h the chroma planes come red first.
			for (var i = 0; i < 3; i++)
			{
				var plane = i == 0 || revision < 'h' ? i : i ^ 3;
				DecodePlane(plane, i != 0, previous[plane]);
				if (reader.BitsLeft > 0)
					continue;

				// A picture that ends early keeps the last frame's remaining planes.
				for (var rest = i + 1; rest < 3; rest++)
				{
					var restPlane = revision < 'h' ? rest : rest ^ 3;
					Array.Copy(previous[restPlane], next[restPlane], next[restPlane].Length);
				}

				break;
			}
		}

		void DecodePlane(int plane, bool chroma, byte[] previous)
		{
			var stride = strides[plane];
			var blocksWide = BlocksWide(chroma);
			var blocksHigh = BlocksHigh(chroma);
			bundles.StartPlane(reader, chroma ? width >> 1 : width, blocksWide);

			// A moved block must start inside the plane's blocks, no further than the last block's start.
			var lastStart = (blocksWide - 1 + stride * (blocksHigh - 1)) * 8;
			var pixels = next[plane];
			for (var by = 0; by < blocksHigh; by++)
			{
				bundles.ReadRow(reader);
				for (var bx = 0; bx < blocksWide; bx++)
				{
					var offset = (by * stride + bx) * 8;
					var type = bundles.NextBlockType();

					// A scaled block's type at an odd row or column stands for its other quarters: the encoder writes one
					// for each pair of blocks there, and both are passed over.
					if (type == ScaledBlock && ((by | bx) & 1) != 0)
					{
						bx++;
						continue;
					}

					switch (type)
					{
						case SkipBlock:
							BinkDsp.Copy(previous, offset, pixels, offset, stride);
							break;
						case ScaledBlock:
							DecodeScaled(pixels, offset, stride);
							bx++;
							break;
						case MotionBlock:
							CopyMoved(previous, pixels, offset, stride, lastStart);
							break;
						case RunBlock:
							DecodeRuns(pixels, offset, stride);
							break;
						case ResidueBlock:
							CopyMoved(previous, pixels, offset, stride, lastStart);
							Array.Clear(residue);
							coefficients.ReadResidue(reader, residue, reader.Read(7));
							BinkDsp.AddResidue(pixels, offset, stride, residue);
							break;
						case IntraBlock:
							ReadDct(bundles.NextIntraDc(), BinkTables.IntraQuantizers);
							dsp.IdctPut(pixels, offset, stride, dct);
							break;
						case FillBlock:
							BinkDsp.Fill(pixels, offset, stride, 8, bundles.NextColor());
							break;
						case InterBlock:
							CopyMoved(previous, pixels, offset, stride, lastStart);
							ReadDct(bundles.NextInterDc(), BinkTables.InterQuantizers);
							dsp.IdctAdd(pixels, offset, stride, dct);
							break;
						case PatternBlock:
							DecodePattern(pixels, offset, stride);
							break;
						case RawBlock:
							bundles.TakeBlockOfColors(pixels, offset, stride);
							break;
						default:
							throw new InvalidDataException($"A Bink frame has a block of unknown type {type}.");
					}
				}
			}

			reader.AlignTo32();
		}

		// The block builds at 8×8, then doubles to its 16×16 pixels; a fill fills them directly.
		void DecodeScaled(byte[] pixels, int offset, int stride)
		{
			var type = bundles.NextSubBlockType();
			switch (type)
			{
				case RunBlock:
					if (reader.BitsLeft < 4)
						throw new InvalidDataException("A Bink frame's run block starts past its end.");

					DecodeRuns(small, 0, 8);
					break;
				case IntraBlock:
					ReadDct(bundles.NextIntraDc(), BinkTables.IntraQuantizers);
					dsp.IdctPut(small, 0, 8, dct);
					break;
				case FillBlock:
					BinkDsp.Fill(pixels, offset, stride, 16, bundles.NextColor());
					return;
				case PatternBlock:
					DecodePattern(small, 0, 8);
					break;
				case RawBlock:
					bundles.TakeBlockOfColors(small, 0, 8);
					break;
				default:
					throw new InvalidDataException($"A Bink frame has a scaled block of unknown type {type}.");
			}

			BinkDsp.ScaleUp(small, pixels, offset, stride);
		}

		void CopyMoved(byte[] previous, byte[] pixels, int offset, int stride, int lastStart)
		{
			var x = bundles.NextXOffset();
			var from = offset + x + bundles.NextYOffset() * stride;
			if (from < 0 || from > lastStart)
				throw new InvalidDataException("A Bink frame moves a block from outside its plane.");

			BinkDsp.Copy(previous, from, pixels, offset, stride);
		}

		void ReadDct(int dc, int[] quantizers)
		{
			Array.Clear(dct);
			dct[0] = dc;
			coefficients.ReadDct(reader, dct, quantizers);
		}

		// Runs of one colour or of single colours, in one of 16 orders over the block's pixels.
		void DecodeRuns(byte[] target, int offset, int stride)
		{
			var order = reader.Read(4) * 64;
			var filled = 0;
			do
			{
				var run = bundles.NextRun() + 1;
				if (filled + run > 64)
					throw new InvalidDataException("A Bink frame's run passes its block's end.");

				if (reader.ReadBit())
				{
					var color = bundles.NextColor();
					for (var i = 0; i < run; i++)
						Put(target, offset, stride, BinkTables.Patterns[order + filled++], color);
				}
				else
				{
					for (var i = 0; i < run; i++)
						Put(target, offset, stride, BinkTables.Patterns[order + filled++], bundles.NextColor());
				}
			}
			while (filled < 63);

			if (filled == 63)
				Put(target, offset, stride, BinkTables.Patterns[order + 63], bundles.NextColor());
		}

		static void Put(byte[] target, int offset, int stride, int position, byte color) =>
			target[offset + (position >> 3) * stride + (position & 7)] = color;

		// Two colours, and a row of bits from the patterns stream for each row of pixels.
		void DecodePattern(byte[] target, int offset, int stride)
		{
			var clear = bundles.NextColor();
			var set = bundles.NextColor();
			for (var y = 0; y < 8; y++)
			{
				var row = bundles.NextPattern();
				for (var x = 0; x < 8; x++, row >>= 1)
					target[offset + y * stride + x] = (row & 1) != 0 ? set : clear;
			}
		}
	}
}
