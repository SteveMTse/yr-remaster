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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World)]
	[Desc("Saves a single-player game by itself every so often, as checkpoints that the Load menu offers beside the player's",
		"own saves, and keeps only the newest few (D-416). After upstream OpenRA's AutoSave.")]
	public class CheckpointsInfo : TraitInfo
	{
		[Desc("The game time between two checkpoints, in ticks.")]
		public readonly int Interval = 7500;

		[Desc("How many of the newest checkpoints to keep. The oldest goes as a new one is written.")]
		public readonly int Keep = 10;

		[Desc("The start of a checkpoint's file name, which the map's title and the time of the save follow.")]
		public readonly string Prefix = "checkpoint-";

		public override object Create(ActorInitializer init) { return new Checkpoints(init.World, this); }
	}

	// The saves are the local player's alone: a checkpoint's orders never reach the simulation, so its timer needs no sync.
	public class Checkpoints : ITick
	{
		readonly CheckpointsInfo info;
		readonly bool singlePlayer;
		int ticksToNext;

		public Checkpoints(World world, CheckpointsInfo info)
		{
			this.info = info;
			singlePlayer = world.Type == WorldType.Regular && world.LobbyInfo.GlobalSettings.GameSavesEnabled;
			ticksToNext = info.Interval;
		}

		void ITick.Tick(Actor self)
		{
			var world = self.World;

			// A loaded game counts from the end of its load, which writes no checkpoints of the game it replays.
			if (!singlePlayer || world.IsReplay || world.IsLoadingGameSave || world.IsGameOver || --ticksToNext > 0)
				return;

			ticksToNext = info.Interval;

			// As the in-game menu offers saving: not once the player has won or lost.
			if (!world.Players.Any(p => p.Playable && p.WinState == WinState.Undefined))
				return;

			// The new checkpoint makes up the number, so one fewer of the old stay. Each map keeps its own.
			var prefix = GameSaveFiles.MapPrefix(info.Prefix, world.Map.Title);
			GameSaveFiles.KeepTheNewest(GameSaveFiles.Folder(Game.ModData), prefix, info.Keep - 1);
			world.RequestGameSave(GameSaveFiles.TimestampedName(prefix, DateTime.Now));
		}
	}
}
