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

using NUnit.Framework;
using OpenRA.Mods.YR.UtilityCommands;
using static OpenRA.Mods.YR.Tests.BinkPicture;
using static OpenRA.Mods.YR.Tests.BinkSound;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckFilmsCommandTest
	{
		// The bytes of two blocks of samples in mono.
		const int TwoBlocks = 2 * MonoBlock * 2;

		[OneTimeSetUp]
		public void AddTheLogsChannel() => Log.AddChannel("debug", null);

		static string FaultOf(byte[] film) => CheckFilmsCommand.Check(new InMemoryFiles { ["film.bik"] = film }, "film.bik").Fault;

		// A film of three grey frames 16×8 in size, each with the sound part given, if any; its second picture may differ.
		static byte[] Film(
			byte[] sound = null, int trackFlags = 0, char revision = 'i', byte[] secondPicture = null, (int, int)? rate = null, int sampleRate = 22050)
		{
			var film = new BinkFilmBuilder { Revision = revision, Width = 16, Height = 8 };
			if (rate != null)
				(film.RateNumerator, film.RateDenominator) = rate.Value;

			if (sound != null)
				film.Tracks.Add((sampleRate, trackFlags));

			for (var i = 0; i < 3; i++)
			{
				var picture = i == 1 && secondPicture != null ? secondPicture : Frame(FillRow(126, 126));
				film.Frames.Add(sound == null ? BinkFilmBuilder.Packet(picture) : BinkFilmBuilder.Packet(picture, sound));
			}

			return film.Build();
		}

		static byte[] Sound(int statedBytes, bool secondUpsideDown = false) =>
			StatedPacket(statedBytes, FlatBlock(DcOf1000), FlatBlock(DcOf1000, secondUpsideDown));

		[Test]
		public void AFilmThatDecodesWholePasses()
		{
			Assert.That(FaultOf(Film()), Is.Null, "without sound");
			Assert.That(FaultOf(Film(Sound(TwoBlocks))), Is.Null, "with sound");
		}

		[Test]
		public void AFilmThatIsntThereOrIsntOneTheDecoderReadsFails()
		{
			Assert.That(CheckFilmsCommand.Check(new InMemoryFiles(), "film.bik").Fault, Is.EqualTo("no package holds it"));
			Assert.That(FaultOf(Film(revision: 'b')), Is.EqualTo("its header isn't one of a film the decoder reads"));
			Assert.That(FaultOf(Film(Sound(TwoBlocks), BinkFilmBuilder.DctFlag)), Is.EqualTo("its sound is coded with the DCT"));
			Assert.That(FaultOf(Film(Sound(TwoBlocks), sampleRate: 0)), Is.EqualTo("its sound has no sample rate"));
		}

		[Test]
		public void SoundWithPicturesAtARateThatIsntWholeFails()
		{
			Assert.That(FaultOf(Film(Sound(TwoBlocks), rate: (30000, 1001))),
				Is.EqualTo("its rate isn't a whole number of frames a second, so its pictures drift from its sound"));
			Assert.That(FaultOf(Film(Sound(TwoBlocks), rate: (30, 2))), Is.Null, "a whole rate");
			Assert.That(FaultOf(Film(rate: (30000, 1001))), Is.Null, "without sound, nothing to drift from");
		}

		[Test]
		public void AFrameThatBreaksTheFormatFails()
		{
			Assert.That(FaultOf(Film(secondPicture: new byte[4])), Is.EqualTo("a frame breaks the format"));
		}

		[Test]
		public void SoundThatEndsInsideAPacketsLastBlockPasses()
		{
			Assert.That(FaultOf(Film(Sound(TwoBlocks - MonoBlock))), Is.Null);
		}

		[Test]
		public void SoundThatDecodesToLessThanItStatesFails()
		{
			Assert.That(FaultOf(Film(Sound(TwoBlocks + 2))), Is.EqualTo("a sound packet decodes to less than it states"));
		}

		[Test]
		public void SoundWhoseBlocksDontJoinFails()
		{
			Assert.That(FaultOf(Film(Sound(TwoBlocks, true))), Is.EqualTo("the sound's blocks don't join"));
		}
	}
}
