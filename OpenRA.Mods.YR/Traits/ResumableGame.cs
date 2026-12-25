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
using System.IO;
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Network;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Lets a single-player game outlive the iOS app (docs/design/ios-port.md): the app's host has it saved and paused as",
		"the app leaves the screen, and going on as the app returns. If iOS ends the app in the background meanwhile, the",
		"main menu offers the save at the next start (D-294). Nothing calls it elsewhere.")]
	public class ResumableGameInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new ResumableGame(init.World); }
	}

	public class ResumableGame : IWorldLoaded, INotifyGameLoaded, INotifyGameSaved, INotifyActorDisposing, ITimeAwaySteps
	{
		// The save that Resume started to load, until it has loaded.
		static readonly PendingResume Resuming = new();

		/// <summary>
		/// The trait of the world on the screen, or null while there is none. The engine keeps its current world to itself,
		/// so the app's host finds the game through this.
		/// </summary>
		public static ResumableGame Current { get; private set; }

		readonly World world;
		readonly TimeAway timeAway;

		public ResumableGame(World world)
		{
			this.world = world;
			timeAway = new TimeAway(this);
		}

		/// <summary>
		/// Saves and pauses the game as the app leaves the screen. Returns false, having done nothing, when there is nothing
		/// to save. Otherwise <paramref name="whenSaved"/> runs once the save is written, unless the app returns first.
		/// </summary>
		public bool Leave(Action whenSaved)
		{
			return timeAway.Leave(CanSave(), world.PredictedPaused, whenSaved);
		}

		/// <summary>Goes on with the game as the app returns, which still has it.</summary>
		public void Return()
		{
			timeAway.Return();
		}

		// As the in-game menu offers saving: a single-player game that isn't a replay and that the player hasn't won or lost.
		// And not while a save is still being loaded.
		bool CanSave()
		{
			return world.Type == WorldType.Regular && !world.IsReplay && world.LobbyInfo.GlobalSettings.GameSavesEnabled
				&& !world.IsLoadingGameSave && world.Players.Any(p => p.Playable && p.WinState == WinState.Undefined);
		}

		void ITimeAwaySteps.RequestSave() { world.RequestGameSave(InterruptedGame.SaveFileName); }
		void ITimeAwaySteps.Pause() { world.SetPauseState(true); }
		void ITimeAwaySteps.Unpause() { world.SetPauseState(false); }
		void ITimeAwaySteps.MarkTheSave() { InterruptedGame.Of(Game.ModData).Mark(); }
		void ITimeAwaySteps.ClearTheMark() { InterruptedGame.Of(Game.ModData).Clear(); }

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			Current = this;

			// The menu's map loads before the menu can continue a game and again only once a game has ended, so a resume that
			// hasn't loaded by then never will.
			if (w.Type == WorldType.Shellmap)
				Resuming.Forget();
		}

		void INotifyGameLoaded.GameLoaded(World w)
		{
			// The time since the start goes into the log alone, never into the game's state.
			var line = Resuming.Loaded(w.Map.Uid, w.WorldTick, Game.RunTime);
			if (line != null)
				Log.Write("debug", line);
		}

		void INotifyGameSaved.GameSaved(World w)
		{
			timeAway.Saved();
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			if (Current == this)
				Current = null;
		}

		/// <summary>
		/// The game that iOS ended the app with in the background, which the main menu offers to continue, or null where none
		/// waits. A save that can't be read, as one cut short by the app's end, or whose map has gone, is forgotten with its
		/// mark, so that the menu doesn't offer it again.
		/// </summary>
		public static WaitingGame FindWaitingGame(ModData modData)
		{
			return FindWaitingGame(InterruptedGame.Of(modData), uid =>
			{
				var map = modData.MapCache[uid];
				return map.Status == MapStatus.Available ? map : null;
			});
		}

		/// <summary>
		/// The game that waits among <paramref name="files"/>, as <see cref="FindWaitingGame(ModData)"/> finds it, where
		/// <paramref name="availableMap"/> gives the map of a UID, or null where that map isn't available.
		/// </summary>
		public static WaitingGame FindWaitingGame(InterruptedGame files, Func<string, MapPreview> availableMap)
		{
			var path = files.Peek();
			if (path == null)
			{
				// A mark whose save has gone has nothing to offer.
				files.Clear();
				return null;
			}

			// A save cut short fails in many ways as it is read, as ReplayMetadata treats a replay it can't read.
			GameSave save;
			try
			{
				save = new GameSave(path);
			}
			catch (Exception e)
			{
				Log.Write("debug", $"The interrupted game's save {path} can't be read: {e}");
				files.Clear();
				return null;
			}

			var map = availableMap(save.GlobalSettings.Map);
			if (map == null)
			{
				Log.Write("debug", $"The interrupted game's map {save.GlobalSettings.Map} isn't available.");
				files.Clear();
				return null;
			}

			return new WaitingGame(path, map);
		}

		/// <summary>Continues the waiting game, as the Load menu would load its save, and forgets its mark.</summary>
		public static void Resume(WaitingGame game)
		{
			InterruptedGame.Of(Game.ModData).Clear();

			// As GameSaveBrowserLogic.Load does.
			var orders = new List<Order>
			{
				Order.FromTargetString("LoadGameSave", Path.GetFileName(game.SavePath), true),
				Order.Command($"state {Session.ClientState.Ready}")
			};

			Log.Write("debug", Resuming.Start(game.SavePath, game.Map.Uid, Game.RunTime));
			Game.CreateAndStartLocalServer(game.Map.Uid, orders);
		}
	}
}
