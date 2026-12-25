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
using System.Threading.Tasks;
using OpenRA.Mods.Common.Scripting;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Missions;
using OpenRA.Traits;
using OpenRA.Video;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("A mission's films: those its triggers play, and the two that play full screen, one after the other, once it is",
		"won, of which the engine's `MissionData` has a place for one only (docs/design/bink-films.md).")]
	public class MissionFilmsInfo : TraitInfo
	{
		[Desc("The film that plays as the mission is won, by its file's name.")]
		public readonly string Win = null;

		[Desc("The film that plays after the win's, by its file's name.")]
		public readonly string PostScore = null;

		public override object Create(ActorInitializer init) { return new MissionFilms(init.Self.World, this); }
	}

	/// <summary>
	/// Nothing here may reach the simulation but the pause, which goes by orders, as the engine's own films' does: films
	/// play only where a window shows them.
	/// </summary>
	public class MissionFilms : IGameOver, IFilmHost
	{
		// The radar's player among the game's widgets, and the widget that holds the game menu while it is open.
		const string RadarPlayer = "PLAYER";
		const string MenuRoot = "MENU_ROOT";

		readonly World world;
		readonly string[] filmsOfAWin;
		readonly FilmSchedule films;

		// The player that shows the radar's film of ours, and that film, to end it at once.
		VideoPlayerWidget radarPlayer;
		IVideo radarFilm;

		public MissionFilms(World world, MissionFilmsInfo info)
		{
			this.world = world;
			filmsOfAWin = new[] { info.Win, info.PostScore }.Where(film => film != null).ToArray();
			films = new FilmSchedule(this);
		}

		/// <summary>
		/// Plays <paramref name="file"/> full screen, the game held until it ends, if it can play: after the full-screen
		/// film shown, if any, and in place of the radar's film of ours.
		/// </summary>
		public void PlayFullscreen(string file)
		{
			// Checked first, as the radar's film ends only for a film that plays.
			if (FilmPlayer.CanPlay(file) && films.FullscreenFilmAsked(file))
				PlayFullscreenFilm(file);
		}

		void PlayFullscreenFilm(string file)
		{
			FilmPlayer.PlayFullscreen(world, new[] { file }, () =>
			{
				var next = films.FullscreenFilmEnded();
				if (next != null)
					PlayFullscreenFilm(next);
			});
		}

		/// <summary>
		/// Plays <paramref name="file"/> in the radar if it can play, in place of the film shown there, and holds the game
		/// until it ends if <paramref name="holdsGame"/> says so. Unlike the engine's Media.PlayFMVInRadar, it plays a
		/// film it has played before, which that one's player ignores, and ends a film its radar never draws.
		/// </summary>
		public void PlayInRadar(string file, bool holdsGame)
		{
			if (!FilmPlayer.CanPlay(file))
				return;

			var player = Ui.Root.GetOrNull<VideoPlayerWidget>(RadarPlayer);
			if (player == null)
				return;

			var film = films.RadarFilmAsked(holdsGame);
			if (film == 0)
				return;

			// The sound decodes as the film loads, which takes too long for a tick. Whatever the load meets, the film comes
			// back, so that the hold it took is let go.
			Task.Run(() =>
			{
				IVideo video = null;
				try
				{
					video = FilmPlayer.Load(file);
				}
				catch (Exception e)
				{
					// FilmPlayer.Load logs the faults it expects; any other would end with this task, unseen.
					Log.Write("debug", $"A film couldn't be loaded: {e}");
				}

				Game.RunAfterTick(() => ShowInRadar(player, film, video, holdsGame));
			});
		}

		void ShowInRadar(VideoPlayerWidget player, int film, IVideo video, bool holdsGame)
		{
			// The game may have been left while the film loaded, and its world with it.
			if (world.Disposing)
				return;

			// The film's length as its player times it: its frames at the rate the engine takes.
			var length = video == null || video.Framerate == 0 ? 0 : video.FrameCount * 1000 / video.Framerate;
			if (!films.RadarFilmLoaded(film, video != null, holdsGame, length))
				return;

			radarPlayer = player;
			radarFilm = video;
			player.Play(video);
			player.PlayThen(() => films.RadarPlayerEnded(film));
		}

		void IGameOver.GameOver(World world)
		{
			// Before the engine's handler of a game's end, which runs after this one and may play a film of MissionData.
			films.GameEnded();

			if (filmsOfAWin.Length == 0 || world.LocalPlayer == null || world.LocalPlayer.WinState != WinState.Won)
				return;

			// As that handler: no films after a fatal error.
			var script = world.WorldActor.TraitOrDefault<LuaScript>();
			if (script != null && script.FatalErrorOccurred)
				return;

			// That handler closes the game's windows and opens the view of its end, which the films then play over.
			Game.RunAfterTick(() =>
			{
				films.WinFilmsStart();
				FilmPlayer.PlayFullscreen(world, filmsOfAWin, () => films.FullscreenFilmEnded());
			});
		}

		bool IFilmHost.LoadingSave => world.IsLoadingGameSave;

		bool IFilmHost.MenuOpen => Ui.Root.GetOrNull(MenuRoot)?.Children.Count > 0;

		long IFilmHost.Now => Game.RunTime;

		void IFilmHost.SetPaused(bool paused) => world.SetPauseState(paused);

		void IFilmHost.CloseRadarFilm()
		{
			// A film the engine's own radar helper has put in its place since isn't ours to end.
			if (radarPlayer.Video != radarFilm)
				return;

			// Not by the player's Stop, whose deferred call would reach the end of the film it plays next.
			Game.Sound.StopVideo();
			radarPlayer.Play(null);
		}

		void IFilmHost.StopFilmSound() => Game.Sound.StopVideo();

		void IFilmHost.RunAfter(int delay, Action action)
		{
			Game.RunAfterDelay(delay, () =>
			{
				if (!world.Disposing)
					action();
			});
		}
	}
}
