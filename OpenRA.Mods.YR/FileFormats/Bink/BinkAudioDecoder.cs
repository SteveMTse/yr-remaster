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

// Ported from FFmpeg's libavcodec/binkaudio.c (revision ae122d90), Copyright (c) 2007-2011 Peter Ross,
// Copyright (c) 2009 Daniel Verkamp. FFmpeg licenses it under the LGPL 2.1 or later, whose section 3 lets this port
// carry the GPL (D-230).
using System;
using System.Buffers.Binary;
using System.IO;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// Decodes a Bink sound track coded with the inverse real DFT into 16-bit samples, the channels interleaved. Each
	/// block holds the bins of one transform; its last sixteenth crossfades into the start of the next block.
	/// </summary>
	public sealed class BinkAudioDecoder
	{
		const int MaxQuantizer = 95;

		// The upper edges of the critical bands of hearing, in hertz: the frequencies of the quantizers' bands. FFmpeg's
		// binkaudio.c takes them from its libavcodec/wma_freqs.c (ff_wma_critical_freqs).
		static readonly int[] CriticalFrequencies =
		{
			100, 200, 300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700, 3150, 3700, 4400, 5300, 6400,
			7700, 9500, 12000, 15500, 24500
		};

		// The lengths, in eights of bins, of the runs a block's bit can choose instead of a run of eight.
		static readonly int[] RunLengths = { 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 32, 64 };

		readonly int transformLength;
		readonly int overlap;
		readonly float root;
		readonly float[] quantizerTable = new float[MaxQuantizer + 1];
		readonly int bandCount;
		readonly int[] bandStarts;
		readonly float[] quantizers;
		readonly float[] bins;
		readonly float[] transformed;
		readonly float[] previous;
		readonly short[] block;
		readonly InverseRealDft dft;
		readonly BinkBitReader reader = new();
		readonly int channels;
		bool first = true;

		// Sums over every crossfade of the two signals it joins, for OverlapAgreement.
		double joinedProducts;
		double joinedEnergy;

		public BinkAudioDecoder(int sampleRate, int channels)
		{
			if (sampleRate <= 0 || channels < 1 || channels > 2)
				throw new ArgumentOutOfRangeException(nameof(channels), "A track has one or two channels at a positive rate.");

			this.channels = channels;

			// Interleaved channels make one signal at the channels' combined rate.
			var bits = sampleRate < 22050 ? 9 : sampleRate < 44100 ? 10 : 11;
			bits += channels - 1;
			transformLength = 1 << bits;
			overlap = transformLength / 16;
			root = (float)(2.0 / (Math.Sqrt(transformLength) * 32768.0));
			for (var i = 0; i <= MaxQuantizer; i++)
				quantizerTable[i] = MathF.Exp(i * 0.15289164787221953823f) * root;

			var halfRate = (int)((sampleRate * (long)channels + 1) / 2);
			bandCount = 1;
			while (bandCount < CriticalFrequencies.Length && halfRate > CriticalFrequencies[bandCount - 1])
				bandCount++;

			bandStarts = new int[bandCount + 1];
			bandStarts[0] = 2;
			for (var i = 1; i < bandCount; i++)
				bandStarts[i] = (int)(CriticalFrequencies[i - 1] * (long)transformLength / halfRate) & ~1;

			bandStarts[bandCount] = transformLength;
			quantizers = new float[bandCount];
			bins = new float[transformLength + 2];
			transformed = new float[transformLength];
			previous = new float[overlap];
			block = new short[transformLength - overlap];
			dft = new InverseRealDft(transformLength);
		}

		/// <summary>The samples a block decodes to, of every channel together.</summary>
		public int BlockLength => block.Length;

		/// <summary>
		/// The samples, of every channel together, that the packet states it decodes to and hasn't given yet. Above 0 at
		/// the packet's end if its blocks fall short of it.
		/// </summary>
		public int SamplesOwed { get; private set; }

		/// <summary>
		/// Starts a sound packet of a frame. Its first 4 bytes state the length in bytes of the samples it decodes to,
		/// which may end inside its last block: the block's samples past it are left out, as FFmpeg's demuxer times the
		/// next packet from that length.
		/// </summary>
		public void StartPacket(ArraySegment<byte> packet)
		{
			reader.Reset(packet.Array, packet.Offset, packet.Count);
			var stated = packet.Count < 4 ? 0 : BinaryPrimitives.ReadUInt32LittleEndian(packet.AsSpan(0, 4)) / 2;

			// Whole samples of every channel, as half of one would swap the channels from there on.
			SamplesOwed = (int)(stated - stated % (uint)channels);
			reader.Skip(32);
		}

		/// <summary>
		/// Decodes the packet's next block, of which it gives the samples up to the packet's stated length. Returns false at
		/// the packet's end, or if the block breaks off.
		/// </summary>
		public bool TryDecodeBlock(out ReadOnlySpan<short> samples)
		{
			samples = ReadOnlySpan<short>.Empty;
			if (reader.BitsLeft <= 0)
				return false;

			try
			{
				ReadBins();
			}
			catch (InvalidDataException)
			{
				// Nothing more of the packet can be read.
				reader.Skip(Math.Max(reader.BitsLeft, 0));
				return false;
			}

			reader.AlignTo32();
			dft.Transform(bins, transformed, 0.5f);
			Crossfade();
			for (var i = 0; i < block.Length; i++)
				block[i] = (short)Math.Clamp(MathF.Round(transformed[i] * 32768f), short.MinValue, short.MaxValue);

			// Blocks past the stated length are still decoded, as the next block fades in from the last one's tail.
			var length = Math.Min(block.Length, SamplesOwed);
			SamplesOwed -= length;
			samples = block.AsSpan(0, length);
			return true;
		}

		/// <summary>
		/// How alike, from -1 to 1, the end of each block has been to the start of the next, which hold the same moment:
		/// near 1 if the transform is the right way round, and well below if not. For the films' check (--check-films).
		/// </summary>
		public double OverlapAgreement => joinedEnergy > 0 ? 2 * joinedProducts / joinedEnergy : 1;

		/// <summary>Forgets the last block, as at the track's start.</summary>
		public void Reset() => first = true;

		// A float of 5 bits of exponent and 23 of mantissa, then its sign.
		float ReadFloat()
		{
			var exponent = reader.Read(5);
			var value = MathF.ScaleB(reader.Read(23), exponent - 23);
			return reader.ReadBit() ? -value : value;
		}

		void ReadBins()
		{
			if (reader.BitsLeft < 58)
				throw new InvalidDataException("A Bink sound block starts past its packet's end.");

			bins[0] = ReadFloat() * root;
			bins[1] = ReadFloat() * root;
			if (reader.BitsLeft < bandCount * 8)
				throw new InvalidDataException("A Bink sound block's quantizers run past its packet's end.");

			for (var i = 0; i < bandCount; i++)
				quantizers[i] = quantizerTable[Math.Min(reader.Read(8), MaxQuantizer)];

			var band = 0;
			var quantizer = quantizers[0];
			for (var i = 2; i < transformLength;)
			{
				var end = Math.Min(i + 8 * (reader.ReadBit() ? RunLengths[reader.Read(4)] : 1), transformLength);
				var width = reader.Read(4);
				if (width == 0)
				{
					Array.Clear(bins, i, end - i);
					i = end;
					while (bandStarts[band] < i)
						quantizer = quantizers[band++];

					continue;
				}

				for (; i < end; i++)
				{
					if (bandStarts[band] == i)
						quantizer = quantizers[band++];

					var magnitude = reader.Read(width);
					bins[i] = magnitude == 0 ? 0 : reader.ReadBit() ? -quantizer * magnitude : quantizer * magnitude;
				}
			}

			// The bins are stored with the highest bin's real part second; the imaginary parts are negated.
			for (var i = 3; i < transformLength; i += 2)
				bins[i] = -bins[i];

			bins[transformLength] = bins[1];
			bins[transformLength + 1] = bins[1] = 0;
		}

		void Crossfade()
		{
			if (!first)
			{
				for (var i = 0; i < overlap; i++)
				{
					joinedProducts += previous[i] * transformed[i];
					joinedEnergy += previous[i] * previous[i] + transformed[i] * transformed[i];
					transformed[i] = (previous[i] * (overlap - i) + transformed[i] * i) / overlap;
				}
			}

			Array.Copy(transformed, transformLength - overlap, previous, 0, overlap);
			first = false;
		}
	}
}
