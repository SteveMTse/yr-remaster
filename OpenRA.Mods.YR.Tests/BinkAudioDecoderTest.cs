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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;
using static OpenRA.Mods.YR.Tests.BinkSound;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkAudioDecoderTest
	{
		static short[] Decode(BinkAudioDecoder decoder, byte[] packet)
		{
			var samples = new List<short>();
			decoder.StartPacket(packet);
			while (decoder.TryDecodeBlock(out var block))
				samples.AddRange(block.ToArray());

			return samples.ToArray();
		}

		// One bin of magnitude 3 at bin 8 or 9 (the cosine or sine of 4 cycles a transform), the rest nothing: a run
		// of eight 4-bit magnitudes from bin 2, then runs of 16 and 512 zeros.
		static Action<BinkBitWriter> ToneBlock(int quantizer, int bin) => w => SoundBlock(w, MonoBands, quantizer, 0, bins =>
		{
			bins.Bit(false).Write(4, 4);
			for (var i = 2; i < 10; i++)
				if (i == bin)
					bins.Write(3, 4).Bit(false);
				else
					bins.Write(0, 4);

			bins.Bit(true).Write(0, 4).Write(0, 4);
			Silence(2)(bins);
		});

		[Test]
		public void ABlockOfItsDcAloneIsFlat()
		{
			var decoder = new BinkAudioDecoder(22050, 1);
			Assert.That(decoder.BlockLength, Is.EqualTo(MonoBlock));
			Assert.That(Decode(decoder, Packet(FlatBlock(DcOf1000))), Is.EqualTo(Enumerable.Repeat((short)1000, MonoBlock)));
		}

		[Test]
		public void APacketHoldsBlocksUntilItsEndAndEachCrossfadesIntoTheNext()
		{
			// The second block's first sixteenth of the transform, 64 samples, fades from the first block's tail.
			var samples = Decode(new BinkAudioDecoder(22050, 1), Packet(FlatBlock(DcOf1000), FlatBlock(0)));
			Assert.That(samples.Take(MonoBlock), Is.All.EqualTo(1000));
			var fade = Enumerable.Range(0, 64).Select(i => (short)Math.Round(1000.0 * (64 - i) / 64, MidpointRounding.ToEven));
			Assert.That(samples.Skip(MonoBlock).Take(64), Is.EqualTo(fade));
			Assert.That(samples.Skip(MonoBlock + 64), Is.All.EqualTo(0));
			Assert.That(samples.Length, Is.EqualTo(2 * MonoBlock));
		}

		[Test]
		public void TheCrossfadeCarriesFromPacketToPacketUntilReset()
		{
			var decoder = new BinkAudioDecoder(22050, 1);
			Decode(decoder, Packet(FlatBlock(DcOf1000)));
			Assert.That(Decode(decoder, Packet(FlatBlock(0)))[0], Is.EqualTo(1000));

			Decode(decoder, Packet(FlatBlock(DcOf1000)));
			decoder.Reset();
			Assert.That(Decode(decoder, Packet(FlatBlock(0))), Is.All.EqualTo(0));
		}

		[TestCase(8, TestName = "AnEvenBinIsACosine")]
		[TestCase(9, TestName = "AnOddBinIsASine")]
		public void ABinIsAToneOfItsQuantizedMagnitude(int bin)
		{
			// Quantizer 60 is e^(60 · 0.15289...) times the root; the transform doubles a bin and halves the sum.
			const int Quantizer = 60;
			var amplitude = 3 * Math.Exp(Quantizer * 0.15289164787221953823) * 2 / (32 * 32768.0) * 32768;
			var samples = Decode(new BinkAudioDecoder(22050, 1), Packet(ToneBlock(Quantizer, bin)));
			for (var n = 0; n < MonoBlock; n++)
			{
				var angle = 2 * Math.PI * 4 * n / 1024;
				var expected = amplitude * (bin % 2 == 0 ? Math.Cos(angle) : Math.Sin(angle));
				Assert.That(samples[n], Is.EqualTo(expected).Within(1.0), $"sample {n}");
			}
		}

		[Test]
		public void TheAgreementOfOverlapsSaysHowAlikeTheJoinedEndsAre()
		{
			// Before any join, nothing disagrees; a block that goes on as the last ended agrees wholly, and one that
			// goes on from it upside down disagrees wholly.
			var decoder = new BinkAudioDecoder(22050, 1);
			Assert.That(decoder.OverlapAgreement, Is.EqualTo(1));
			Decode(decoder, Packet(FlatBlock(DcOf1000), FlatBlock(DcOf1000)));
			Assert.That(decoder.OverlapAgreement, Is.EqualTo(1).Within(1e-6));

			decoder = new BinkAudioDecoder(22050, 1);
			Decode(decoder, Packet(FlatBlock(DcOf1000), FlatBlock(DcOf1000, true)));
			Assert.That(decoder.OverlapAgreement, Is.EqualTo(-1).Within(1e-6));
		}

		[Test]
		public void QuantizersPast95AreTheLast()
		{
			Assert.That(Decode(new BinkAudioDecoder(22050, 1), Packet(ToneBlock(255, 8))),
				Is.EqualTo(Decode(new BinkAudioDecoder(22050, 1), Packet(ToneBlock(95, 8)))));
		}

		[Test]
		public void StereoTracksInterleaveInATransformTwiceAsLong()
		{
			// At 22050 Hz in stereo a transform is 2048 long, a block 1920, and all 25 bands are used.
			var decoder = new BinkAudioDecoder(22050, 2);
			Assert.That(decoder.BlockLength, Is.EqualTo(1920));
			var samples = Decode(decoder, StatedPacket(1920 * 2, w => SoundBlock(w, 25, 0, DcOf1000, Silence(4))));
			Assert.That(samples.Length, Is.EqualTo(1920));
			Assert.That(samples.Distinct().Count(), Is.EqualTo(1));
			Assert.That(samples[0], Is.EqualTo(32000 / Math.Sqrt(2048)).Within(1.0));
		}

		[Test]
		public void ABlockThatStartsPastThePacketsEndYieldsNothing()
		{
			var decoder = new BinkAudioDecoder(22050, 1);
			Assert.That(Decode(decoder, new BinkBitWriter().Write(MonoBlock * 2, 32).Write(0, 32).ToArray()), Is.Empty);
			Assert.That(decoder.SamplesOwed, Is.EqualTo(MonoBlock));
			Assert.That(Decode(decoder, new byte[4]), Is.Empty);
			Assert.That(decoder.SamplesOwed, Is.Zero);
		}

		[Test]
		public void APacketsSamplesEndWhereItSaysTheyDo()
		{
			// Its second block is cut halfway, and the next packet's first block still fades in from that block's tail.
			var decoder = new BinkAudioDecoder(22050, 1);
			var samples = Decode(decoder, StatedPacket(3 * MonoBlock, FlatBlock(DcOf1000), FlatBlock(0)));
			Assert.That(samples.Length, Is.EqualTo(MonoBlock * 3 / 2));
			Assert.That(samples.Skip(MonoBlock + 64), Is.All.EqualTo(0));
			Assert.That(decoder.SamplesOwed, Is.Zero);
			Assert.That(Decode(decoder, Packet(FlatBlock(DcOf1000)))[0], Is.Zero);
		}

		[Test]
		public void APacketThatStatesMoreThanItsBlocksHoldGivesThemAndOwesTheRest()
		{
			var decoder = new BinkAudioDecoder(22050, 1);
			Assert.That(Decode(decoder, StatedPacket(3 * MonoBlock * 2, FlatBlock(DcOf1000))).Length, Is.EqualTo(MonoBlock));
			Assert.That(decoder.SamplesOwed, Is.EqualTo(2 * MonoBlock));
		}

		[Test]
		public void BlocksPastThePacketsStatedLengthGiveNothingButStillLeadIntoTheNext()
		{
			var decoder = new BinkAudioDecoder(22050, 1);
			Assert.That(Decode(decoder, StatedPacket(MonoBlock * 2, FlatBlock(0), FlatBlock(DcOf1000))), Is.All.EqualTo(0));
			Assert.That(Decode(decoder, Packet(FlatBlock(0)))[0], Is.EqualTo(1000));
		}

		[Test]
		public void StereoPacketsEndOnWholeSamplesOfBothChannels()
		{
			// A length stated in the middle of a sample of the two would swap the channels from there on.
			var decoder = new BinkAudioDecoder(22050, 2);
			Assert.That(Decode(decoder, StatedPacket(1001 * 2, w => SoundBlock(w, 25, 0, DcOf1000, Silence(4)))).Length,
				Is.EqualTo(1000));
		}

		[Test]
		public void RefusesTracksItCantDecode()
		{
			Assert.Throws<ArgumentOutOfRangeException>(() => new BinkAudioDecoder(22050, 3));
			Assert.Throws<ArgumentOutOfRangeException>(() => new BinkAudioDecoder(0, 1));
		}
	}
}
