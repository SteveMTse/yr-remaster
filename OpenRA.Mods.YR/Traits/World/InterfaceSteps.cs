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
using OpenRA.Mods.Common.Widgets;
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	public enum InterfaceStepKind { Click, Hidden, Disabled, Wait, Picture }

	public readonly struct InterfaceStep
	{
		public readonly InterfaceStepKind Kind;

		// The widget's id, or the picture's name.
		public readonly string Argument;
		public readonly int Milliseconds;

		public InterfaceStep(InterfaceStepKind kind, string argument, int milliseconds = 0)
		{
			Kind = kind;
			Argument = argument;
			Milliseconds = milliseconds;
		}
	}

	[TraitLocation(SystemActors.World)]
	[Desc("Test maps only: from a world tick on, takes steps in the game's interface as a player would, and saves pictures",
		"of the screen. The steps run in real time, so they go on while a menu pauses the game. A step whose widget isn't",
		"as it requires stops the game with an error. Does nothing in a replay. Never give it to a playable map.")]
	public class InterfaceStepsInfo : TraitInfo, IRulesetLoaded
	{
		[Desc("World tick at which the first step is taken.")]
		public readonly int StartTick = 1;

		[FieldLoader.Require]
		[Desc("The steps, in order. \"click <widget id>\" clicks a button or checkbox on screen, \"hidden <widget id>\"",
			"requires that no widget of that id is on screen, \"disabled <widget id>\" requires a button on screen that",
			"can't be clicked, \"wait <milliseconds>\" waits, and \"picture <name>\" saves the last drawn frame to",
			"Captures/Interface/<name>.png in the support folder. A picture right after a click shows the frame before it:",
			"wait in between.")]
		public readonly string[] Steps = Array.Empty<string>();

		public override object Create(ActorInitializer init) { return new InterfaceSteps(this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			if (StartTick < 1)
				throw new YamlException("InterfaceSteps: StartTick must be at least 1.");

			ParseSteps(Steps);
		}

		public static InterfaceStep[] ParseSteps(string[] steps)
		{
			if (steps.Length == 0)
				throw new YamlException("InterfaceSteps: Steps cannot be empty.");

			return steps.Select(ParseStep).ToArray();
		}

		static InterfaceStep ParseStep(string step)
		{
			var parts = step.Trim().Split(' ', 2, StringSplitOptions.TrimEntries);
			if (parts.Length != 2)
				throw new YamlException($"InterfaceSteps: step `{step}` needs a kind and what it acts on.");

			var argument = parts[1];
			switch (parts[0])
			{
				case "click":
					return new InterfaceStep(InterfaceStepKind.Click, argument);
				case "hidden":
					return new InterfaceStep(InterfaceStepKind.Hidden, argument);
				case "disabled":
					return new InterfaceStep(InterfaceStepKind.Disabled, argument);
				case "wait":
					if (!Exts.TryParseInt32Invariant(argument, out var milliseconds) || milliseconds < 0)
						throw new YamlException($"InterfaceSteps: step `{step}` must wait a whole number of milliseconds.");

					return new InterfaceStep(InterfaceStepKind.Wait, argument, milliseconds);
				case "picture":
					// The name becomes a file's: a separator or a dot could put it outside the captures' folder.
					if (!argument.All(c => char.IsLetterOrDigit(c) || c == '-'))
						throw new YamlException($"InterfaceSteps: step `{step}` may name its picture with letters, digits and hyphens only.");

					return new InterfaceStep(InterfaceStepKind.Picture, argument);
				default:
					throw new YamlException($"InterfaceSteps: step `{step}` is none of click, hidden, disabled, wait and picture.");
			}
		}
	}

	// A drawn run checks what a player sees and clicks, which a map's script can't reach: it runs inside the world, whose
	// ticks stop while a menu pauses the game, and has no access to the interface.
	public class InterfaceSteps : ITick
	{
		readonly InterfaceStepsInfo info;
		readonly InterfaceStep[] steps;
		readonly string directory;

		public InterfaceSteps(InterfaceStepsInfo info)
		{
			this.info = info;
			steps = InterfaceStepsInfo.ParseSteps(info.Steps);
			directory = Path.Combine(Platform.SupportDir, "Captures", "Interface");
		}

		void ITick.Tick(Actor self)
		{
			// Widgets are opened and closed between ticks, as a player's clicks are.
			var world = self.World;
			if (world.WorldTick == info.StartTick && !world.IsReplay)
				Game.RunAfterTick(() => Take(world, 0));
		}

		void Take(World world, int index)
		{
			// The game may have ended during a wait.
			if (index == steps.Length || !Game.IsCurrentWorld(world))
				return;

			var step = steps[index];
			if (step.Kind == InterfaceStepKind.Wait)
			{
				Game.RunAfterDelay(step.Milliseconds, () => Take(world, index + 1));
				return;
			}

			// The engine runs delayed actions as synced code, and a player's clicks run unsynced: they change the world
			// only through the orders they issue.
			Sync.RunUnsynced(world, () => Act(step));
			Take(world, index + 1);
		}

		void Act(InterfaceStep step)
		{
			switch (step.Kind)
			{
				case InterfaceStepKind.Click:
					var button = ButtonOnScreen(step.Argument);
					if (button.IsDisabled())
						throw new InvalidOperationException($"InterfaceSteps: {step.Argument} is on screen, but can't be clicked.");

					button.OnClick();
					break;
				case InterfaceStepKind.Hidden:
					if (FindOnScreen(Ui.Root, step.Argument) != null)
						throw new InvalidOperationException($"InterfaceSteps: {step.Argument} is on screen, and shouldn't be.");

					break;
				case InterfaceStepKind.Disabled:
					if (!ButtonOnScreen(step.Argument).IsDisabled())
						throw new InvalidOperationException($"InterfaceSteps: {step.Argument} can be clicked, and shouldn't be.");

					break;
				case InterfaceStepKind.Picture:
					SavePicture(step.Argument);
					break;
			}
		}

		static ButtonWidget ButtonOnScreen(string id)
		{
			if (FindOnScreen(Ui.Root, id) is not ButtonWidget button)
				throw new InvalidOperationException($"InterfaceSteps: no button or checkbox {id} is on screen.");

			return button;
		}

		// Only visible widgets are searched, so a widget found is on screen with all its parents. Ids repeat across
		// templates and hidden panels, and only the one on screen is the one a player would click.
		static Widget FindOnScreen(Widget widget, string id)
		{
			if (!widget.IsVisible())
				return null;

			if (widget.Id == id)
				return widget;

			foreach (var child in widget.Children)
			{
				var found = FindOnScreen(child, id);
				if (found != null)
					return found;
			}

			return null;
		}

		void SavePicture(string name)
		{
			Directory.CreateDirectory(directory);
			var path = Path.Combine(directory, name + ".png");

			// A file left by an earlier run would pass for this one. The engine writes the file on a worker thread a
			// moment later, so a map's script gives the last picture time before it ends the run.
			File.Delete(path);
			Game.Renderer.SaveScreenshot(path);
		}
	}
}
