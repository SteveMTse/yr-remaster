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

		// The step as the map writes it, which the error of a step that can't be taken names.
		public readonly string Text;

		public InterfaceStep(InterfaceStepKind kind, string argument, string text, int milliseconds = 0)
		{
			Kind = kind;
			Argument = argument;
			Text = text;
			Milliseconds = milliseconds;
		}
	}

	[TraitLocation(SystemActors.World)]
	[Desc("Test maps only: from a world tick on, takes steps in the game's interface as a player would, and saves pictures",
		"of the screen. The steps run in real time, so they go on while a menu pauses the game, and need a window that is",
		"drawn. A step that can't be taken as written stops the game with an error that names it. Does nothing in a replay.",
		"Never give it to a playable map.")]
	public class InterfaceStepsInfo : TraitInfo, IRulesetLoaded
	{
		[Desc("World tick at which the first step is taken.")]
		public readonly int StartTick = 1;

		[FieldLoader.Require]
		[Desc("The steps, in order. \"click <widget id>\" clicks a button or checkbox on screen, as releasing the mouse",
			"over it does: a dropdown, which opens as the mouse is pressed, is refused. \"hidden <widget id>\" requires a",
			"widget of that id that isn't on screen, \"disabled <widget id>\" a button on screen that can't be clicked.",
			"\"wait <milliseconds>\" waits, and",
			"\"picture <name>\" saves the last drawn frame to Captures/Interface/<name>.png in the support folder and waits",
			"until the file is written. A picture right after a click shows the frame before it: wait in between.")]
		public readonly string[] Steps = Array.Empty<string>();

		// Parsed once, as the rules load.
		public InterfaceStep[] ParsedSteps { get; private set; }

		public override object Create(ActorInitializer init) { return new InterfaceSteps(this); }

		void IRulesetLoaded<ActorInfo>.RulesetLoaded(Ruleset rules, ActorInfo info)
		{
			if (StartTick < 1)
				throw new YamlException("InterfaceSteps: StartTick must be at least 1.");

			ParsedSteps = ParseSteps(Steps);
		}

		public static InterfaceStep[] ParseSteps(string[] steps)
		{
			if (steps.Length == 0)
				throw new YamlException("InterfaceSteps: Steps cannot be empty.");

			return steps.Select(ParseStep).ToArray();
		}

		static InterfaceStep ParseStep(string step)
		{
			var text = step.Trim();
			var parts = text.Split(' ', 2, StringSplitOptions.TrimEntries);
			if (parts.Length != 2)
				throw new YamlException($"InterfaceSteps: step `{step}` needs a kind and what it acts on.");

			var argument = parts[1];
			switch (parts[0])
			{
				case "click":
					return new InterfaceStep(InterfaceStepKind.Click, argument, text);
				case "hidden":
					return new InterfaceStep(InterfaceStepKind.Hidden, argument, text);
				case "disabled":
					return new InterfaceStep(InterfaceStepKind.Disabled, argument, text);
				case "wait":
					if (!Exts.TryParseInt32Invariant(argument, out var milliseconds) || milliseconds < 0)
						throw new YamlException($"InterfaceSteps: step `{step}` must wait a whole number of milliseconds.");

					return new InterfaceStep(InterfaceStepKind.Wait, argument, text, milliseconds);
				case "picture":
					// The name becomes a file's: a separator or a dot could put it outside the captures' folder.
					if (!argument.All(c => char.IsLetterOrDigit(c) || c == '-'))
						throw new YamlException($"InterfaceSteps: step `{step}` may name its picture with letters, digits and hyphens only.");

					return new InterfaceStep(InterfaceStepKind.Picture, argument, text);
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
		readonly string directory;

		public InterfaceSteps(InterfaceStepsInfo info)
		{
			this.info = info;
			directory = Path.Combine(Platform.SupportDir, "Captures", "Interface");
		}

		void ITick.Tick(Actor self)
		{
			// Widgets are opened and closed between ticks, as a player's clicks are.
			if (self.World.WorldTick == info.StartTick && !self.World.IsReplay)
			{
				// Declared in this block, so that the closure that holds it is made on this tick only.
				var world = self.World;
				Game.RunAfterTick(() => Take(world, 0));
			}
		}

		void Take(World world, int index)
		{
			// A player who leaves or restarts the game ends the steps.
			var steps = info.ParsedSteps;
			if (index == steps.Length || !Game.IsCurrentWorld(world))
				return;

			// The world stays current once the game is over, but the engine has closed the menus and opened its own.
			if (world.IsGameOver)
				throw Failed(index, "came after the game ended");

			var step = steps[index];
			if (step.Kind == InterfaceStepKind.Wait)
			{
				Game.RunAfterDelay(step.Milliseconds, () => Take(world, index + 1));
				return;
			}

			// The engine draws no frame while its window is hidden, minimised or covered, nor without a window at all, where
			// the waits would also last far longer than the world's ticks.
			if (Game.Renderer.WindowIsSuspended)
				throw Failed(index, "found the game's window not drawn: run the map in a window that is shown");

			if (step.Kind == InterfaceStepKind.Picture)
			{
				ScreenPictures.Save(Path.Combine(directory, step.Argument + ".png"), () => Take(world, index + 1));
				return;
			}

			// The engine runs delayed actions as synced code, and a player's clicks run unsynced: they change the world
			// only through the orders they issue.
			Sync.RunUnsynced(world, () => Act(index));
			Take(world, index + 1);
		}

		void Act(int index)
		{
			var step = info.ParsedSteps[index];
			switch (step.Kind)
			{
				case InterfaceStepKind.Click:
					var button = ButtonOnScreen(index);
					if (button.IsDisabled())
						throw Failed(index, "found the button greyed out");

					// A dropdown opens as the mouse is pressed, which OnClick doesn't stand for.
					if (button is DropDownButtonWidget)
						throw Failed(index, "found a dropdown, which a step can't open");

					button.OnClick();
					break;
				case InterfaceStepKind.Hidden:
					// An id that names no widget at all, mistyped or renamed, would pass for a hidden one.
					if (Ui.Root.GetOrNull(step.Argument) == null)
						throw Failed(index, "found no widget of that id at all");

					if (FindOnScreen(Ui.Root, step.Argument) != null)
						throw Failed(index, "found the widget on screen");

					break;
				case InterfaceStepKind.Disabled:
					if (!ButtonOnScreen(index).IsDisabled())
						throw Failed(index, "found the button clickable");

					break;
			}
		}

		ButtonWidget ButtonOnScreen(int index)
		{
			if (FindOnScreen(Ui.Root, info.ParsedSteps[index].Argument) is not ButtonWidget button)
				throw Failed(index, "found no button or checkbox of that id on screen");

			return button;
		}

		InvalidOperationException Failed(int index, string what)
		{
			return new InvalidOperationException($"InterfaceSteps: step {index + 1}, `{info.ParsedSteps[index].Text}`, {what}.");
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
	}
}
