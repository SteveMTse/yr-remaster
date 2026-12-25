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
using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;
using static OpenRA.Mods.YR.Tests.BinkPicture;
using static OpenRA.Mods.YR.Tests.BinkSound;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkVideoTest
	{
		const int AlphaFlag = 0x100000;

		// The grey levels of BT.601's limited range: its black and its white.
		const int Black = 16;
		const int White = 235;

		static readonly byte[] BlackPixel = { 0, 0, 0, 255 };
		static readonly byte[] WhitePixel = { 255, 255, 255, 255 };

		// The rows of a pattern block, one bit a pixel.
		static readonly int[] PatternRows = { 0x01, 0x80, 0xFF, 0x00, 0xAA, 0x55, 0x0F, 0xF0 };

		[OneTimeSetUp]
		public void AddTheLogsChannel() => Log.AddChannel("debug", null);

		static BinkVideo Play(BinkFilmBuilder film, bool padded = true)
		{
			var stream = new MemoryStream(film.Build());
			Assert.That(BinkHeader.TryRead(stream, out var header), Is.True);
			return new BinkVideo(stream, 0, header, padded);
		}

		// A silent film 16×8 in size, of revision i: the frames the decoder's tests write.
		static BinkFilmBuilder Pictures(params byte[][] pictures)
		{
			var film = new BinkFilmBuilder { Width = 16, Height = 8 };
			film.Frames.AddRange(pictures.Select(p => BinkFilmBuilder.Packet(p)));
			return film;
		}

		static byte[] Grey(int luma) => Frame(FillRow(luma, luma));

		static byte[] Pixel(BinkVideo video, int x, int y, int rowPixels) => video.CurrentFrameData.AsSpan((y * rowPixels + x) * 4, 4).ToArray();

		// A film whose frames each hold the given parts of their tracks, over a grey picture.
		static BinkFilmBuilder Sounds(int frames, params ((int Rate, int Flags) Track, byte[] Part)[] tracks)
		{
			var film = new BinkFilmBuilder { Width = 16, Height = 8 };
			film.Tracks.AddRange(tracks.Select(t => t.Track));
			for (var i = 0; i < frames; i++)
				film.Frames.Add(BinkFilmBuilder.Packet(Grey(Black), tracks.Select(t => t.Part).ToArray()));

			return film;
		}

		static short[] Samples(BinkVideo video) =>
			Enumerable.Range(0, video.AudioData.Length / 2).Select(i => BitConverter.ToInt16(video.AudioData, 2 * i)).ToArray();

		[TestCase(Black, 128, 128, 0, 0, 0, TestName = "BlackIsSixteen")]
		[TestCase(White, 128, 128, 255, 255, 255, TestName = "WhiteIs235")]
		[TestCase(126, 128, 128, 128, 128, 128, TestName = "GreyHasNoChroma")]
		[TestCase(81, 90, 240, 254, 0, 0, TestName = "RedStaysRed")]
		[TestCase(145, 54, 34, 0, 255, 1, TestName = "GreenStaysGreen")]
		[TestCase(41, 240, 110, 0, 0, 255, TestName = "BlueStaysBlue")]
		public void ColorsAreBt601sLimitedRange(int luma, int blue, int red, int r, int g, int b)
		{
			var video = Play(Pictures(Frame(FillRow(luma, luma), FillRow(blue), FillRow(red))));
			Assert.That(Pixel(video, 5, 3, 16), Is.EqualTo(new[] { (byte)b, (byte)g, (byte)r, (byte)255 }));
		}

		[Test]
		public void EachChromaSampleCoversTwoByTwoPixels()
		{
			var blue = Enumerable.Repeat(128, 64).ToArray();
			blue[8 + 1] = 240;
			var video = Play(Pictures(Frame(FillRow(126, 126), new Row { Types = Listed(Raw), Colors = ColorList(blue) })));
			foreach (var (x, y) in new[] { (2, 2), (3, 2), (2, 3), (3, 3) })
				Assert.That(Pixel(video, x, y, 16)[0], Is.EqualTo(255), $"pixel {x}, {y}");

			foreach (var (x, y) in new[] { (1, 2), (4, 2), (2, 1), (2, 4) })
				Assert.That(Pixel(video, x, y, 16), Is.EqualTo(new byte[] { 128, 128, 128, 255 }), $"pixel {x}, {y}");
		}

		[Test]
		public void APaddedFrameIsTheSizeOfItsTexture()
		{
			// A picture 12×6 is coded as the 16×8 one is: two luma blocks across, one of each chroma.
			var film = Pictures(Frame(FillRow(Black, White)));
			film.Width = 12;
			film.Height = 6;
			var video = Play(film);
			Assert.That(video.CurrentFrameData.Length, Is.EqualTo(16 * 8 * 4));
			Assert.That(Pixel(video, 7, 5, 16), Is.EqualTo(BlackPixel));
			Assert.That(Pixel(video, 11, 5, 16), Is.EqualTo(WhitePixel));
			Assert.That(Pixel(video, 12, 0, 16), Is.EqualTo(new byte[4]));
			Assert.That(Pixel(video, 0, 6, 16), Is.EqualTo(new byte[4]));

			var unpadded = Play(film, false);
			Assert.That(unpadded.CurrentFrameData.Length, Is.EqualTo(12 * 6 * 4));
			Assert.That(Pixel(unpadded, 11, 5, 12), Is.EqualTo(WhitePixel));
		}

		[Test]
		public void AlphaPremultipliesTheColors()
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, FillRow(255, 128));
			w.Write(0, 32);
			WritePlane(w, FillRow(White, White));
			WritePlane(w, Narrow(FillRow(128)));
			WritePlane(w, Narrow(FillRow(128)));
			var film = Pictures(w.ToArray());
			film.VideoFlags = AlphaFlag;
			var video = Play(film);
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(WhitePixel));
			Assert.That(Pixel(video, 8, 0, 16), Is.EqualTo(new byte[] { 128, 128, 128, 128 }));
		}

		[Test]
		public void ACorruptFilmNeverThrows()
		{
			// Every kind of block and a sound track, then bytes changed past the header and its index: a frame may break and
			// the sound may go, but nothing throws, as the game would stop with it.
			var pictures = new[]
			{
				Frame(new Row { Types = Listed(Raw, Raw), Colors = ColorList(Enumerable.Range(0, 128).ToArray()) }),
				Frame(new Row { Types = Listed(Intra, Intra), IntraDcs = DcList(false, 700, 700), Blocks = w => w.Write(0, 8).Write(0, 8) }),
				Frame(new Row { Types = Listed(Skip, Motion), X = OffsetList(-8), Y = OffsetList(0) }),
				Frame(new Row { Types = Listed(Scaled), SubTypes = Listed(Fill), Colors = ColorList(0x42) }),
				Frame(FillRow(Black, White)),
				Frame(new Row { Types = Listed(Pattern, Fill), Colors = ColorList(0x10, 0xF0, 0x55), Patterns = PatternList(PatternRows) }),
				Frame(new Row
				{
					Types = Listed(Run, Fill),
					Colors = ColorList(0x10, 0x20, 0x30, 0x40, 0x77),
					Runs = Same(4, 15),
					Blocks = w => FourRuns(w)
				}),
				Frame(new Row { Types = Listed(Residue, Skip), X = OffsetList(0), Y = OffsetList(0), Blocks = w => FourChanges(w) }),
				Frame(new Row
				{
					Types = Listed(Inter, Skip),
					X = OffsetList(8),
					Y = OffsetList(0),
					InterDcs = DcList(true, -300),
					Blocks = w => w.Write(0, 8)
				}),
			};

			NeverThrowsBroken(16, 8, pictures, 14);
		}

		[Test]
		public void ACorruptWiderFilmNeverThrows()
		{
			// Two rows of blocks, the second of which refills only the streams the first spent; moves in both directions, and
			// scaled blocks of every kind across both rows.
			var pictures = new[]
			{
				WideFrame(
					new Row
					{
						Types = Listed(Raw, Fill, Pattern, Intra),
						Colors = ColorList(Enumerable.Range(0, 64).Concat(new[] { 0x55, 0x10, 0xF0 }).ToArray()),
						Patterns = PatternList(PatternRows),
						IntraDcs = DcList(false, 700),
						Runs = Same(4, 15),
						Blocks = w => w.Write(0, 8)
					},
					new Row
					{
						Types = Listed(Intra, Pattern, Run, Raw),
						SubTypes = Nothing,
						Colors = ColorList(new[] { 0x10, 0xF0, 0x20, 0x30, 0x40, 0x50 }.Concat(Enumerable.Range(64, 64)).ToArray()),
						Patterns = PatternList(PatternRows),
						X = Nothing,
						Y = Nothing,
						IntraDcs = DcList(false, 300),
						InterDcs = Nothing,
						Runs = Nothing,
						Blocks = w => FourRuns(w.Write(0, 8))
					}),
				WideFrame(
					new Row
					{
						Types = Listed(Scaled, Motion, Skip),
						SubTypes = Listed(Fill),
						Colors = ColorList(0x42),
						X = OffsetList(-8),
						Y = OffsetList(8),
						InterDcs = DcList(true, -300)
					},
					new Row
					{
						Types = Listed(Scaled, Residue, Inter),
						Patterns = Nothing,
						X = OffsetList(0, -8),
						Y = OffsetList(0, -8),
						IntraDcs = Nothing,
						InterDcs = Nothing,
						Runs = Nothing,
						Blocks = w => FourChanges(w).Write(0, 8)
					}),
				WideFrame(
					new Row
					{
						Types = Listed(Scaled, Scaled, Scaled, Scaled),
						SubTypes = Listed(Pattern, Raw),
						Colors = ColorList(new[] { 0x10, 0xF0 }.Concat(Enumerable.Range(100, 64)).ToArray()),
						Patterns = PatternList(PatternRows)
					},
					new Row { Types = Nothing, X = Nothing, Y = Nothing, IntraDcs = Nothing, InterDcs = Nothing, Runs = Nothing }),
				WideFrame(
					new Row
					{
						Types = Listed(Scaled, Scaled, Scaled, Scaled),
						SubTypes = Listed(Run, Intra),
						Colors = ColorList(0x20, 0x30, 0x40, 0x50),
						Runs = Same(4, 15),
						IntraDcs = DcList(false, 1500),
						Blocks = w => FourRuns(w).Write(0, 8)
					},
					new Row { Types = Nothing, Patterns = Nothing, X = Nothing, Y = Nothing, InterDcs = Nothing }),
			};

			NeverThrowsBroken(32, 16, pictures, 15);
		}

		// A run block's order of pattern 5, then four runs, each of one colour, which the runs stream makes 16 long.
		static BinkBitWriter FourRuns(BinkBitWriter w) => w.Write(5, 4).Bit(true).Bit(true).Bit(true).Bit(true);

		// A residue of at most four changes, which the bit planes of 2 and 1 spend.
		static BinkBitWriter FourChanges(BinkBitWriter w)
		{
			w.Write(3, 7).Write(1, 3);
			foreach (var bit in new[] { 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 0, 1 })
				w.Bit(bit == 1);

			return w;
		}

		// A frame of a 32×16 picture of revision i: two rows of four luma blocks, then a row of two blocks of each chroma.
		static byte[] WideFrame(Row top, Row bottom)
		{
			var w = new BinkBitWriter().Write(0, 32);
			WritePlane(w, top, bottom);
			WritePlane(w, FillRow(0x80, 0x80));
			WritePlane(w, FillRow(0x80, 0x80));
			return w.ToArray();
		}

		// A film of the pictures, each with a part of a sound track, broken a few bytes at a time past its header and index.
		// The intact pictures each decode, so that what breaks is the test's doing. Seeded, so that a failure repeats.
		static void NeverThrowsBroken(int width, int height, byte[][] pictures, int seed)
		{
			var decoder = new BinkVideoDecoder(width, height, 'i', false);
			foreach (var picture in pictures)
				Assert.That(decoder.TryDecode(picture), Is.True, "the intact film");

			var film = new BinkFilmBuilder { Width = width, Height = height };
			film.Tracks.Add((22050, 0));
			var sound = Packet(FlatBlock(DcOf1000), FlatBlock(DcOf1000));
			foreach (var picture in pictures)
				film.Frames.Add(BinkFilmBuilder.Packet(picture, sound));

			var bytes = film.Build();
			Assert.That(BinkHeader.TryRead(new MemoryStream(bytes), out var intact), Is.True);
			var data = intact.FrameStart(0);
			var random = new Random(seed);
			for (var round = 0; round < 3000; round++)
			{
				var broken = (byte[])bytes.Clone();
				for (var changes = 1 + random.Next(4); changes > 0; changes--)
					broken[data + random.Next(broken.Length - data)] = (byte)random.Next(256);

				Assert.DoesNotThrow(() => PlayThrough(broken), $"round {round}");
			}
		}

		static void PlayThrough(byte[] film)
		{
			var stream = new MemoryStream(film);
			Assert.That(BinkHeader.TryRead(stream, out var header), Is.True);
			var video = new BinkVideo(stream, 0, header, true);
			for (var frame = 1; frame < video.FrameCount; frame++)
				video.AdvanceFrame();
		}

		[Test]
		public void FramesAdvanceUntilTheLastWhichStays()
		{
			var video = Play(Pictures(Grey(Black), Grey(126), Grey(White)));
			Assert.That(video.FrameCount, Is.EqualTo(3));
			Assert.That(video.CurrentFrameIndex, Is.EqualTo(0));
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(BlackPixel));
			video.AdvanceFrame();
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(new byte[] { 128, 128, 128, 255 }));
			video.AdvanceFrame();
			video.AdvanceFrame();
			Assert.That(video.CurrentFrameIndex, Is.EqualTo(3));
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(WhitePixel));
		}

		[Test]
		public void ResetStartsOverAsANewFilmWould()
		{
			// The first frame's skipped block reads the frame being decoded, which a new decoder holds as zeros.
			var first = Frame(new Row { Types = Listed(Fill, Skip), Colors = ColorList(White) });
			var video = Play(Pictures(first, Grey(126)));
			var skipped = Pixel(video, 8, 0, 16);
			video.AdvanceFrame();
			video.Reset();
			Assert.That(video.CurrentFrameIndex, Is.EqualTo(0));
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(WhitePixel));
			Assert.That(Pixel(video, 8, 0, 16), Is.EqualTo(skipped));
			Assert.That(skipped, Is.EqualTo(BlackPixel), "a new decoder's skipped block reads zeros");
		}

		[Test]
		public void ABrokenFrameLeavesTheLastOneShown()
		{
			var film = Pictures(Grey(White), new byte[4], Grey(Black));
			var video = Play(film);
			video.AdvanceFrame();
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(WhitePixel));
			video.AdvanceFrame();
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(BlackPixel));
			Assert.That(video.BrokenFrames, Is.EqualTo(1));
			video.Reset();
			Assert.That(video.BrokenFrames, Is.EqualTo(0));

			// A track's part that runs past its frame breaks the frame too.
			film.Tracks.Add((22050, 0));
			film.Frames[1] = BinkFilmBuilder.Poke(BinkFilmBuilder.Packet(Grey(Black), new byte[4]), 0, 1000);
			film.Frames[0] = BinkFilmBuilder.Packet(Grey(White), new byte[4]);
			film.Frames[2] = BinkFilmBuilder.Packet(Grey(Black), new byte[4]);
			video = Play(film);
			video.AdvanceFrame();
			Assert.That(Pixel(video, 0, 0, 16), Is.EqualTo(WhitePixel));
		}

		[TestCase(15, 1, 15)]
		[TestCase(30000, 1001, 30)]
		[TestCase(1, 2, 1)]
		[TestCase(1000, 1, 255)]
		public void TheFrameRateIsTheHeadersRatioRounded(int numerator, int denominator, int framerate)
		{
			var film = Pictures(Grey(Black));
			film.RateNumerator = numerator;
			film.RateDenominator = denominator;
			Assert.That(Play(film).Framerate, Is.EqualTo(framerate));
		}

		[Test]
		public void TheFirstTracksSoundIsDecodedWhole()
		{
			var video = Play(Sounds(2, ((22050, 0), Packet(FlatBlock(DcOf1000))), ((44100, 0), Packet(FlatBlock(0)))));
			Assert.That(video.HasAudio, Is.True);
			Assert.That(video.AudioChannels, Is.EqualTo(1));
			Assert.That(video.SampleBits, Is.EqualTo(16));
			Assert.That(video.SampleRate, Is.EqualTo(22050));
			Assert.That(Samples(video), Is.EqualTo(Enumerable.Repeat((short)1000, 2 * MonoBlock)));
		}

		[Test]
		public void TheSoundIsAsLongAsItsPartsState()
		{
			// Each part's second block is cut halfway, as the next part is timed from the length the part states.
			var part = StatedPacket(3 * MonoBlock, FlatBlock(DcOf1000), FlatBlock(DcOf1000));
			Assert.That(Samples(Play(Sounds(2, ((22050, 0), part)))), Is.EqualTo(Enumerable.Repeat((short)1000, 3 * MonoBlock)));
		}

		[Test]
		public void StereoSoundKeepsItsRateAndInterleavesItsChannels()
		{
			var stereo = StatedPacket(1920 * 2, w => SoundBlock(w, 25, 0, DcOf1000, Silence(4)));
			var video = Play(Sounds(1, ((22050, BinkFilmBuilder.StereoFlag), stereo)));
			Assert.That(video.AudioChannels, Is.EqualTo(2));
			Assert.That(video.SampleRate, Is.EqualTo(22050));
			Assert.That(video.AudioData.Length, Is.EqualTo(1920 * 2));
		}

		[Test]
		public void SoundTheDecoderCantReadLeavesTheFilmSilent()
		{
			Assert.That(Play(Pictures(Grey(Black))).HasAudio, Is.False);
			Assert.That(Play(Sounds(2, ((22050, BinkFilmBuilder.DctFlag), Packet(FlatBlock(DcOf1000))))).HasAudio, Is.False);
			Assert.That(Play(Sounds(2, ((0, 0), Packet(FlatBlock(DcOf1000))))).HasAudio, Is.False);

			// Parts shorter than their stated size hold no sound.
			var silent = Play(Sounds(2, ((22050, 0), new byte[2])));
			Assert.That(silent.HasAudio, Is.False);
			Assert.That(silent.AudioData, Is.Null);
		}
	}
}
