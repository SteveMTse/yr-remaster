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
using System.Buffers.Binary;
using System.IO;
using OpenRA.Video;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// A Bink film as the engine plays it: each frame decoded in turn into 32-bit BGRA, and the first sound track decoded
	/// whole as the film loads, because the engine takes a film's sound in one piece.
	/// </summary>
	public sealed class BinkVideo : IVideo
	{
		// BT.601's limited-range matrix from Y, Cb and Cr to red, green and blue, in 16.16 fixed point; the luma term
		// carries the rounding.
		static readonly int[] LumaTerms = new int[256];
		static readonly int[] RedFromRedChroma = new int[256];
		static readonly int[] GreenFromBlueChroma = new int[256];
		static readonly int[] GreenFromRedChroma = new int[256];
		static readonly int[] BlueFromBlueChroma = new int[256];

		readonly Stream stream;
		readonly long start;
		readonly BinkHeader header;
		readonly int rowPixels;
		readonly byte[] packet;
		BinkVideoDecoder decoder;

		static BinkVideo()
		{
			for (var i = 0; i < 256; i++)
			{
				LumaTerms[i] = Fixed(1.164383 * (i - 16)) + 0x8000;
				RedFromRedChroma[i] = Fixed(1.596027 * (i - 128));
				GreenFromBlueChroma[i] = Fixed(-0.391762 * (i - 128));
				GreenFromRedChroma[i] = Fixed(-0.812968 * (i - 128));
				BlueFromBlueChroma[i] = Fixed(2.017232 * (i - 128));
			}
		}

		/// <summary>
		/// Plays the film whose header <paramref name="header"/> is, from <paramref name="start"/> in
		/// <paramref name="stream"/>, which the film reads its frames from as it plays. A padded frame is the size of the
		/// texture the engine uploads it to: the next powers of two of the picture's width and height (D-233).
		/// </summary>
		public BinkVideo(Stream stream, long start, BinkHeader header, bool useFramePadding)
		{
			this.stream = stream;
			this.start = start;
			this.header = header;
			Width = (ushort)header.Width;
			Height = (ushort)header.Height;
			FrameCount = (ushort)header.FrameCount;
			Framerate = (byte)Math.Clamp((int)Math.Round((double)header.RateNumerator / header.RateDenominator), 1, byte.MaxValue);
			rowPixels = useFramePadding ? Exts.NextPowerOf2(Width) : Width;
			CurrentFrameData = new byte[rowPixels * (useFramePadding ? Exts.NextPowerOf2(Height) : Height) * 4];
			packet = new byte[header.LargestFrame];
			if (header.AudioTracks.Length > 0)
				DecodeSound(header.AudioTracks[0]);

			Reset();
		}

		public ushort FrameCount { get; }
		public byte Framerate { get; }
		public ushort Width { get; }
		public ushort Height { get; }
		public byte[] CurrentFrameData { get; }
		public int CurrentFrameIndex { get; private set; }

		public bool HasAudio => AudioData != null;
		public byte[] AudioData { get; private set; }
		public int AudioChannels { get; private set; }
		public int SampleBits => 16;
		public int SampleRate { get; private set; }

		/// <summary>The frames since the film started that broke the format, for the films' check (--check-films).</summary>
		public int BrokenFrames { get; private set; }

		/// <summary>Shows the next frame. Past the last frame the last stays.</summary>
		public void AdvanceFrame()
		{
			if (++CurrentFrameIndex < FrameCount)
				ShowFrame(CurrentFrameIndex);
		}

		/// <summary>Starts over at the first frame, with a decoder as new as the film's.</summary>
		public void Reset()
		{
			decoder = new BinkVideoDecoder(Width, Height, header.Revision, header.HasAlpha);
			CurrentFrameIndex = BrokenFrames = 0;
			ShowFrame(0);
		}

		static int Fixed(double value) => (int)Math.Round(value * 65536);

		static byte Clamped(int value) => (byte)Math.Clamp(value >> 16, 0, 255);

		ArraySegment<byte> ReadFrame(int frame)
		{
			var length = header.FrameLength(frame);
			stream.Position = start + header.FrameStart(frame);
			stream.ReadBytes(packet, 0, length);
			return new ArraySegment<byte>(packet, 0, length);
		}

		void ShowFrame(int frame)
		{
			// A broken frame leaves the last one shown, as the decoder keeps it.
			if (header.TrySplitFrame(ReadFrame(frame), out _, out var picture) && decoder.TryDecode(picture))
				WritePicture();
			else
				BrokenFrames++;
		}

		void WritePicture()
		{
			var luma = decoder.Plane(BinkVideoDecoder.LumaPlane);
			var blue = decoder.Plane(BinkVideoDecoder.BlueChromaPlane);
			var red = decoder.Plane(BinkVideoDecoder.RedChromaPlane);
			var alpha = header.HasAlpha ? decoder.Plane(BinkVideoDecoder.AlphaPlane) : null;
			var lumaStride = decoder.Stride(BinkVideoDecoder.LumaPlane);
			var chromaStride = decoder.Stride(BinkVideoDecoder.BlueChromaPlane);
			var data = CurrentFrameData;
			for (var y = 0; y < Height; y++)
			{
				var lumaRow = y * lumaStride;
				var chromaRow = (y >> 1) * chromaStride;
				var output = y * rowPixels * 4;
				for (var x = 0; x < Width; x++)
				{
					var l = LumaTerms[luma[lumaRow + x]];
					var cb = blue[chromaRow + (x >> 1)];
					var cr = red[chromaRow + (x >> 1)];
					var b = Clamped(l + BlueFromBlueChroma[cb]);
					var g = Clamped(l + GreenFromBlueChroma[cb] + GreenFromRedChroma[cr]);
					var r = Clamped(l + RedFromRedChroma[cr]);
					var a = alpha == null ? byte.MaxValue : alpha[lumaRow + x];

					// The engine blends premultiplied colours.
					if (a != byte.MaxValue)
					{
						b = (byte)(b * a / 255);
						g = (byte)(g * a / 255);
						r = (byte)(r * a / 255);
					}

					data[output++] = b;
					data[output++] = g;
					data[output++] = r;
					data[output++] = a;
				}
			}
		}

		void DecodeSound(BinkAudioTrack track)
		{
			// The DCT's variant isn't ported (D-232).
			if (track.UsesDct || track.SampleRate == 0)
			{
				Log.Write("debug", "A Bink film's sound is coded with the DCT, or has no sample rate: the film plays silent.");
				return;
			}

			var sound = new BinkAudioDecoder(track.SampleRate, track.Channels);

			// The buffer grows as blocks come: a broken film may state any length for its parts.
			var bytes = new byte[sound.BlockLength * 2 * 64];
			var length = 0;
			for (var frame = 0; frame < FrameCount; frame++)
			{
				if (!header.TrySplitFrame(ReadFrame(frame), out var part, out _) || part.Count == 0)
					continue;

				sound.StartPacket(part);
				while (sound.TryDecodeBlock(out var block))
				{
					if (length + block.Length * 2 > bytes.Length)
						Array.Resize(ref bytes, Math.Max(bytes.Length * 2, length + block.Length * 2));

					foreach (var sample in block)
					{
						BinaryPrimitives.WriteInt16LittleEndian(bytes.AsSpan(length), sample);
						length += 2;
					}
				}
			}

			if (length == 0)
				return;

			Array.Resize(ref bytes, length);
			AudioData = bytes;
			AudioChannels = track.Channels;
			SampleRate = track.SampleRate;
		}
	}
}
