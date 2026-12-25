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

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Writes the sound packets of Bink frames bit by bit, for the tests.</summary>
	static class BinkSound
	{
		// At 22050 Hz in mono a transform is 1024 bins long, of which a block keeps 960 samples, and has 23 bands: the
		// critical frequencies up to the first above half the rate.
		public const int MonoBands = 23;
		public const int MonoBlock = 960;

		// 32000 · 2^(23 - 23), times the root 2 / (√1024 · 32768), halved by the transform, is 1000 / 32768.
		public const int DcOf1000 = 32000;

		public static BinkBitWriter Float(BinkBitWriter w, int exponent, int mantissa, bool negative = false) =>
			w.Write(exponent, 5).Write(mantissa, 23).Bit(negative);

		public static void SoundBlock(BinkBitWriter w, int bands, int quantizer, int dc, Action<BinkBitWriter> bins,
			bool negative = false)
		{
			Float(w, dc == 0 ? 0 : 23, dc, negative);
			Float(w, 0, 0);
			for (var i = 0; i < bands; i++)
				w.Write(quantizer, 8);

			bins(w);
			w.AlignTo32();
		}

		// Bins of nothing from the writer's bin to the transform's end, in runs of 512: a set bit, then run length 15.
		public static Action<BinkBitWriter> Silence(int runs) => w =>
		{
			for (var i = 0; i < runs; i++)
				w.Bit(true).Write(15, 4).Write(0, 4);
		};

		// The length in bytes of the samples that the packet decodes to comes first: the decoder gives no more than that.
		public static byte[] StatedPacket(int bytes, params Action<BinkBitWriter>[] blocks)
		{
			var w = new BinkBitWriter().Write(bytes, 32);
			foreach (var block in blocks)
				block(w);

			return w.ToArray();
		}

		// A packet of blocks in mono at 22050 Hz, which states their whole length.
		public static byte[] Packet(params Action<BinkBitWriter>[] blocks) => StatedPacket(blocks.Length * MonoBlock * 2, blocks);

		public static Action<BinkBitWriter> FlatBlock(int dc, bool negative = false) =>
			w => SoundBlock(w, MonoBands, 0, dc, Silence(2), negative);
	}
}
