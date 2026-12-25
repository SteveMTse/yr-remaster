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

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// Reads a packet's bits least significant first, as Bink writes them. Bits past the packet's end read as zeros, so a
	/// packet that ends early decodes as far as its data goes, and <see cref="BitsLeft"/> turns negative.
	/// </summary>
	public sealed class BinkBitReader
	{
		byte[] data = Array.Empty<byte>();
		int next;
		int end;
		int length;
		ulong cache;
		int cached;

		/// <summary>The bits read so far.</summary>
		public int Position { get; private set; }

		/// <summary>The bits still to read; negative once reads have passed the end.</summary>
		public int BitsLeft => length - Position;

		/// <summary>Starts reading <paramref name="count"/> bytes of <paramref name="bytes"/> at <paramref name="offset"/>.</summary>
		public void Reset(byte[] bytes, int offset, int count)
		{
			ArgumentNullException.ThrowIfNull(bytes);
			if (offset < 0 || count < 0 || offset > bytes.Length - count)
				throw new ArgumentOutOfRangeException(nameof(count), "The packet lies outside its buffer.");

			data = bytes;
			next = offset;
			end = offset + count;
			length = count * 8;
			cache = 0;
			cached = 0;
			Position = 0;
		}

		/// <summary>Reads <paramref name="count"/> bits, at most 32, the first of them the result's lowest.</summary>
		public int Read(int count)
		{
			var value = Peek(count);
			Consume(count);
			return value;
		}

		/// <summary>Reads one bit.</summary>
		public bool ReadBit() => Read(1) != 0;

		/// <summary>The next <paramref name="count"/> bits, at most 32, without reading them.</summary>
		public int Peek(int count)
		{
			if (count < 0 || count > 32)
				throw new ArgumentOutOfRangeException(nameof(count), "A read takes 0 to 32 bits.");

			Fill(count);
			return (int)(cache & ((1UL << count) - 1));
		}

		/// <summary>Passes over <paramref name="count"/> bits.</summary>
		public void Skip(int count)
		{
			if (count < 0)
				throw new ArgumentOutOfRangeException(nameof(count), "A skip can't go back.");

			while (count > 32)
			{
				Read(32);
				count -= 32;
			}

			Read(count);
		}

		/// <summary>Passes over the bits up to the next multiple of 32 from the packet's start.</summary>
		public void AlignTo32() => Skip(-Position & 31);

		void Consume(int count)
		{
			cache >>= count;
			cached -= count;
			Position += count;
		}

		void Fill(int count)
		{
			while (cached < count)
			{
				var b = next < end ? data[next] : 0UL;
				next++;
				cache |= b << cached;
				cached += 8;
			}
		}
	}
}
