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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;
using static OpenRA.Mods.YR.Tests.BinkPicture;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkVideoDecoderTest
	{
		static BinkVideoDecoder Decoded(params byte[][] frames)
		{
			var decoder = new BinkVideoDecoder(16, 8, 'i', false);
			foreach (var frame in frames)
				Assert.That(decoder.TryDecode(frame), Is.True);

			return decoder;
		}

		static byte[] Block(BinkVideoDecoder decoder, int plane, int bx, int by = 0)
		{
			var stride = decoder.Stride(plane);
			return Enumerable.Range(0, 64).Select(i => decoder.Plane(plane)[(by * 8 + i / 8) * stride + bx * 8 + i % 8]).ToArray();
		}

		static byte[] Bytes(int start, int count) => Enumerable.Range(start, count).Select(i => (byte)i).ToArray();

		static int Dequantized(int coefficient, int quantizer) => coefficient * quantizer >> 11;

		// A DC-only block's pixels are its dequantized DC, rounded down by 8 bits.
		static byte FlatPixel(int dc, int[] quantizers, int quantizer) =>
			(byte)((Dequantized(dc, quantizers[quantizer * 64]) + 127) >> 8);

		static byte[] Inverse(int[] block)
		{
			var pixels = new byte[64];
			new BinkDsp().IdctPut(pixels, 0, 8, block);
			return pixels;
		}

		static Row RawRow() => new() { Types = Listed(Raw, Raw), Colors = ColorList(Enumerable.Range(0, 128).ToArray()) };

		[Test]
		public void FilledBlocksTakeTheirColorsAndChromaComesRedFirst()
		{
			var decoder = Decoded(Frame(FillRow(0x20, 0xE0), FillRow(0x40), FillRow(0x90)));
			Assert.That(Block(decoder, Luma, 0), Is.All.EqualTo(0x20));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0xE0));
			Assert.That(Block(decoder, Blue, 0), Is.All.EqualTo(0x40));
			Assert.That(Block(decoder, Red, 0), Is.All.EqualTo(0x90));
		}

		[Test]
		public void AStreamCanRepeatOneValueForTheRow()
		{
			var decoder = Decoded(Frame(new Row { Types = Same(2, Fill), Colors = SameColor(2, 0x5C) }));
			Assert.That(Block(decoder, Luma, 0).Concat(Block(decoder, Luma, 1)), Is.All.EqualTo(0x5C));
		}

		[Test]
		public void APatternBlockTakesOneOfTwoColorsByEachBit()
		{
			var patterns = new[] { 0x01, 0x80, 0xFF, 0x00, 0xAA, 0x55, 0x0F, 0xF0 };
			var row = new Row { Types = Listed(Pattern, Fill), Colors = ColorList(0x10, 0xF0, 0x55), Patterns = PatternList(patterns) };
			var decoder = Decoded(Frame(row));
			var expected = Enumerable.Range(0, 64).Select(i => (byte)(((patterns[i / 8] >> (i % 8)) & 1) != 0 ? 0xF0 : 0x10));
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(expected));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x55));
		}

		[Test]
		public void ARawBlockTakesSixtyFourColorsRowByRow()
		{
			var decoder = Decoded(Frame(RawRow()));
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(Bytes(0, 64)));
			Assert.That(Block(decoder, Luma, 1), Is.EqualTo(Bytes(64, 64)));
		}

		[Test]
		public void ARunBlockFillsItsOrderRunByRun()
		{
			// Four runs of 16, the longest a run can be, each of one colour.
			var row = new Row
			{
				Types = Listed(Run, Fill),
				Colors = ColorList(0x10, 0x20, 0x30, 0x40, 0x77),
				Runs = Same(4, 15),
				Blocks = w => w.Write(5, 4).Bit(true).Bit(true).Bit(true).Bit(true)
			};

			var decoder = Decoded(Frame(row));
			var expected = new byte[64];
			for (var i = 0; i < 64; i++)
				expected[BinkTables.Patterns[5 * 64 + i]] = (byte)(0x10 * (i / 16 + 1));

			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(expected));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x77));
		}

		[Test]
		public void RunsEndingAt63LeaveTheLastPixelAColorOfItsOwn()
		{
			var row = new Row
			{
				Types = Listed(Run, Fill),
				Colors = ColorList(0x33, 0x33, 0x33, 0x33, 0x99, 0x77),
				Runs = Listed(15, 15, 15, 14),
				Blocks = w => w.Write(0, 4).Bit(true).Bit(true).Bit(true).Bit(true)
			};

			var decoder = Decoded(Frame(row));
			var last = BinkTables.Patterns[63];
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(Enumerable.Range(0, 64).Select(i => (byte)(i == last ? 0x99 : 0x33))));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x77));
		}

		[Test]
		public void ARunCanTakeAColorForEachPixel()
		{
			// A run of three pixels with colours of their own, then runs of 16, 16, 16 and 13 of one colour each.
			var row = new Row
			{
				Types = Listed(Run, Fill),
				Colors = ColorList(1, 2, 3, 0x22, 0x22, 0x22, 0x22, 0x77),
				Runs = Listed(2, 15, 15, 15, 12),
				Blocks = w => w.Write(7, 4).Bit(false).Bit(true).Bit(true).Bit(true).Bit(true)
			};

			var decoder = Decoded(Frame(row));
			var expected = Enumerable.Repeat((byte)0x22, 64).ToArray();
			for (var i = 0; i < 3; i++)
				expected[BinkTables.Patterns[7 * 64 + i]] = (byte)(i + 1);

			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(expected));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x77));
		}

		[Test]
		public void ARunPastItsBlocksEndBreaksTheFrame()
		{
			// Four runs of 15 leave 4 pixels, and the fifth run is 16.
			var row = new Row
			{
				Types = Listed(Run, Fill),
				Colors = ColorList(1, 2, 3, 4),
				Runs = Listed(14, 14, 14, 14, 15),
				Blocks = w => w.Write(0, 4).Bit(true).Bit(true).Bit(true).Bit(true)
			};

			Assert.That(new BinkVideoDecoder(16, 8, 'i', false).TryDecode(Frame(row)), Is.False);
		}

		[TestCase(0)]
		[TestCase(3)]
		public void AnIntraBlockOfItsDcAloneIsFlat(int quantizer)
		{
			// The second DC comes as a difference from the first.
			var row = new Row
			{
				Types = Listed(Intra, Intra),
				IntraDcs = DcList(false, 1000, 1013),
				Blocks = w => w.Write(0, 4).Write(quantizer, 4).Write(0, 4).Write(quantizer, 4)
			};
			var decoder = Decoded(Frame(row));
			Assert.That(Block(decoder, Luma, 0), Is.All.EqualTo(FlatPixel(1000, BinkTables.IntraQuantizers, quantizer)));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(FlatPixel(1013, BinkTables.IntraQuantizers, quantizer)));
		}

		[Test]
		public void AnIntraBlocksCoefficientsComeInBitPlanes()
		{
			// Two bit planes. In the first, the group from coefficient 4 is read: 4 is -3, 5 is left for the second
			// plane, 6 and 7 are 2. In the second, 5 is 1.
			const int Quantizer = 2;
			var bits = new BinkBitWriter().Write(2, 4);
			foreach (var bit in new[] { 1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0 })
				bits.Bit(bit == 1);

			var row = new Row
			{
				Types = Listed(Intra, Fill),
				Colors = ColorList(9),
				IntraDcs = DcList(false, 800),
				Blocks = w => WriteBits(w, bits).Write(Quantizer, 4)
			};
			var decoder = Decoded(Frame(row));

			var q = BinkTables.IntraQuantizers.AsSpan(Quantizer * 64, 64);
			var expected = new int[64];
			expected[0] = Dequantized(800, q[0]);
			expected[BinkTables.Scan[4]] = Dequantized(-3, q[4]);
			expected[BinkTables.Scan[5]] = Dequantized(1, q[5]);
			expected[BinkTables.Scan[6]] = Dequantized(2, q[6]);
			expected[BinkTables.Scan[7]] = Dequantized(2, q[7]);
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(Inverse(expected)));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(9), "the block after it reads on from the right bit");
		}

		static BinkBitWriter WriteBits(BinkBitWriter w, BinkBitWriter bits)
		{
			var bytes = bits.ToArray();
			for (var i = 0; i < bits.Position; i++)
				w.Bit(((bytes[i / 8] >> (i % 8)) & 1) != 0);

			return w;
		}

		[Test]
		public void MovedBlocksComeFromTheLastFrame()
		{
			var moved = new Row { Types = Listed(Motion, Motion), X = OffsetList(8, -8), Y = OffsetList(0, 0) };
			var skipped = new Row { Types = Listed(Skip) };
			var decoder = Decoded(Frame(RawRow(), FillRow(0x41), FillRow(0x42)), Frame(moved, skipped, skipped));
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(Bytes(64, 64)));
			Assert.That(Block(decoder, Luma, 1), Is.EqualTo(Bytes(0, 64)));
			Assert.That(Block(decoder, Blue, 0), Is.All.EqualTo(0x41), "a skipped block keeps the last frame's pixels");
			Assert.That(Block(decoder, Red, 0), Is.All.EqualTo(0x42));
		}

		[Test]
		public void AStreamCanRepeatOneOffset()
		{
			var decoder = new BinkVideoDecoder(32, 8, 'i', false);
			var first = new Row { Types = Listed(Fill, Fill, Fill, Fill), Colors = ColorList(1, 2, 3, 4) };
			var moved = new Row { Types = Listed(Skip, Motion, Motion, Skip), X = SameOffset(2, -8), Y = SameOffset(2, 0) };
			var chroma = new Row { Types = Same(2, Skip) };
			Assert.That(decoder.TryDecode(Frame32(first, FillRow(5, 6), FillRow(7, 8))), Is.True);
			Assert.That(decoder.TryDecode(Frame32(moved, chroma, chroma)), Is.True);
			Assert.That(Enumerable.Range(0, 4).Select(bx => Block(decoder, Luma, bx)[0]), Is.EqualTo(new byte[] { 1, 1, 2, 4 }));
		}

		static byte[] Frame32(Row luma, Row blue, Row red)
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, luma);
			WritePlane(w, red);
			WritePlane(w, blue);
			return w.ToArray();
		}

		[Test]
		public void TheFirstFramesMovedBlocksComeFromItself()
		{
			var decoder = Decoded(Frame(new Row { Types = Listed(Fill, Motion), Colors = ColorList(0x66), X = OffsetList(-8), Y = OffsetList(0) }));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x66));
		}

		[TestCase(0, -1, TestName = "AMoveFromAboveThePlaneBreaksTheFrame")]
		[TestCase(1, 0, TestName = "AMovePastTheLastBlocksStartBreaksTheFrame")]
		public void AMoveFromOutsideThePlaneBreaksTheFrameAndKeepsTheLast(int x, int y)
		{
			var decoder = Decoded(Frame(RawRow()));
			var moved = new Row { Types = Listed(Skip, Motion), X = OffsetList(x), Y = OffsetList(y) };
			Assert.That(decoder.TryDecode(Frame(moved)), Is.False);
			Assert.That(Block(decoder, Luma, 1), Is.EqualTo(Bytes(64, 64)));
		}

		[Test]
		public void AResidueRefinesWhatItFindsUntilItsChangesAreSpent()
		{
			// Four changes at most. The bit plane of 2 finds coefficient 0 at -2, leaves 1 for later and finds 2 and 3 at
			// 2; the plane of 1 then refines coefficient 0 to -3, the fourth change.
			var bits = new[] { 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 0, 1 };
			var row = new Row
			{
				Types = Listed(Residue, Skip),
				X = OffsetList(0),
				Y = OffsetList(0),
				Blocks = w =>
				{
					w.Write(3, 7).Write(1, 3);
					foreach (var bit in bits)
						w.Bit(bit == 1);
				}
			};

			var decoder = Decoded(Frame(RawRow()), Frame(row));
			var expected = Bytes(0, 64);
			expected[0] = unchecked((byte)-3);
			expected[BinkTables.Scan[2]] += 2;
			expected[BinkTables.Scan[3]] += 2;
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(expected));
		}

		[Test]
		public void AnInterBlockAddsItsDctToTheMovedBlock()
		{
			var row = new Row
			{
				Types = Listed(Inter, Skip),
				X = OffsetList(8),
				Y = OffsetList(0),
				InterDcs = DcList(true, -300),
				Blocks = w => w.Write(0, 4).Write(1, 4)
			};
			var decoder = Decoded(Frame(RawRow()), Frame(row));
			var change = (Dequantized(-300, BinkTables.InterQuantizers[64]) + 127) >> 8;
			Assert.That(Block(decoder, Luma, 0), Is.EqualTo(Bytes(64, 64).Select(p => unchecked((byte)(p + change)))));
		}

		[Test]
		public void AScaledFillFillsSixteenBySixteen()
		{
			var decoder = Decoded(Frame(new Row { Types = Listed(Scaled), SubTypes = Listed(Fill), Colors = ColorList(0x42) }));
			Assert.That(Block(decoder, Luma, 0).Concat(Block(decoder, Luma, 1)), Is.All.EqualTo(0x42));
		}

		[Test]
		public void ScaledBlocksDoubleTheirEightByEight()
		{
			var patterns = new[] { 0x0F, 0xF0, 0x33, 0xCC, 0x01, 0x02, 0x04, 0x08 };
			var raw = Enumerable.Range(100, 64).ToArray();
			foreach (var (subType, colors, expected) in new[]
			{
				(Pattern, new[] { 0x10, 0x20 }, Enumerable.Range(0, 64).Select(i => ((patterns[i / 8] >> (i % 8)) & 1) != 0 ? 0x20 : 0x10)),
				(Raw, raw, raw.AsEnumerable()),
			})
			{
				var row = new Row { Types = Listed(Scaled), SubTypes = Listed(subType), Colors = ColorList(colors), Patterns = PatternList(patterns) };
				var decoder = Decoded(Frame(row));
				for (var y = 0; y < 8; y++)
					for (var x = 0; x < 16; x++)
						Assert.That(decoder.Plane(Luma)[y * decoder.Stride(Luma) + x], Is.EqualTo(expected.ElementAt(y / 2 * 8 + x / 2)),
							$"{subType} at ({x}, {y})");
			}
		}

		[Test]
		public void ScaledRunsAndIntraBlocksDoubleToo()
		{
			var runRow = new Row
			{
				Types = Listed(Scaled),
				SubTypes = Listed(Run),
				Colors = ColorList(0x24, 0x24, 0x24, 0x24),
				Runs = Same(4, 15),
				Blocks = w => w.Write(9, 4).Bit(true).Bit(true).Bit(true).Bit(true)
			};
			var run = Decoded(Frame(runRow));
			Assert.That(Block(run, Luma, 0).Concat(Block(run, Luma, 1)), Is.All.EqualTo(0x24));

			var intraRow = new Row { Types = Listed(Scaled), SubTypes = Listed(Intra), IntraDcs = DcList(false, 1500), Blocks = w => w.Write(0, 8) };
			var intra = Decoded(Frame(intraRow));
			Assert.That(Block(intra, Luma, 0).Concat(Block(intra, Luma, 1)), Is.All.EqualTo(FlatPixel(1500, BinkTables.IntraQuantizers, 0)));
		}

		[Test]
		public void AScaledBlocksTypesAtOddPlacesStandForItsOtherQuarters()
		{
			// 32×16: two scaled blocks in the first row of blocks, and one type each for their halves in the second.
			var decoder = new BinkVideoDecoder(32, 16, 'i', false);
			var top = new Row { Types = Listed(Scaled, Scaled, Scaled, Scaled), SubTypes = Listed(Fill, Fill), Colors = ColorList(0x51, 0x52) };
			var bottom = new Row { Types = Nothing, Patterns = Nothing, X = Nothing, Y = Nothing, IntraDcs = Nothing, InterDcs = Nothing, Runs = Nothing };
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, top, bottom);
			WritePlane(w, FillRow(0x53, 0x54));
			WritePlane(w, FillRow(0x55, 0x56));
			Assert.That(decoder.TryDecode(w.ToArray()), Is.True);
			foreach (var (bx, by, color) in new[] { (0, 0, 0x51), (1, 1, 0x51), (2, 0, 0x52), (3, 1, 0x52) })
				Assert.That(Block(decoder, Luma, bx, by), Is.All.EqualTo(color), $"block ({bx}, {by})");

			Assert.That(Block(decoder, Red, 1), Is.All.EqualTo(0x54), "the chroma planes read on from the right bit");
			Assert.That(Block(decoder, Blue, 0), Is.All.EqualTo(0x55));
		}

		[TestCase('g', Blue, Red)]
		[TestCase('h', Red, Blue)]
		public void EarlierRevisionsStoreColorsAsSignAndMagnitude(char revision, int second, int third)
		{
			// Before revision i no bits come before the planes; from revision h the red chroma comes first.
			var w = new BinkBitWriter();
			WritePlane(w, FillRow(0x01, 0x81));
			WritePlane(w, Narrow(FillRow(0x10)));
			WritePlane(w, Narrow(FillRow(0x90)));
			var decoder = new BinkVideoDecoder(16, 8, revision, false);
			Assert.That(decoder.TryDecode(w.ToArray()), Is.True);
			Assert.That(Block(decoder, Luma, 0), Is.All.EqualTo(0x81));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(0x7F));
			Assert.That(Block(decoder, second, 0), Is.All.EqualTo(0x90));
			Assert.That(Block(decoder, third, 0), Is.All.EqualTo(0x70));
		}

		[Test]
		public void TheAlphaPlaneComesFirst()
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, FillRow(0xAA, 0x55));
			w.Write(0, 32);
			WritePlane(w, FillRow(1, 2));
			WritePlane(w, Narrow(FillRow(3)));
			WritePlane(w, Narrow(FillRow(4)));
			var decoder = new BinkVideoDecoder(16, 8, 'i', true);
			Assert.That(decoder.TryDecode(w.ToArray()), Is.True);
			Assert.That(Block(decoder, BinkVideoDecoder.AlphaPlane, 0), Is.All.EqualTo(0xAA));
			Assert.That(Block(decoder, BinkVideoDecoder.AlphaPlane, 1), Is.All.EqualTo(0x55));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(2));
			Assert.That(Block(decoder, Red, 0), Is.All.EqualTo(3));
			Assert.That(Block(decoder, Blue, 0), Is.All.EqualTo(4));
		}

		[Test]
		public void APictureThatEndsAfterItsLumaKeepsTheLastChroma()
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, FillRow(9, 9));
			var decoder = Decoded(Frame(FillRow(1, 2), FillRow(3), FillRow(4)), w.ToArray());
			Assert.That(Block(decoder, Luma, 0), Is.All.EqualTo(9));
			Assert.That(Block(decoder, Blue, 0), Is.All.EqualTo(3));
			Assert.That(Block(decoder, Red, 0), Is.All.EqualTo(4));
		}

		[Test]
		public void TheCountsOfARowTakeTheBitsThePlanesSizeNeeds()
		{
			// 4104 pixels across: 513 luma blocks and 257 of each chroma, whose counts take from 10 to 16 bits.
			var w = new BinkBitWriter().Write(0, 32);
			Trees(w).Write(513, 11).Bit(true).Write(Fill, 4).Write(0, 10).Write(513, 16).Bit(true).Write(2, 4).Write(1, 4);
			foreach (var bits in new[] { 13, 11, 11, 11, 11, 15 })
				w.Write(0, bits);

			w.AlignTo32();
			foreach (var color in new[] { 0x34, 0x56 })
			{
				Trees(w).Write(257, 10).Bit(true).Write(Fill, 4).Write(0, 10).Write(257, 15).Bit(true).Write(color >> 4, 4).Write(color & 15, 4);
				foreach (var bits in new[] { 12, 10, 10, 10, 10, 14 })
					w.Write(0, bits);

				w.AlignTo32();
			}

			var decoder = new BinkVideoDecoder(4104, 8, 'i', false);
			Assert.That(decoder.TryDecode(w.ToArray()), Is.True);
			Assert.That(Block(decoder, Luma, 512), Is.All.EqualTo(0x21));
			Assert.That(Block(decoder, Red, 256), Is.All.EqualTo(0x34));
			Assert.That(Block(decoder, Blue, 256), Is.All.EqualTo(0x56));
		}

		[Test]
		public void BlockTypesFromTwelveRepeatTheLastType()
		{
			// Symbol 12 stands for four more of the type before it.
			var row = new Row { Types = w => w.Write(5, CountBits).Bit(false).Write(Fill, 4).Write(12, 4), Colors = ColorList(1, 2, 3, 4) };
			var decoder = new BinkVideoDecoder(32, 8, 'i', false);
			Assert.That(decoder.TryDecode(Frame32(row, FillRow(5, 6), FillRow(7, 8))), Is.True);
			Assert.That(Enumerable.Range(0, 4).Select(bx => Block(decoder, Luma, bx)[63]), Is.EqualTo(new byte[] { 1, 2, 3, 4 }));
		}

		[Test]
		public void ARunOfBlockTypesPastTheRowBreaksTheFrame()
		{
			var row = new Row { Types = w => w.Write(3, CountBits).Bit(false).Write(Fill, 4).Write(12, 4), Colors = ColorList(1, 2) };
			Assert.That(new BinkVideoDecoder(16, 8, 'i', false).TryDecode(Frame(row)), Is.False);
		}

		[Test]
		public void EqualDcsTakeNoBitsForTheirDifferences()
		{
			var row = new Row { Types = Listed(Intra, Intra), IntraDcs = DcList(false, 700, 700), Blocks = w => w.Write(0, 8).Write(0, 8) };
			var decoder = Decoded(Frame(row));
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(FlatPixel(700, BinkTables.IntraQuantizers, 0)));
		}

		[Test]
		public void ADcOutOfRangeBreaksTheFrame()
		{
			var row = new Row
			{
				Types = Listed(Intra, Intra),
				IntraDcs = w => w.Write(2, CountBits).Write(2047, 11).Write(15, 4).Write(32767, 15).Bit(false)
			};
			Assert.That(new BinkVideoDecoder(16, 8, 'i', false).TryDecode(Frame(row)), Is.False);
		}

		[Test]
		public void MoreValuesThanTheStreamHoldsBreakTheFrame()
		{
			var row = new Row { Types = w => w.Write(1023, CountBits) };
			Assert.That(new BinkVideoDecoder(16, 8, 'i', false).TryDecode(Frame(row)), Is.False);
		}

		[Test]
		public void AnUnknownBlockTypeBreaksTheFrameAndKeepsTheLast()
		{
			var decoder = Decoded(Frame(FillRow(1, 2)));
			Assert.That(decoder.TryDecode(Frame(new Row { Types = Listed(10, Skip) })), Is.False);
			Assert.That(decoder.TryDecode(Frame(new Row { Types = Listed(Scaled), SubTypes = Listed(Skip) })), Is.False);
			Assert.That(Block(decoder, Luma, 1), Is.All.EqualTo(2));
		}

		[Test]
		public void APictureThatEndsBeforeItsTreesIsBroken()
		{
			Assert.That(new BinkVideoDecoder(16, 8, 'i', false).TryDecode(new byte[4]), Is.False);
		}

		[Test]
		public void RefusesWhatItCantDecode()
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new BinkVideoDecoder(0, 8, 'i', false));
			Assert.Throws<ArgumentOutOfRangeException>(() => new BinkVideoDecoder(16, 8, 'b', false));
			Assert.Throws<ArgumentOutOfRangeException>(() => new BinkVideoDecoder(16, 8, 'k', false));
		}
	}
}
