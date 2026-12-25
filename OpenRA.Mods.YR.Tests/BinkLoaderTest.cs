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
using OpenRA.Mods.YR.VideoLoaders;
using static OpenRA.Mods.YR.Tests.BinkPicture;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class BinkLoaderTest
	{
		static BinkFilmBuilder Film(char revision = 'i')
		{
			var film = new BinkFilmBuilder { Revision = revision, Width = 16, Height = 8 };
			film.Frames.Add(BinkFilmBuilder.Packet(Frame(FillRow(235, 235))));
			return film;
		}

		static MemoryStream After(int prefix, byte[] bytes)
		{
			return new MemoryStream(new byte[prefix].Concat(bytes).ToArray()) { Position = prefix };
		}

		[TestCase('f')]
		[TestCase('g')]
		[TestCase('h')]
		[TestCase('i')]
		public void PlaysTheRevisionsItDecodes(char revision)
		{
			Assert.That(new BinkLoader().TryParseVideo(new MemoryStream(Film(revision).Build()), true, out var video), Is.True);
			Assert.That(video, Is.InstanceOf<BinkVideo>());
			Assert.That((video.Width, video.Height, video.FrameCount), Is.EqualTo((16, 8, 1)));
		}

		[Test]
		public void PlaysAFilmThatStartsPartWayIntoItsStream()
		{
			Assert.That(new BinkLoader().TryParseVideo(After(7, Film().Build()), false, out var video), Is.True);
			Assert.That(video.CurrentFrameData.Take(4), Is.EqualTo(new byte[] { 255, 255, 255, 255 }));
		}

		[Test]
		public void DeclinesOtherStreamsAndLeavesThemWhereTheyWere()
		{
			var others = new[]
			{
				Film('b').Build(),
				Film('k').Build(),
				new byte[] { (byte)'K', (byte)'B', (byte)'2', (byte)'a' }.Concat(Film().Build().Skip(4)).ToArray(),
				new byte[] { (byte)'F', (byte)'O', (byte)'R', (byte)'M', 0, 0, 0, 0 },
				Film().Build().Take(20).ToArray(),
				Array.Empty<byte>()
			};

			foreach (var bytes in others)
			{
				var stream = After(3, bytes);
				Assert.That(new BinkLoader().TryParseVideo(stream, true, out var video), Is.False);
				Assert.That(video, Is.Null);
				Assert.That(stream.Position, Is.EqualTo(3));
			}
		}
	}
}
