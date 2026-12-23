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
		"next start resumes the save. Nothing calls it elsewhere.")]
	public class ResumableGameInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new ResumableGame(init.World); }
	}

	public class ResumableGame : IWorldLoaded, INotifyGameSaved, INotifyActorDisposing
	{
		/// <summary>
		/// The trait of the world on the screen, or null while there is none. The engine keeps its current world to itself,
		/// so the app's host finds the game through this.
		/// </summary>
		public static ResumableGame Current { get; private set; }

		readonly World world;

		// Whether Leave saved the game, which Return then takes back.
		bool left;

		// What to do once the server has written the save that Leave asked for; null while none is wanted.
		Action whenSaved;
		bool pausedForTheApp;

		public ResumableGame(World world)
		{
			this.world = world;
		}

		/// <summary>
		/// Saves and pauses the game as the app leaves the screen. Returns false, having done nothing, when there is nothing
		/// to save, as the in-game menu would offer none: no single-player game, a replay, or a game the player has won or
		/// lost; or while a save is still being loaded. Otherwise <paramref name="whenSaved"/> runs once the save is written.
		/// </summary>
		public bool Leave(Action whenSaved)
		{
			if (world.Type != WorldType.Regular || world.IsReplay || !world.LobbyInfo.GlobalSettings.GameSavesEnabled
				|| world.IsLoadingGameSave || !world.Players.Any(p => p.Playable && p.WinState == WinState.Undefined))
				return false;

			// The save asks for immediate orders and the pause for one of a frame to come, so the save is of the game as it
			// was playing, and a resumed game doesn't start paused.
			left = true;
			this.whenSaved = whenSaved;
			world.RequestGameSave(InterruptedGame.SaveFileName);

			// A game the player paused stays theirs to go on with.
			if (!world.PredictedPaused)
			{
				world.SetPauseState(true);
				pausedForTheApp = true;
			}

			return true;
		}

		/// <summary>
		/// Goes on with the game as the app returns, which still has it. iOS also reports the app's return as it starts,
		/// with nothing to take back, and the mark it may find then is the next start's to resume.
		/// </summary>
		public void Return()
		{
			if (!left)
				return;

			// A save still on its way must not mark the game as left.
			left = false;
			whenSaved = null;
			InterruptedGame.Of(Game.ModData).Clear();
			if (pausedForTheApp)
			{
				world.SetPauseState(false);
				pausedForTheApp = false;
			}
		}

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			Current = this;
		}

		void INotifyGameSaved.GameSaved(World w)
		{
			// Any save of the player's own comes here as well.
			if (whenSaved == null)
				return;

			InterruptedGame.Of(Game.ModData).Mark();
			var saved = whenSaved;
			whenSaved = null;
			saved();
		}

		void INotifyActorDisposing.Disposing(Actor self)
		{
			if (Current == this)
				Current = null;
		}

		/// <summary>
		/// At the app's start: resumes the game that iOS ended the app with in the background, as the Load menu would load its
		/// save, if there is one.
		/// </summary>
		public static void ResumeInterruptedGame(ModData modData)
		{
			var path = InterruptedGame.Of(modData).Take();
			if (path == null)
				return;

			// A save cut short, as by the app's end, fails in many ways as it is read; then the game is simply not resumed, as
			// ReplayMetadata treats a replay it can't read.
			GameSave save;
			try
			{
				save = new GameSave(path);
			}
			catch (Exception e)
			{
				Log.Write("debug", $"The interrupted game's save {path} can't be read: {e}");
				return;
			}

			var map = modData.MapCache[save.GlobalSettings.Map];
			if (map.Status != MapStatus.Available)
			{
				Log.Write("debug", $"The interrupted game's map {save.GlobalSettings.Map} isn't available.");
				return;
			}

			// As GameSaveBrowserLogic.Load does.
			var orders = new List<Order>
			{
				Order.FromTargetString("LoadGameSave", Path.GetFileName(path), true),
				Order.Command($"state {Session.ClientState.Ready}")
			};

			Game.CreateAndStartLocalServer(map.Uid, orders);
		}
	}
}
