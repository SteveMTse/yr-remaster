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

using System.Collections.Generic;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Writes bits least significant first, as Bink packs them, to build streams for the decoder's tests.</summary>
	sealed class BinkBitWriter
	{
		readonly List<byte> bytes = new();

		public int Position { get; private set; }

		/// <summary>Writes the low <paramref name="count"/> bits of <paramref name="value"/>, its lowest first.</summary>
		public BinkBitWriter Write(int value, int count)
		{
			for (var i = 0; i < count; i++)
				Bit(((value >> i) & 1) != 0);

			return this;
		}

		public BinkBitWriter Bit(bool set)
		{
			if (Position % 8 == 0)
				bytes.Add(0);

			if (set)
				bytes[^1] |= (byte)(1 << (Position % 8));

			Position++;
			return this;
		}

		/// <summary>Writes zeros up to the next multiple of 32 bits.</summary>
		public BinkBitWriter AlignTo32()
		{
			while (Position % 32 != 0)
				Bit(false);

			return this;
		}

		public byte[] ToArray() => bytes.ToArray();
	}
}
