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
using System.Text;
using NUnit.Framework;
using OpenRA.Mods.YR.FileFormats.Bink;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkHeaderTest
	{
		static BinkFilmBuilder ThreeFrames()
		{
			var film = new BinkFilmBuilder { Width = 640, Height = 480, RateNumerator = 30000, RateDenominator = 1001 };
			film.Frames.Add(new byte[] { 1, 2, 3, 4 });
			film.Frames.Add(new byte[] { 5, 6 });
			film.Frames.Add(new byte[] { 7, 8, 9, 10, 11, 12 });
			return film;
		}

		static BinkHeader Read(byte[] film)
		{
			Assert.That(BinkHeader.TryRead(new MemoryStream(film), out var header), Is.True);
			return header;
		}

		static bool Refuses(byte[] film)
		{
			var stream = new MemoryStream(film);
			var refused = !BinkHeader.TryRead(stream, out var header);
			Assert.That(header, refused ? Is.Null : Is.Not.Null);
			Assert.That(stream.Position, refused ? Is.Zero : Is.Not.Zero, "a refused film leaves the stream where it stood");
			return refused;
		}

		[Test]
		public void ReadsTheHeadersFields()
		{
			var header = Read(ThreeFrames().Build());
			Assert.That(header.Revision, Is.EqualTo('i'));
			Assert.That((header.Width, header.Height), Is.EqualTo((640, 480)));
			Assert.That((header.RateNumerator, header.RateDenominator), Is.EqualTo((30000, 1001)));
			Assert.That(header.FrameCount, Is.EqualTo(3));
			Assert.That(header.AudioTracks, Is.Empty);
			Assert.That(header.HasAlpha, Is.False);
		}

		[Test]
		public void TheIndexGivesEachFramesPlaceWithoutItsKeyFrameBit()
		{
			var film = ThreeFrames();
			var header = Read(film.Build());
			Assert.That(header.FrameStart(0), Is.EqualTo(film.HeaderLength), "the key frame's bit is masked off");
			Assert.That(Enumerable.Range(0, 3).Select(header.FrameLength), Is.EqualTo(new[] { 4, 2, 6 }));
			Assert.That(header.FrameStart(2), Is.EqualTo(film.HeaderLength + 6));
			Assert.That(header.LargestFrame, Is.EqualTo(6));
		}

		[Test]
		public void TheLastFrameEndsAtTheFilmsEvenSize()
		{
			// FFmpeg masks the film's end as it masks each start, so a film of odd length drops its last byte.
			var film = ThreeFrames();
			film.Frames[2] = new byte[7];
			Assert.That(Read(film.Build()).FrameLength(2), Is.EqualTo(6));
		}

		[Test]
		public void ReadsTheRevisionsTheDecoderReads()
		{
			foreach (var revision in "fghi")
			{
				var film = ThreeFrames();
				film.Revision = revision;
				Assert.That(Read(film.Build()).Revision, Is.EqualTo(revision));
			}
		}

		[Test]
		public void RefusesOtherRevisionsAndOtherFormats()
		{
			foreach (var revision in "abcdejk")
			{
				var film = ThreeFrames();
				film.Revision = revision;
				Assert.That(Refuses(film.Build()), Is.True, $"revision {revision}");
			}

			var bink2 = ThreeFrames().Build();
			bink2[0] = (byte)'K';
			bink2[1] = (byte)'B';
			bink2[2] = (byte)'2';
			Assert.That(Refuses(bink2), Is.True);
			Assert.That(Refuses(Encoding.ASCII.GetBytes("FORM\0\0\0\0WVQA")), Is.True);
			Assert.That(Refuses(Array.Empty<byte>()), Is.True);
		}

		[TestCase(8, 0u, TestName = "NoFrames")]
		[TestCase(8, 65536u, TestName = "MoreFramesThanTheEngineCounts")]
		[TestCase(12, 1000u, TestName = "ALargestFramePastTheFilm")]
		[TestCase(20, 0u, TestName = "NoWidth")]
		[TestCase(20, 7681u, TestName = "TooWide")]
		[TestCase(24, 0u, TestName = "NoHeight")]
		[TestCase(24, 4801u, TestName = "TooHigh")]
		[TestCase(28, 0u, TestName = "NoRate")]
		[TestCase(32, 0u, TestName = "NoRateDenominator")]
		[TestCase(28, 0x80000000u, TestName = "ARateTooLarge")]
		[TestCase(40, 257u, TestName = "MoreThan256Tracks")]
		[TestCase(4, 0x7FFFFFFFu, TestName = "AFilmLongerThanItsStream")]
		public void RefusesABrokenHeader(int offset, uint value)
		{
			Assert.That(Refuses(BinkFilmBuilder.Poke(ThreeFrames().Build(), offset, value)), Is.True);
		}

		[Test]
		public void RefusesABrokenIndex()
		{
			// The index starts at 44: each start must pass the one before it, and the first lies past the index.
			var film = ThreeFrames();
			var bytes = film.Build();
			Assert.That(Refuses(BinkFilmBuilder.Poke((byte[])bytes.Clone(), 48, (uint)film.HeaderLength)), Is.True, "a frame of no bytes");
			Assert.That(Refuses(BinkFilmBuilder.Poke((byte[])bytes.Clone(), 52, (uint)film.HeaderLength + 2)), Is.True, "a start before the last");
			Assert.That(Refuses(BinkFilmBuilder.Poke((byte[])bytes.Clone(), 44, 1u)), Is.True, "a frame inside the header");
			Assert.That(Refuses(BinkFilmBuilder.Poke((byte[])bytes.Clone(), 52, 0xFFFFFFF0u)), Is.True, "a start past the film");
		}

		[Test]
		public void RefusesAFilmThatEndsInItsIndex()
		{
			var bytes = ThreeFrames().Build();
			Assert.That(Refuses(bytes.Take(50).ToArray()), Is.True);
			Assert.That(Refuses(bytes.Take(43).ToArray()), Is.True);
		}

		[Test]
		public void ReadsTheFilmFromWhereTheStreamStands()
		{
			var film = ThreeFrames().Build();
			var stream = new MemoryStream(new byte[] { 9, 9, 9 }.Concat(film).ToArray()) { Position = 3 };
			Assert.That(BinkHeader.TryRead(stream, out var header), Is.True);
			Assert.That(header.FrameCount, Is.EqualTo(3));
		}

		[Test]
		public void ReadsTheTracksRatesAndFlags()
		{
			var film = ThreeFrames();
			film.Tracks.Add((22050, BinkFilmBuilder.StereoFlag));
			film.Tracks.Add((44100, BinkFilmBuilder.DctFlag));
			for (var i = 0; i < film.Frames.Count; i++)
				film.Frames[i] = BinkFilmBuilder.Packet(film.Frames[i], Array.Empty<byte>(), Array.Empty<byte>());

			var header = Read(film.Build());
			Assert.That(header.AudioTracks.Select(t => (t.SampleRate, t.Channels, t.UsesDct)),
				Is.EqualTo(new[] { (22050, 2, false), (44100, 1, true) }));
			Assert.That(header.FrameStart(0), Is.EqualTo(44 + 24 + 12));
		}

		[Test]
		public void ReadsTheAlphaFlag()
		{
			var film = ThreeFrames();
			film.VideoFlags = 0x100000;
			Assert.That(Read(film.Build()).HasAlpha, Is.True);
		}

		[Test]
		public void SplitsAFrameIntoTheFirstTracksSoundAndThePicture()
		{
			var header = TwoTracks();
			var packet = BinkFilmBuilder.Packet(new byte[] { 7, 7 }, new byte[] { 1, 2, 3, 4, 5 }, new byte[] { 6, 6, 6, 6 });
			Assert.That(header.TrySplitFrame(packet, out var sound, out var picture), Is.True);
			Assert.That(sound.ToArray(), Is.EqualTo(new byte[] { 1, 2, 3, 4, 5 }));
			Assert.That(picture.ToArray(), Is.EqualTo(new byte[] { 7, 7 }));
		}

		[Test]
		public void APartOfUnderFourBytesHoldsNoSound()
		{
			var header = TwoTracks();
			var packet = BinkFilmBuilder.Packet(new byte[] { 7 }, new byte[] { 1, 2, 3 }, Array.Empty<byte>());
			Assert.That(header.TrySplitFrame(packet, out var sound, out var picture), Is.True);
			Assert.That(sound.Count, Is.Zero);
			Assert.That(picture.ToArray(), Is.EqualTo(new byte[] { 7 }));
		}

		[Test]
		public void RefusesAPartThatRunsPastTheFrame()
		{
			var header = TwoTracks();
			var packet = BinkFilmBuilder.Packet(Array.Empty<byte>(), new byte[] { 1, 2, 3, 4 });
			Assert.That(header.TrySplitFrame(packet, out _, out _), Is.False, "the second track's length is missing");

			BinkFilmBuilder.Poke(packet, 0, 5u);
			Assert.That(header.TrySplitFrame(packet, out _, out _), Is.False, "the first part claims a byte too many");
		}

		[Test]
		public void AFilmWithoutTracksIsAllPicture()
		{
			var header = Read(ThreeFrames().Build());
			Assert.That(header.TrySplitFrame(new byte[] { 1, 2 }, out var sound, out var picture), Is.True);
			Assert.That(sound.Count, Is.Zero);
			Assert.That(picture.Count, Is.EqualTo(2));
		}

		static BinkHeader TwoTracks()
		{
			var film = ThreeFrames();
			film.Tracks.Add((22050, 0));
			film.Tracks.Add((22050, 0));
			for (var i = 0; i < film.Frames.Count; i++)
				film.Frames[i] = BinkFilmBuilder.Packet(film.Frames[i], Array.Empty<byte>(), Array.Empty<byte>());

			return Read(film.Build());
		}
	}
}
