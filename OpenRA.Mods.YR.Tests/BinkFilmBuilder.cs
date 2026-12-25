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
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Builds a Bink 1 film in memory, with the header and frame index a film of its fields would have.</summary>
	sealed class BinkFilmBuilder
	{
		public const int StereoFlag = 0x2000;
		public const int DctFlag = 0x1000;

		public char Revision = 'i';
		public int Width = 16;
		public int Height = 16;
		public int RateNumerator = 15;
		public int RateDenominator = 1;
		public int VideoFlags;

		public readonly List<(int Rate, int Flags)> Tracks = new();

		/// <summary>Each frame's whole packet: every track's part, then the picture's.</summary>
		public readonly List<byte[]> Frames = new();

		/// <summary>The bytes from the film's start to its first frame.</summary>
		public int HeaderLength => 44 + 12 * Tracks.Count + 4 * Frames.Count;

		/// <summary>A frame's packet: each track's part after its length, then the picture's part.</summary>
		public static byte[] Packet(byte[] picture, params byte[][] trackParts)
		{
			var packet = new MemoryStream();
			var writer = new BinaryWriter(packet);
			foreach (var part in trackParts)
			{
				writer.Write((uint)part.Length);
				writer.Write(part);
			}

			writer.Write(picture);
			return packet.ToArray();
		}

		public byte[] Build()
		{
			var film = new MemoryStream();
			var writer = new BinaryWriter(film);
			var fileSize = HeaderLength + Frames.Sum(f => f.Length);
			writer.Write(new[] { (byte)'B', (byte)'I', (byte)'K', (byte)Revision });
			writer.Write((uint)(fileSize - 8));
			writer.Write((uint)Frames.Count);
			writer.Write((uint)Frames.Select(f => f.Length).DefaultIfEmpty(0).Max());
			writer.Write(0u);
			writer.Write((uint)Width);
			writer.Write((uint)Height);
			writer.Write((uint)RateNumerator);
			writer.Write((uint)RateDenominator);
			writer.Write((uint)VideoFlags);
			writer.Write((uint)Tracks.Count);
			for (var i = 0; i < Tracks.Count; i++)
				writer.Write(0u);

			foreach (var (rate, flags) in Tracks)
			{
				writer.Write((ushort)rate);
				writer.Write((ushort)flags);
			}

			for (var i = 0; i < Tracks.Count; i++)
				writer.Write((uint)i);

			var start = HeaderLength;
			for (var i = 0; i < Frames.Count; i++)
			{
				// The first frame is a key frame, whose start has its lowest bit set.
				writer.Write((uint)(start | (i == 0 ? 1 : 0)));
				start += Frames[i].Length;
			}

			foreach (var frame in Frames)
				writer.Write(frame);

			return film.ToArray();
		}

		/// <summary>Overwrites the 32-bit field at <paramref name="offset"/>.</summary>
		public static byte[] Poke(byte[] film, int offset, uint value)
		{
			BitConverter.TryWriteBytes(film.AsSpan(offset, 4), value);
			return film;
		}
	}
}
