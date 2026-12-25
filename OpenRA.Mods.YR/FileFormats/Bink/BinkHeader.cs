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

// Ported from FFmpeg's libavformat/bink.c (revision ae122d90), Copyright (c) 2008-2010 Peter Ross,
// Copyright (c) 2009 Daniel Verkamp. FFmpeg licenses it under the LGPL 2.1 or later, whose section 3 lets this port
// carry the GPL (D-230).
using System;
using System.Buffers.Binary;
using System.IO;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>A sound track of a Bink film, as its header describes it.</summary>
	public readonly struct BinkAudioTrack
	{
		const int StereoFlag = 0x2000;
		const int DctFlag = 0x1000;

		public readonly int SampleRate;
		public readonly int Flags;

		public BinkAudioTrack(int sampleRate, int flags)
		{
			SampleRate = sampleRate;
			Flags = flags;
		}

		public int Channels => (Flags & StereoFlag) != 0 ? 2 : 1;

		/// <summary>Whether the track is coded with the DCT rather than the RDFT.</summary>
		public bool UsesDct => (Flags & DctFlag) != 0;
	}

	/// <summary>
	/// The header of a Bink 1 film and its frame index. Only the revisions the decoder reads are taken (D-232): f to i.
	/// </summary>
	public sealed class BinkHeader
	{
		const int AlphaFlag = 0x100000;
		const int MaxWidth = 7680;
		const int MaxHeight = 4800;
		const int MaxAudioTracks = 256;
		const int FixedSize = 44;

		// The first byte of each frame's packet, from the film's start, and the film's end after the last.
		readonly int[] frameStarts;

		BinkHeader(char revision, int width, int height, int rateNumerator, int rateDenominator, int videoFlags,
			BinkAudioTrack[] audioTracks, int[] frameStarts)
		{
			Revision = revision;
			Width = width;
			Height = height;
			RateNumerator = rateNumerator;
			RateDenominator = rateDenominator;
			VideoFlags = videoFlags;
			AudioTracks = audioTracks;
			this.frameStarts = frameStarts;
			for (var i = 0; i < FrameCount; i++)
				LargestFrame = Math.Max(LargestFrame, FrameLength(i));
		}

		/// <summary>The revision letter, from f to i.</summary>
		public char Revision { get; }

		public int Width { get; }
		public int Height { get; }
		public int RateNumerator { get; }
		public int RateDenominator { get; }

		/// <summary>The video's flags, which the picture's decoder reads.</summary>
		public int VideoFlags { get; }

		public BinkAudioTrack[] AudioTracks { get; }

		public int FrameCount => frameStarts.Length - 1;

		/// <summary>The longest frame packet, in bytes.</summary>
		public int LargestFrame { get; }

		/// <summary>Whether each frame has an alpha plane before its picture.</summary>
		public bool HasAlpha => (VideoFlags & AlphaFlag) != 0;

		public static bool IsReadableRevision(char revision) => revision >= 'f' && revision <= 'i';

		/// <summary>Where frame <paramref name="frame"/>'s packet starts, in bytes from the film's start.</summary>
		public int FrameStart(int frame) => frameStarts[frame];

		/// <summary>The length of frame <paramref name="frame"/>'s packet, in bytes.</summary>
		public int FrameLength(int frame) => frameStarts[frame + 1] - frameStarts[frame];

		/// <summary>
		/// Reads a film's header from where <paramref name="stream"/> stands. Leaves the stream there and returns false
		/// if it isn't a Bink 1 film of a revision the decoder reads, or if its header or index is broken.
		/// </summary>
		public static bool TryRead(Stream stream, out BinkHeader header)
		{
			ArgumentNullException.ThrowIfNull(stream);
			var start = stream.Position;
			try
			{
				header = Read(stream, stream.Length - start);
			}
			catch (EndOfStreamException)
			{
				header = null;
			}

			if (header == null)
				stream.Position = start;

			return header != null;
		}

		/// <summary>
		/// Splits a frame's packet into the first sound track's part and the picture's. Every track's part comes first,
		/// each after its length; a part of under 4 bytes holds no sound. Returns false if a part runs past the packet.
		/// </summary>
		public bool TrySplitFrame(ArraySegment<byte> packet, out ArraySegment<byte> sound, out ArraySegment<byte> picture)
		{
			sound = ArraySegment<byte>.Empty;
			picture = ArraySegment<byte>.Empty;
			var at = 0;
			for (var track = 0; track < AudioTracks.Length; track++)
			{
				if (packet.Count - at < 4)
					return false;

				var size = BinaryPrimitives.ReadUInt32LittleEndian(packet.AsSpan(at, 4));
				if (size > packet.Count - at - 4)
					return false;

				if (track == 0 && size >= 4)
					sound = packet.Slice(at + 4, (int)size);

				at += 4 + (int)size;
			}

			picture = packet.Slice(at);
			return true;
		}

		static BinkHeader Read(Stream stream, long available)
		{
			if (available < FixedSize || stream.ReadASCII(3) != "BIK")
				return null;

			var revision = (char)stream.ReadUInt8();
			if (!IsReadableRevision(revision))
				return null;

			var fileSize = stream.ReadUInt32() + 8L;
			var frameCount = stream.ReadUInt32();
			var largestFrame = stream.ReadUInt32();
			stream.ReadUInt32();
			var width = stream.ReadUInt32();
			var height = stream.ReadUInt32();
			var rateNumerator = stream.ReadUInt32();
			var rateDenominator = stream.ReadUInt32();
			var videoFlags = stream.ReadUInt32();
			var trackCount = stream.ReadUInt32();

			// The engine counts frames in a ushort.
			if (fileSize > available || fileSize > int.MaxValue || frameCount == 0 || frameCount > ushort.MaxValue)
				return null;

			if (largestFrame > fileSize)
				return null;

			if (width == 0 || width > MaxWidth || height == 0 || height > MaxHeight)
				return null;

			if (rateNumerator == 0 || rateDenominator == 0 || rateNumerator > int.MaxValue || rateDenominator > int.MaxValue)
				return null;

			if (trackCount > MaxAudioTracks)
				return null;

			// Each track's largest decoded size, which nothing needs, then its rate and flags, then its id.
			var tracks = new BinkAudioTrack[trackCount];
			stream.Position += 4 * trackCount;
			for (var i = 0; i < trackCount; i++)
				tracks[i] = new BinkAudioTrack(stream.ReadUInt16(), stream.ReadUInt16());

			stream.Position += 4 * trackCount;

			// The index: each frame's start, whose lowest bit marks a key frame. Each frame ends where the next starts.
			var indexEnd = FixedSize + 12L * trackCount + 4L * frameCount;
			var starts = new int[frameCount + 1];
			for (var i = 0; i < frameCount; i++)
				starts[i] = (int)(stream.ReadUInt32() & ~1u);

			starts[frameCount] = (int)(fileSize & ~1L);
			if (starts[0] < indexEnd)
				return null;

			for (var i = 0; i < frameCount; i++)
				if (starts[i + 1] <= starts[i])
					return null;

			return new BinkHeader(revision, (int)width, (int)height, (int)rateNumerator, (int)rateDenominator, (int)videoFlags,
				tracks, starts);
		}
	}
}
