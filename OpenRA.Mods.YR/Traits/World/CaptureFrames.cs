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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("In a replay of the map, saves a screenshot of each listed world tick to Captures/<renderer>/tick-<tick>.png in the",
		"support folder, freezing the replay at that tick so that every renderer draws the same frame, and quits after the last.",
		"In the map editor, saves each listed tick of the editor's world to Captures/<renderer>/Editor/tick-<tick>.png likewise.",
		"In a game of the map, plays on past the last of those ticks and quits, so that its replay holds them all: a replay is",
		"the same on every run, but each game draws a new random seed.",
		"For the test map that compares renderers (tools/testmaps/render_parity.py): never give it to a playable map.")]
	public class CaptureFramesInfo : TraitInfo, IRulesetLoaded
	{
		[FieldLoader.Require]
		[Desc("World ticks to capture, in increasing order.")]
		public readonly int[] Ticks = Array.Empty<int>();

		[Desc("Ticks a game plays past the last capture tick before quitting, so that its replay surely reaches it.")]
		public readonly int RecordMargin = 25;

		[Desc("Milliseconds between freezing and saving, so that the frozen frame has been drawn.")]
		public readonly int SaveDelay = 500;

		[Desc("Milliseconds between the last file appearing and quitting, for its write to finish.")]
		public readonly int QuitDelay = 1000;

		public override object Create(ActorInitializer init) => new CaptureFrames(init.World, this);

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			if (Ticks.Length == 0)
				throw new YamlException("CaptureFrames: Ticks cannot be empty.");

			if (Ticks[0] < 1)
				throw new YamlException("CaptureFrames: First tick must be at least 1.");

			if (RecordMargin < 1)
				throw new YamlException("CaptureFrames: RecordMargin must be at least 1.");

			var invalidPair = Ticks.Zip(Ticks.Skip(1), (a, b) => new { a, b }).FirstOrDefault(p => p.a >= p.b);
			if (invalidPair != null)
				throw new YamlException($"CaptureFrames: Ticks must increase, but {invalidPair.b} follows {invalidPair.a}.");
		}
	}

	// Only a replay or the map editor is captured: each game draws a new random seed, so no two games play out alike.
	// Renderer.SaveScreenshot is called rather than Game.TakeScreenshot, which also posts a chat line naming a
	// timestamped file, so the next frame would differ from run to run.
	public class CaptureFrames : ITick
	{
		const int PollDelay = 250;

		readonly CaptureFramesInfo info;
		readonly bool editor;
		readonly string directory;
		int next;

		public CaptureFrames(World world, CaptureFramesInfo info)
		{
			this.info = info;
			editor = world.Type == WorldType.Editor;
			directory = Path.Combine(Platform.SupportDir, "Captures", Game.Settings.Game.Platform);
			if (editor)
				directory = Path.Combine(directory, "Editor");
		}

		void ITick.Tick(Actor self)
		{
			var world = self.World;
			if (!editor && !world.IsReplay)
			{
				if (world.WorldTick == info.Ticks[^1] + info.RecordMargin)
					Game.Exit();

				return;
			}

			if (next >= info.Ticks.Length || world.WorldTick != info.Ticks[next])
				return;

			var tick = info.Ticks[next++];
			Freeze(world, true);

			Game.RunAfterDelay(info.SaveDelay, () =>
			{
				Directory.CreateDirectory(directory);
				var path = Path.Combine(directory, $"tick-{tick}.png");

				// A file left by an earlier run would pass for this one.
				File.Delete(path);
				Game.Renderer.SaveScreenshot(path);

				if (next < info.Ticks.Length)
					Freeze(world, false);
				else
					QuitOnceWritten(path);
			});
		}

		// A replay is frozen by setting ReplayTimestep to 0, which stops its recorded orders with its actors: pausing its
		// world would stop only the actors, and the orders would run ahead of them. The editor runs no orders, and only a
		// replay's game loop reads ReplayTimestep, so its world is paused.
		void Freeze(World world, bool frozen)
		{
			if (editor)
				world.SetLocalPauseState(frozen);
			else
				world.ReplayTimestep = frozen ? 0 : world.Timestep;
		}

		// The engine encodes the image on a worker thread, which takes seconds for a large window, and
		// writes the file in one go when done: quitting before it appears would lose it.
		void QuitOnceWritten(string path)
		{
			if (File.Exists(path))
				Game.RunAfterDelay(info.QuitDelay, Game.Exit);
			else
				Game.RunAfterDelay(PollDelay, () => QuitOnceWritten(path));
		}
	}
}
