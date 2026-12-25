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
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class FilmScheduleTest
	{
		// A radar film's length in milliseconds.
		const int Length = 4000;

		Host host;
		FilmSchedule films;

		[SetUp]
		public void SetUp()
		{
			host = new Host();
			films = new FilmSchedule(host);
		}

		// Shows a radar film asked for now, and gives its number.
		int ShowRadarFilm(bool holdsGame)
		{
			var film = films.RadarFilmAsked(holdsGame);
			Assert.That(films.RadarFilmLoaded(film, true, holdsGame, Length), Is.True);
			return film;
		}

		[Test]
		public void AFilmShownTakesTheShownFilmsPlaceAndTheGameStaysHeldUntilTheLastThatHoldsItEnds()
		{
			ShowRadarFilm(true);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			// The player puts the second in the first's place, whose hold it lets go: the second's still holds.
			var second = ShowRadarFilm(true);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(0));

			host.Wait(Length);
			films.RadarPlayerEnded(second);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(films.RadarShowsFilm, Is.False);
		}

		[Test]
		public void AFilmThatHoldsTheGameLetsItGoWhenOneThatDoesntTakesItsPlace()
		{
			ShowRadarFilm(true);
			var second = ShowRadarFilm(false);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
			Assert.That(films.RadarShowsFilm, Is.True);

			host.Wait(Length);
			films.RadarPlayerEnded(second);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void AFilmAskedForBeforeTheLastIsPassedOverWhicheverLoadsFirst()
		{
			var first = films.RadarFilmAsked(true);
			var second = films.RadarFilmAsked(false);

			Assert.That(films.RadarFilmLoaded(second, true, false, Length), Is.True);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			// The first loads last: it never shows, and its hold is let go.
			Assert.That(films.RadarFilmLoaded(first, true, true, Length), Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
			Assert.That(films.RadarShowsFilm, Is.True);
		}

		[Test]
		public void AFilmAskedForBeforeTheLastThatLoadsFirstIsPassedOverAndTheLastShows()
		{
			var first = films.RadarFilmAsked(true);
			var second = films.RadarFilmAsked(true);

			Assert.That(films.RadarFilmLoaded(first, true, true, Length), Is.False);
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			Assert.That(films.RadarFilmLoaded(second, true, true, Length), Is.True);
			host.Wait(Length);
			films.RadarPlayerEnded(second);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void AFilmThatFailsToLoadLetsGoOfTheGame()
		{
			var film = films.RadarFilmAsked(true);
			Assert.That(films.RadarFilmLoaded(film, false, true, 0), Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
			Assert.That(films.RadarShowsFilm, Is.False);
		}

		[Test]
		public void ARadarFilmItsPlayerNeverEndsEndsByItsLengthAndLetsGoOfTheGame()
		{
			// The radar is hidden: its player draws nothing, so it never sees the film's end.
			ShowRadarFilm(true);
			host.Wait(Length + FilmSchedule.EndMargin - 1);
			Assert.That(films.RadarShowsFilm, Is.True);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			host.Wait(1);
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void TheLengthOfAFilmThatHasEndedDoesntEndTheFilmShownAfterIt()
		{
			var first = ShowRadarFilm(false);
			host.Wait(Length);
			films.RadarPlayerEnded(first);

			ShowRadarFilm(true);
			host.Wait(FilmSchedule.EndMargin);
			Assert.That(films.RadarShowsFilm, Is.True);
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));
		}

		[Test]
		public void AnEndThePlayerCallsForTheFilmBeforeIsIgnoredAndTheFilmEndsByItsLength()
		{
			// The player calls a film's end a tick late, for whatever film it plays by then.
			var film = ShowRadarFilm(true);
			host.Wait(Length / 2 - 1);
			films.RadarPlayerEnded(film);
			Assert.That(films.RadarShowsFilm, Is.True);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			host.Wait(Length / 2 + 1 + FilmSchedule.EndMargin);
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void AnEndThePlayerCallsFromHalfTheFilmOnEndsIt()
		{
			var film = ShowRadarFilm(true);
			host.Wait(Length / 2);
			films.RadarPlayerEnded(film);
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void TheRadarsFilmEndsAsAFullscreenFilmStartsWhichHoldsTheGameInItsPlace()
		{
			ShowRadarFilm(true);

			// Both films' sound would be the engine's one sound for films: the radar's ends at once.
			Assert.That(films.FullscreenFilmAsked("film"), Is.True);
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(films.FullscreenUp, Is.True);

			// The full-screen player holds the game until its film ends, and lets it go as it does.
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));
			Assert.That(films.FullscreenFilmEnded(), Is.Null);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
			Assert.That(films.FullscreenUp, Is.False);
		}

		[Test]
		public void AFullscreenFilmLeavesTheRadarAloneWhenItShowsNoFilmOfOurs()
		{
			films.FullscreenFilmAsked("film");
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(0));
		}

		[Test]
		public void TheEndOfARadarFilmClosedForAFullscreenOneChangesNothing()
		{
			var film = ShowRadarFilm(true);
			films.FullscreenFilmAsked("film");

			host.Wait(Length + FilmSchedule.EndMargin);
			films.RadarPlayerEnded(film);
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));
		}

		[Test]
		public void FullscreenFilmsAskedForWhileOneIsUpPlayAfterItInTurn()
		{
			Assert.That(films.FullscreenFilmAsked("first"), Is.True);
			Assert.That(films.FullscreenFilmAsked("second"), Is.False);
			Assert.That(films.FullscreenFilmAsked("third"), Is.False);

			Assert.That(films.FullscreenFilmEnded(), Is.EqualTo("second"));
			Assert.That(films.FullscreenFilmEnded(), Is.EqualTo("third"));
			Assert.That(films.FullscreenUp, Is.True);
			Assert.That(host.Pauses, Is.Empty);

			Assert.That(films.FullscreenFilmEnded(), Is.Null);
			Assert.That(host.Pauses, Is.EqualTo(new[] { false }));
		}

		[Test]
		public void ARadarFilmThatLoadsUnderAFullscreenFilmIsPassedOverAndTheGameStaysHeldUntilThatEnds()
		{
			films.FullscreenFilmAsked("film");
			var film = films.RadarFilmAsked(true);
			Assert.That(films.RadarFilmLoaded(film, true, true, Length), Is.False);
			Assert.That(films.RadarShowsFilm, Is.False);

			// The full-screen player holds the game meanwhile, so the films ask nothing of it until its film ends.
			Assert.That(host.Pauses, Is.Empty);
			films.FullscreenFilmEnded();
			Assert.That(host.Pauses, Is.EqualTo(new[] { false }));
		}

		[Test]
		public void AFilmStillLoadingAsTheFullscreenFilmEndsHoldsTheGameAgain()
		{
			films.FullscreenFilmAsked("film");
			var film = films.RadarFilmAsked(true);

			// The full-screen player lets the game go as its film ends; the radar's film to come still holds it.
			films.FullscreenFilmEnded();
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			Assert.That(films.RadarFilmLoaded(film, true, true, Length), Is.True);
			host.Wait(Length);
			films.RadarPlayerEnded(film);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void NoFilmPlaysWhileASavedGameLoadsWhoseFilmsPlayedAsItWasPlayed()
		{
			host.LoadingSave = true;
			Assert.That(films.RadarFilmAsked(true), Is.EqualTo(0));
			Assert.That(films.FullscreenFilmAsked("film"), Is.False);
			Assert.That(films.FullscreenUp, Is.False);
			Assert.That(host.Pauses, Is.Empty);

			// None was put off for later either.
			host.LoadingSave = false;
			Assert.That(films.FullscreenFilmAsked("film"), Is.True);
			Assert.That(films.FullscreenFilmEnded(), Is.Null);
		}

		[Test]
		public void AFilmThatEndsUnderTheGameMenuLetsTheGameGoOnlyOnceTheMenuHasClosed()
		{
			var film = ShowRadarFilm(true);
			host.MenuOpen = true;
			host.Wait(Length);
			films.RadarPlayerEnded(film);
			host.Wait(FilmSchedule.MenuRecheck * 3);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));

			// The menu, as it closes, has put back the pause it found: the films' hold.
			host.MenuOpen = false;
			host.Wait(FilmSchedule.MenuRecheck);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));

			host.Wait(FilmSchedule.MenuRecheck * 3);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, false }));
		}

		[Test]
		public void TheGameMenuDelaysTheFilmsLetGoOnceHoweverOftenTheyLetGo()
		{
			host.MenuOpen = true;
			var film = films.RadarFilmAsked(true);
			films.RadarFilmLoaded(film, false, true, 0);
			film = films.RadarFilmAsked(true);
			films.RadarFilmLoaded(film, false, true, 0);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, true }));

			host.MenuOpen = false;
			host.Wait(FilmSchedule.MenuRecheck);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, true, false }));
		}

		[Test]
		public void AFilmThatHoldsTheGameAgainBeforeTheMenuClosesKeepsItHeld()
		{
			host.MenuOpen = true;
			var film = films.RadarFilmAsked(true);
			films.RadarFilmLoaded(film, false, true, 0);
			films.RadarFilmAsked(true);

			host.MenuOpen = false;
			host.Wait(FilmSchedule.MenuRecheck);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true, true }));
		}

		[Test]
		public void TheGamesEndClosesTheRadarsFilmAndDropsTheFilmsThatHaventPlayed()
		{
			ShowRadarFilm(false);
			films.GameEnded();
			Assert.That(host.RadarFilmsClosed, Is.EqualTo(1));
			Assert.That(films.RadarShowsFilm, Is.False);
			Assert.That(host.FilmSoundsStopped, Is.EqualTo(0));

			Assert.That(films.FullscreenFilmAsked("film"), Is.False);
			Assert.That(films.RadarFilmAsked(true), Is.EqualTo(0));
		}

		[Test]
		public void AFilmThatLoadsAfterTheGamesEndAsksNothingOfTheGame()
		{
			var film = films.RadarFilmAsked(true);
			films.GameEnded();
			Assert.That(films.RadarFilmLoaded(film, true, true, Length), Is.False);
			Assert.That(host.Pauses, Is.EqualTo(new[] { true }));
		}

		[Test]
		public void TheGamesEndStopsTheFullscreenFilmsSoundDropsTheFilmsAskedForAndTheWinsFilmsPlayAlone()
		{
			films.FullscreenFilmAsked("first");
			films.FullscreenFilmAsked("second");

			// The engine closes the full-screen film's window as the game ends, without ending the film.
			films.GameEnded();
			Assert.That(host.FilmSoundsStopped, Is.EqualTo(1));
			Assert.That(films.FullscreenUp, Is.False);

			films.WinFilmsStart();
			Assert.That(films.FullscreenUp, Is.True);
			Assert.That(films.FullscreenFilmEnded(), Is.Null);
			Assert.That(films.FullscreenUp, Is.False);
			Assert.That(host.Pauses, Is.Empty);
		}

		sealed class Host : IFilmHost
		{
			// What the films asked of the game, in order: true to hold it, false to let it go.
			public readonly List<bool> Pauses = new();
			readonly List<(long Due, Action Action)> waiting = new();

			public bool LoadingSave { get; set; }
			public bool MenuOpen { get; set; }
			public long Now { get; private set; }
			public int RadarFilmsClosed { get; private set; }
			public int FilmSoundsStopped { get; private set; }

			public void SetPaused(bool paused) { Pauses.Add(paused); }
			public void CloseRadarFilm() { RadarFilmsClosed++; }
			public void StopFilmSound() { FilmSoundsStopped++; }
			public void RunAfter(int delay, Action action) { waiting.Add((Now + delay, action)); }

			// Moves the clock on, running each action that falls due on the way, earliest first.
			public void Wait(int milliseconds)
			{
				var until = Now + milliseconds;
				while (true)
				{
					var next = -1;
					for (var i = 0; i < waiting.Count; i++)
						if (waiting[i].Due <= until && (next < 0 || waiting[i].Due < waiting[next].Due))
							next = i;

					if (next < 0)
						break;

					var (due, action) = waiting[next];
					waiting.RemoveAt(next);
					Now = due;
					action();
				}

				Now = until;
			}
		}
	}
}
