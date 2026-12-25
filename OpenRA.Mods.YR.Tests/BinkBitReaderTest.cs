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
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkBitReaderTest
	{
		static BinkBitReader Over(params byte[] bytes)
		{
			var reader = new BinkBitReader();
			reader.Reset(bytes, 0, bytes.Length);
			return reader;
		}

		[Test]
		public void ReadsEachByteFromItsLowestBit()
		{
			var reader = Over(0b1010_1100, 0xFF);
			Assert.That(reader.Read(3), Is.EqualTo(0b100));
			Assert.That(reader.Read(5), Is.EqualTo(0b10101));
			Assert.That(reader.Read(8), Is.EqualTo(0xFF));
			Assert.That(reader.BitsLeft, Is.Zero);
		}

		[Test]
		public void ReadsAcrossBytesWithTheEarlierByteLow()
		{
			Assert.That(Over(0x34, 0x12).Read(12), Is.EqualTo(0x234));
			Assert.That(Over(0x78, 0x56, 0x34, 0x12).Read(32), Is.EqualTo(0x12345678));
			Assert.That(Over(0xFF, 0xFF, 0xFF, 0xFF).Read(32), Is.EqualTo(-1), "all 32 bits, as an int");
		}

		[Test]
		public void PeekLeavesTheBitsToRead()
		{
			var reader = Over(0xA5);
			Assert.That(reader.Peek(4), Is.EqualTo(0x5));
			Assert.That(reader.Position, Is.Zero);
			Assert.That(reader.Read(8), Is.EqualTo(0xA5));
		}

		[Test]
		public void BitsPastTheEndReadAsZeros()
		{
			var reader = Over(0xFF);
			Assert.That(reader.Read(12), Is.EqualTo(0xFF));
			Assert.That(reader.BitsLeft, Is.EqualTo(-4));
			Assert.That(reader.Read(32), Is.Zero);
		}

		[Test]
		public void ReadsOnlyTheWindowItWasGiven()
		{
			var reader = new BinkBitReader();
			reader.Reset(new byte[] { 0xFF, 0x0F, 0xFF }, 1, 1);
			Assert.That(reader.Read(16), Is.EqualTo(0x0F));
			Assert.That(reader.BitsLeft, Is.EqualTo(-8));
		}

		[Test]
		public void SkipAndAlignMoveFromThePacketsStart()
		{
			var reader = Over(new byte[12]);
			reader.Skip(5);
			reader.AlignTo32();
			Assert.That(reader.Position, Is.EqualTo(32));
			reader.AlignTo32();
			Assert.That(reader.Position, Is.EqualTo(32), "already aligned");
			reader.Skip(40);
			Assert.That(reader.Position, Is.EqualTo(72));
		}

		[Test]
		public void ResetStartsAgain()
		{
			var bytes = new byte[] { 0x01, 0x02 };
			var reader = Over(bytes);
			reader.Read(9);
			reader.Reset(bytes, 0, 2);
			Assert.That(reader.Position, Is.Zero);
			Assert.That(reader.Read(8), Is.EqualTo(1));
		}

		[Test]
		public void RefusesWhatIsNoRead()
		{
			var reader = Over(0);
			Assert.Throws<ArgumentOutOfRangeException>(() => reader.Read(33));
			Assert.Throws<ArgumentOutOfRangeException>(() => reader.Skip(-1));
			Assert.Throws<ArgumentOutOfRangeException>(() => reader.Reset(new byte[2], 1, 2));
		}

		[Test]
		public void ReadsWhatTheTestsWriterWrites()
		{
			var bytes = new BinkBitWriter().Write(5, 3).Bit(true).Write(0x1234, 16).AlignTo32().Write(7, 4).ToArray();
			var reader = Over(bytes);
			Assert.That(reader.Read(3), Is.EqualTo(5));
			Assert.That(reader.ReadBit(), Is.True);
			Assert.That(reader.Read(16), Is.EqualTo(0x1234));
			reader.AlignTo32();
			Assert.That(reader.Read(4), Is.EqualTo(7));
		}
	}
}
