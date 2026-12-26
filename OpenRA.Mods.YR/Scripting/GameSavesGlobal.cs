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

using System.Collections.Generic;
using System.IO;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Network;
using OpenRA.Scripting;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Scripting
{
	// For test maps that save a game and load it back, as the in-game menu's Save and the Load menu do
	// (D-416). The engine's scripts can neither save nor tell a loaded game from a new one.
	[ScriptGlobal("GameSaves")]
	public class GameSavesGlobal : ScriptGlobal
	{
		// How often, in the clock's milliseconds, a loaded game looks for its menu's Resume.
		const int ResumeLookInterval = 250;

		readonly World world;

		public GameSavesGlobal(ScriptContext context)
			: base(context)
		{
			world = context.World;

			// The order that starts a loaded game says how long its save is before the world exists, so
			// a new world is loading a save from its first moment or never.
			FromSave = world.IsLoadingGameSave;
		}

		[Desc("True when this game was loaded from a save, while the save is replayed and after.")]
		public bool FromSave { get; }

		[Desc("True while the save that this game was loaded from is being replayed.")]
		public bool Loading => world.IsLoadingGameSave;

		[Desc("True once the game has ended. A game whose replay goes out of step with the save that it was loaded",
			"from ends there, with no one having won.")]
		public bool GameOver => world.IsGameOver;

		[Desc("Saves the game under the name, as the in-game menu's Save does. Returns false, and saves nothing,",
			"in a game that can't be saved or while a save is replayed, as that replay asks for its saves again.")]
		public bool Save(string name)
		{
			if (!world.LobbyInfo.GlobalSettings.GameSavesEnabled || world.IsLoadingGameSave)
				return false;

			world.RequestGameSave(FileName(name));
			return true;
		}

		[Desc("True when a save of the name is on disk. For test maps only: a replay can't repeat what the disk held.")]
		public bool Exists(string name)
		{
			return File.Exists(SavePath(name));
		}

		[Desc("How many saves on disk have names that begin with the prefix. For test maps only, as Exists.")]
		public int Count(string prefix)
		{
			var folder = GameSaveFiles.Folder(Game.ModData);
			return Directory.Exists(folder) ? Directory.GetFiles(folder, prefix + "*" + GameSaveFiles.Extension).Length : 0;
		}

		[Desc("Ends this game and loads the save of the name in its place, as the Load menu does.")]
		public void Load(string name)
		{
			var file = FileName(name);
			var map = world.Map.Uid;
			var orders = new List<Order>
			{
				Order.FromTargetString("LoadGameSave", file, true),
				Order.Command($"state {Session.ClientState.Ready}")
			};

			// The world that runs this script can't be ended from inside its own tick.
			Game.RunAfterTick(() => Game.CreateAndStartLocalServer(map, orders));
		}

		[Desc("Presses the game menu's Resume once the save has loaded, as the player would: a loaded game opens paused,",
			"with its menu up.")]
		public void ResumeWhenLoaded()
		{
			// A paused world doesn't tick its scripts, so the look goes on between the clock's frames instead.
			void PressResume()
			{
				if (world.Disposing)
					return;

				var resume = world.IsLoadingGameSave ? null : Ui.Root.GetOrNull<ButtonWidget>("RESUME");
				if (resume != null && resume.IsVisible() && !resume.IsDisabled())
					resume.OnClick();
				else
					Game.RunAfterDelay(ResumeLookInterval, PressResume);
			}

			Game.RunAfterDelay(ResumeLookInterval, PressResume);
		}

		static string FileName(string name) => name + GameSaveFiles.Extension;

		static string SavePath(string name) => Path.Combine(GameSaveFiles.Folder(Game.ModData), FileName(name));
	}
}
