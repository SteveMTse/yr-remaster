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

using System.Text;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using static OpenRA.Mods.YR.Tests.BinkPicture;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class FilmPlayerTest
	{
		static byte[] Film(char revision)
		{
			var film = new BinkFilmBuilder { Revision = revision, Width = 16, Height = 8 };
			film.Frames.Add(BinkFilmBuilder.Packet(Frame(FillRow(16, 16))));
			return film.Build();
		}

		[Test]
		public void AFilmIsReadableWhereThePackagesHoldABinkFilmTheLoaderTakes()
		{
			var files = new InMemoryFiles
			{
				["ours.bik"] = Film('i'),
				["second.bik"] = Film('b'),
				["other.bik"] = Encoding.ASCII.GetBytes("FORM\0\0\0\0WVQAVQHD")
			};

			Assert.That(FilmPlayer.IsReadable(files, "ours.bik"), Is.True);
			Assert.That(FilmPlayer.IsReadable(files, "second.bik"), Is.False);
			Assert.That(FilmPlayer.IsReadable(files, "other.bik"), Is.False);
			Assert.That(FilmPlayer.IsReadable(files, "missing.bik"), Is.False);
		}

		[Test]
		public void AFilmsFileIsItsNameInLowerCase()
		{
			// As the engine's list of the archives' names spells films, which it finds in no other case.
			Assert.That(FilmPlayer.FileOf("Ours"), Is.EqualTo("ours.bik"));
			Assert.That(FilmPlayer.FileOf("OURS"), Is.EqualTo("ours.bik"));
		}

		[Test]
		public void NothingPlaysWhereNoWindowShowsIt()
		{
			// The tests run without the game's renderer, as the test maps' headless platform shows nothing.
			Assert.That(Game.Renderer, Is.Null);
			Assert.That(FilmPlayer.CanPlay("ours.bik"), Is.False);
		}

		[Test]
		public void FilmsThatCantPlayArePassedOverAndNothingIsHeld()
		{
			// Without a world: a film that can't play mustn't reach for it, to hold the game or anything else.
			var played = false;
			FilmPlayer.PlayFullscreen(null, new[] { "ours.bik", "second.bik" }, () => played = true);
			Assert.That(played, Is.True);

			var films = new MissionFilms(null, new MissionFilmsInfo());
			Assert.DoesNotThrow(() => films.PlayFullscreen("ours.bik"));
			Assert.DoesNotThrow(() => films.PlayInRadar("ours.bik", true));
			Assert.DoesNotThrow(() => films.PlayInRadar("ours.bik", false));
		}
	}
}
