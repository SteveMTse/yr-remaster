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
using System.IO;

namespace OpenRA.Mods.YR.FileFormats.Bink
{
	/// <summary>
	/// Reads the coefficients of a DCT block and the residue of a motion block. Both are coded as bit planes, the most
	/// significant first, over a list of coefficient groups that splits as the bits say which coefficients are nonzero.
	/// </summary>
	public sealed class BinkCoefficients
	{
		// What a list entry stands for: a group of four coefficients to read or split, a split group of eight, the
		// three groups of four it leaves, or one coefficient. An entry of coefficient 0 and mode 0 is used up.
		const int NewGroup = 0;
		const int SplitGroup = 1;
		const int Group = 2;
		const int Single = 3;

		// The list grows down from its middle as groups leave single coefficients, and up as groups split.
		readonly int[] listCoefficients = new int[128];
		readonly int[] listModes = new int[128];
		int listStart;
		int listEnd;

		// The coefficients read so far: a DCT block's in coded order, for dequantization; a residue's as positions in its
		// block, for refinement.
		readonly int[] coded = new int[64];
		int codedCount;

		/// <summary>
		/// Reads the AC coefficients of the block whose DC value <paramref name="block"/> holds, then dequantizes them
		/// all with the one of the 16 <paramref name="quantizers"/> the block names, each 64 entries in coded order.
		/// </summary>
		public void ReadDct(BinkBitReader reader, int[] block, int[] quantizers)
		{
			if (reader.BitsLeft < 4)
				throw new InvalidDataException("A Bink frame's DCT block starts past its end.");

			StartList(NewGroup);
			AddEntry(1, Single);
			AddEntry(2, Single);
			AddEntry(3, Single);
			codedCount = 0;
			for (var bits = reader.Read(4) - 1; bits >= 0; bits--)
			{
				var at = listStart;
				while (at < listEnd)
				{
					if ((listModes[at] | listCoefficients[at]) == 0 || !reader.ReadBit())
					{
						at++;
						continue;
					}

					var coefficient = listCoefficients[at];
					switch (listModes[at])
					{
						case NewGroup:
							listCoefficients[at] = coefficient + 4;
							listModes[at] = SplitGroup;
							ReadGroup(reader, block, coefficient, bits);
							break;
						case Group:
							listCoefficients[at] = listModes[at] = 0;
							at++;
							ReadGroup(reader, block, coefficient, bits);
							break;
						case SplitGroup:
							Split(at, coefficient);
							break;
						default:
							SetCoefficient(block, coefficient, ReadCoefficient(reader, bits));
							listCoefficients[at] = listModes[at] = 0;
							at++;
							break;
					}
				}
			}

			var quantizer = reader.Read(4) * 64;
			block[0] = Dequantize(block[0], quantizers[quantizer]);
			for (var i = 0; i < codedCount; i++)
			{
				var position = BinkTables.Scan[coded[i]];
				block[position] = Dequantize(block[position], quantizers[quantizer + coded[i]]);
			}
		}

		/// <summary>
		/// Reads a residue into <paramref name="block"/>, which holds zeros: each bit plane first refines the
		/// coefficients found so far, then finds new ones. Stops once <paramref name="maxChanges"/> + 1 changes are read.
		/// </summary>
		public void ReadResidue(BinkBitReader reader, short[] block, int maxChanges)
		{
			StartList(NewGroup);
			AddEntry(0, Group);
			codedCount = 0;
			for (var mask = 1 << reader.Read(3); mask != 0; mask >>= 1)
			{
				for (var i = 0; i < codedCount; i++)
				{
					if (!reader.ReadBit())
						continue;

					ref var value = ref block[coded[i]];
					value = (short)(value < 0 ? value - mask : value + mask);
					if (--maxChanges < 0)
						return;
				}

				var at = listStart;
				while (at < listEnd)
				{
					if ((listModes[at] | listCoefficients[at]) == 0 || !reader.ReadBit())
					{
						at++;
						continue;
					}

					var coefficient = listCoefficients[at];
					switch (listModes[at])
					{
						case NewGroup:
							listCoefficients[at] = coefficient + 4;
							listModes[at] = SplitGroup;
							if (ReadResidueGroup(reader, block, coefficient, mask, ref maxChanges))
								return;

							break;
						case Group:
							listCoefficients[at] = listModes[at] = 0;
							at++;
							if (ReadResidueGroup(reader, block, coefficient, mask, ref maxChanges))
								return;

							break;
						case SplitGroup:
							Split(at, coefficient);
							break;
						default:
							listCoefficients[at] = listModes[at] = 0;
							at++;
							if (SetResidue(reader, block, coefficient, mask, ref maxChanges))
								return;

							break;
					}
				}
			}
		}

		static int Dequantize(int coefficient, int quantizer) => unchecked(coefficient * quantizer) >> 11;

		// The magnitude has its top bit implied by the bit plane; then comes the sign, set for negative.
		static int ReadCoefficient(BinkBitReader reader, int bits)
		{
			if (bits == 0)
				return reader.ReadBit() ? -1 : 1;

			var magnitude = reader.Read(bits) | 1 << bits;
			return reader.ReadBit() ? -magnitude : magnitude;
		}

		// The three groups of four coefficients from 4 after a NewGroup's first; the entry stays for the first.
		void Split(int at, int coefficient)
		{
			listModes[at] = Group;
			for (var i = 0; i < 3; i++)
			{
				coefficient += 4;
				AddEntry(coefficient, Group);
			}
		}

		void StartList(int mode)
		{
			listStart = listEnd = 64;
			AddEntry(4, mode);
			AddEntry(24, mode);
			AddEntry(44, mode);
		}

		void AddEntry(int coefficient, int mode)
		{
			listCoefficients[listEnd] = coefficient;
			listModes[listEnd++] = mode;
		}

		// A coefficient whose bit is set is left for a later bit plane, as a single entry at the list's start.
		bool LeftForLater(BinkBitReader reader, int coefficient)
		{
			if (!reader.ReadBit())
				return false;

			listCoefficients[--listStart] = coefficient;
			listModes[listStart] = Single;
			return true;
		}

		void ReadGroup(BinkBitReader reader, int[] block, int coefficient, int bits)
		{
			for (var i = 0; i < 4; i++, coefficient++)
				if (!LeftForLater(reader, coefficient))
					SetCoefficient(block, coefficient, ReadCoefficient(reader, bits));
		}

		void SetCoefficient(int[] block, int coefficient, int value)
		{
			block[BinkTables.Scan[coefficient]] = value;
			coded[codedCount++] = coefficient;
		}

		bool ReadResidueGroup(BinkBitReader reader, short[] block, int coefficient, int mask, ref int maxChanges)
		{
			for (var i = 0; i < 4; i++, coefficient++)
				if (!LeftForLater(reader, coefficient) && SetResidue(reader, block, coefficient, mask, ref maxChanges))
					return true;

			return false;
		}

		// Returns whether the residue has had all its changes.
		bool SetResidue(BinkBitReader reader, short[] block, int coefficient, int mask, ref int maxChanges)
		{
			var position = BinkTables.Scan[coefficient];
			coded[codedCount++] = position;
			block[position] = (short)(reader.ReadBit() ? -mask : mask);
			return --maxChanges < 0;
		}
	}
}
