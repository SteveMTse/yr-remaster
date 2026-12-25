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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The engine's side of a mission's films, as <see cref="FilmSchedule"/> asks for it.</summary>
	public interface IFilmHost
	{
		/// <summary>Whether a saved game is loading, which it does by playing the game again from its start.</summary>
		bool LoadingSave { get; }

		/// <summary>
		/// Whether a game menu is open: one holds the game while it is open, and as it closes puts back the pause it found.
		/// </summary>
		bool MenuOpen { get; }

		/// <summary>The time in milliseconds, by the clock the films' sound keeps.</summary>
		long Now { get; }

		/// <summary>Holds the game, or lets it go.</summary>
		void SetPaused(bool paused);

		/// <summary>Ends the radar's film at once, with its sound.</summary>
		void CloseRadarFilm();

		/// <summary>Stops the sound of the film shown full screen.</summary>
		void StopFilmSound();

		/// <summary>Runs <paramref name="action"/> once <paramref name="delay"/> milliseconds have passed, held game or not.</summary>
		void RunAfter(int delay, Action action);
	}

	/// <summary>
	/// When a mission's films play and end, and what they hold meanwhile: the game, which stays held until the last film
	/// that holds it ends, as the engine's pause isn't counted; the radar, which shows one film of ours at a time; and the
	/// screen, which shows one full-screen film at a time. The engine's players share one sound for their films, so a film
	/// never starts under a full-screen one, and the radar's film ends as a full-screen one starts. The radar's player
	/// ends a film only as it draws it, which it doesn't while the radar is hidden, so a radar film ends by its length at
	/// the latest (docs/design/bink-films.md, D-234).
	/// </summary>
	public sealed class FilmSchedule
	{
		/// <summary>
		/// How long past its length a radar film ends if its player hasn't ended it, in milliseconds. The player sees a
		/// film's end only as it draws it, a little after the film's sound has ended.
		/// </summary>
		public const int EndMargin = 1000;

		/// <summary>How often a game the films would let go looks again for the game menu to have closed, in milliseconds.</summary>
		public const int MenuRecheck = 250;

		readonly IFilmHost host;
		readonly Queue<string> fullscreenFilms = new();
		int holds;
		int lastAsked;

		// The radar's film of ours, by the number it was asked for under; 0 for none.
		int radarFilm;
		bool radarFilmHolds;
		long radarFilmShown;
		int radarFilmLength;

		bool letGoWaits;
		bool gameEnded;

		public FilmSchedule(IFilmHost host)
		{
			this.host = host;
		}

		/// <summary>Whether the radar shows a film of ours.</summary>
		public bool RadarShowsFilm => radarFilm != 0;

		/// <summary>
		/// Whether a full-screen film is up. Its player holds the game itself, and lets it go as the film ends.
		/// </summary>
		public bool FullscreenUp { get; private set; }

		/// <summary>
		/// A film is asked for in the radar: the number under which its load and its end come back, or 0 if it doesn't
		/// play: while a saved game loads, whose films played as it was first played, or after the game's end. One that
		/// holds the game holds it from now on, as it loads.
		/// </summary>
		public int RadarFilmAsked(bool holdsGame)
		{
			if (host.LoadingSave || gameEnded)
				return 0;

			if (holdsGame)
				Hold();

			return ++lastAsked;
		}

		/// <summary>
		/// Radar film <paramref name="film"/> has loaded, <paramref name="length"/> milliseconds long, or failed to. Whether
		/// to show it, in place of the radar's film: not if it failed, if a film was asked for after it, under a full-screen
		/// film, whose sound it would take, nor after the game's end. A film shown ends by its length at the latest.
		/// </summary>
		public bool RadarFilmLoaded(int film, bool loaded, bool holdsGame, int length)
		{
			if (!loaded || film != lastAsked || FullscreenUp || gameEnded)
			{
				if (holdsGame)
					Release();

				return false;
			}

			// The film it takes the place of ends here: the radar's player forgets that one's end.
			EndRadarFilm();
			radarFilm = film;
			radarFilmHolds = holdsGame;
			radarFilmShown = host.Now;
			radarFilmLength = length;
			host.RunAfter(length + EndMargin, () =>
			{
				if (radarFilm == film)
					CloseRadarFilm();
			});

			return true;
		}

		/// <summary>
		/// The radar's player has ended film <paramref name="film"/>. It says so a tick late, for whatever film it plays
		/// by then: an end that comes before half the film's length is the film's before, and the film ends by its length.
		/// </summary>
		public void RadarPlayerEnded(int film)
		{
			if (film == radarFilm && host.Now - radarFilmShown >= radarFilmLength / 2)
				CloseRadarFilm();
		}

		/// <summary>
		/// A film is asked for full screen. Whether it plays now: if a full-screen film is up, it plays after the films
		/// asked for before it; while a saved game loads, or after the game's end, it doesn't play.
		/// </summary>
		public bool FullscreenFilmAsked(string film)
		{
			if (host.LoadingSave || gameEnded)
				return false;

			if (FullscreenUp)
			{
				fullscreenFilms.Enqueue(film);
				return false;
			}

			StartFullscreen();
			return true;
		}

		/// <summary>
		/// The full-screen film that played has ended. The film asked for next, which plays now, or null once none is
		/// left: then the game stays held only while films still hold it.
		/// </summary>
		public string FullscreenFilmEnded()
		{
			if (fullscreenFilms.Count > 0)
				return fullscreenFilms.Dequeue();

			FullscreenUp = false;
			if (holds > 0)
				host.SetPaused(true);
			else
				LetGo();

			return null;
		}

		/// <summary>
		/// The game has ended, before the engine's handler of its end closes the full-screen film's window, which it does
		/// without ending the film, and plays a film of its own: the full-screen film's sound stops, the radar's film ends,
		/// and the full-screen films that haven't played are dropped.
		/// </summary>
		public void GameEnded()
		{
			if (FullscreenUp)
				host.StopFilmSound();

			gameEnded = true;
			fullscreenFilms.Clear();
			FullscreenUp = false;
			CloseRadarFilm();
		}

		/// <summary>The films of a won mission start, full screen, after its end.</summary>
		public void WinFilmsStart()
		{
			StartFullscreen();
		}

		void StartFullscreen()
		{
			FullscreenUp = true;
			CloseRadarFilm();
		}

		void CloseRadarFilm()
		{
			if (radarFilm == 0)
				return;

			host.CloseRadarFilm();
			EndRadarFilm();
		}

		void EndRadarFilm()
		{
			if (radarFilm != 0 && radarFilmHolds)
				Release();

			radarFilm = 0;
		}

		void Hold()
		{
			// A full-screen film holds the game already, and lets it go as it ends, when FullscreenFilmEnded looks again.
			if (holds++ == 0 && !FullscreenUp)
				host.SetPaused(true);
		}

		void Release()
		{
			if (--holds == 0 && !FullscreenUp)
				LetGo();
		}

		// The films let the game go only once no game menu is open, or the menu would hold it again for good as it closes.
		void LetGo()
		{
			if (gameEnded)
				return;

			if (!host.MenuOpen)
			{
				host.SetPaused(false);
				return;
			}

			if (letGoWaits)
				return;

			letGoWaits = true;
			host.RunAfter(MenuRecheck, () =>
			{
				letGoWaits = false;
				if (holds == 0 && !FullscreenUp)
					LetGo();
			});
		}
	}
}
