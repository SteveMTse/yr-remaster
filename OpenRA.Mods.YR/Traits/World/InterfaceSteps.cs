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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Traits;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Traits
{
	public enum InterfaceStepKind { Click, Hidden, Disabled, Wait, Picture, Tap, Hold, Pan, TapCell, OrderCell, DragCell, CursorCell, Key }

	public readonly struct InterfaceStep
	{
		public readonly InterfaceStepKind Kind;

		// The widget's id, the picture's name, or the cursor that a cell's step requires.
		public readonly string Argument;
		public readonly int Milliseconds;

		// A tap's point in its widget, null for the widget's centre; or the map cell that a tap, a drag or a cursor's
		// check is at.
		public readonly int2? Point;

		// The map cell that a drag ends at, or how far a pan moves from its widget's centre.
		public readonly int2? To;

		// The key that a key's step presses, and the modifiers that it holds meanwhile.
		public readonly Keycode Key;
		public readonly Modifiers Modifiers;

		// The step as the map writes it, which the error of a step that can't be taken names.
		public readonly string Text;

		public InterfaceStep(InterfaceStepKind kind, string argument, string text, int milliseconds = 0,
			int2? point = null, int2? to = null, Keycode key = Keycode.UNKNOWN, Modifiers modifiers = Modifiers.None)
		{
			Kind = kind;
			Argument = argument;
			Text = text;
			Milliseconds = milliseconds;
			Point = point;
			To = to;
			Key = key;
			Modifiers = modifiers;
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
			"until the file appears. A picture right after a click shows the frame before it: wait in between.",
			"These press as a finger does, through the interface's input, so whatever is on top at the point takes them:",
			"\"tap <widget id> [<x> <y>]\" taps a widget on screen at a point from its top left corner, its centre where none",
			"is given, and \"hold <widget id> [<x> <y>]\" holds a finger there, which comes as the context-menu key;",
			"\"pan <widget id> <x> <y>\" moves two fingers from a widget's centre by x and y points, either of them below 0,",
			"which comes as a drag of the right button; \"tap-cell <x> <y>\" taps the map at a cell's centre,",
			"\"order-cell <x> <y>\" clicks there with the button that gives orders in the mouse style the settings have, and",
			"\"drag-cell <x> <y> <x> <y>\" drags one finger from a cell's centre to another's. A drag's and a pan's moves",
			"carry no deltas, as a mouse's need not chain with where they are. \"cursor-cell <x> <y> <cursor>\" requires the",
			"cursor that a mouse over a cell's centre shows, named as the mod's cursors are, such as select. A cell must be",
			"on the screen.",
			"\"key <key>\" presses a key and lets it go, as a keyboard does, named as the engine's Keycode names it, such as UP",
			"or RETURN, and \"key <modifier>+<key>\" holds modifiers meanwhile, named as the engine's Modifiers names them,",
			"such as Meta+COMMA: the widget that holds the keyboard takes it, or else whatever is on top that answers it.")]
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
				case "tap":
				case "hold":
					var kind = parts[0] == "tap" ? InterfaceStepKind.Tap : InterfaceStepKind.Hold;
					var tap = argument.Split(' ', StringSplitOptions.RemoveEmptyEntries);
					if (tap.Length == 1)
						return new InterfaceStep(kind, tap[0], text);

					if (tap.Length != 3)
						throw new YamlException($"InterfaceSteps: step `{step}` names a widget, and a point in it if two numbers follow.");

					return new InterfaceStep(kind, tap[0], text, point: Point(step, tap[1], tap[2]));
				case "pan":
					var pan = argument.Split(' ', StringSplitOptions.RemoveEmptyEntries);
					if (pan.Length != 3)
						throw new YamlException($"InterfaceSteps: step `{step}` names a widget and how far to move, in two numbers.");

					return new InterfaceStep(InterfaceStepKind.Pan, pan[0], text, to: Offset(step, pan[1], pan[2]));
				case "tap-cell":
					var cell = Numbers(step, argument, 2);
					return new InterfaceStep(InterfaceStepKind.TapCell, argument, text, point: Point(step, cell[0], cell[1]));
				case "order-cell":
					var orderAt = Numbers(step, argument, 2);
					return new InterfaceStep(InterfaceStepKind.OrderCell, argument, text, point: Point(step, orderAt[0], orderAt[1]));
				case "drag-cell":
					var cells = Numbers(step, argument, 4);
					return new InterfaceStep(InterfaceStepKind.DragCell, argument, text,
						point: Point(step, cells[0], cells[1]), to: Point(step, cells[2], cells[3]));
				case "cursor-cell":
					var cursorAt = argument.Split(' ', StringSplitOptions.RemoveEmptyEntries);
					if (cursorAt.Length != 3)
						throw new YamlException($"InterfaceSteps: step `{step}` names a cell, in two numbers, and a cursor.");

					return new InterfaceStep(InterfaceStepKind.CursorCell, cursorAt[2], text, point: Point(step, cursorAt[0], cursorAt[1]));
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
				case "key":
					var key = ParseKey(step, argument, out var modifiers);
					return new InterfaceStep(InterfaceStepKind.Key, argument, text, key: key, modifiers: modifiers);
				case "picture":
					// The name becomes a file's: a separator or a dot could put it outside the captures' folder.
					if (!argument.All(c => char.IsLetterOrDigit(c) || c == '-'))
						throw new YamlException($"InterfaceSteps: step `{step}` may name its picture with letters, digits and hyphens only.");

					return new InterfaceStep(InterfaceStepKind.Picture, argument, text);
				default:
					throw new YamlException(
						$"InterfaceSteps: step `{step}` is none of click, hidden, disabled, wait, picture, tap, hold, pan, tap-cell, " +
						"order-cell, drag-cell, cursor-cell and key.");
			}
		}

		// A key, after the modifiers that are held with it, joined by plus signs. Each is named as the engine names it:
		// Keycode would also read a number, as the key's code, and both enums a list of names, which nobody reading the
		// map could tell apart from a name.
		static Keycode ParseKey(string step, string argument, out Modifiers modifiers)
		{
			var names = argument.Split('+');
			modifiers = Modifiers.None;
			for (var i = 0; i < names.Length - 1; i++)
			{
				if (!IsName(names[i]) || !Enum.TryParse<Modifiers>(names[i], out var modifier) || !Enum.IsDefined(modifier) ||
						modifier == Modifiers.None || modifiers.HasModifier(modifier))
					throw new YamlException(
						$"InterfaceSteps: step `{step}` must name each modifier once as the engine's Modifiers does, such as Meta or Shift.");

				modifiers |= modifier;
			}

			if (!IsName(names[^1]) || !Enum.TryParse<Keycode>(names[^1], out var key) || !Enum.IsDefined(key))
				throw new YamlException($"InterfaceSteps: step `{step}` must name a key as the engine's Keycode does, such as UP or RETURN.");

			return key;
		}

		static bool IsName(string name)
		{
			return name.Length > 0 && char.IsLetter(name[0]) && name.All(c => char.IsLetterOrDigit(c) || c == '_');
		}

		static string[] Numbers(string step, string argument, int count)
		{
			var numbers = argument.Split(' ', StringSplitOptions.RemoveEmptyEntries);
			if (numbers.Length != count)
				throw new YamlException($"InterfaceSteps: step `{step}` needs {count} numbers.");

			return numbers;
		}

		// Points within a widget and cells of a map both start at 0.
		static int2 Point(string step, string x, string y)
		{
			if (!Exts.TryParseInt32Invariant(x, out var px) || !Exts.TryParseInt32Invariant(y, out var py) || px < 0 || py < 0)
				throw new YamlException($"InterfaceSteps: step `{step}` needs whole numbers of 0 or more.");

			return new int2(px, py);
		}

		// A pan moves either way, but somewhere: one that stays where it went down would be a two-finger tap.
		static int2 Offset(string step, string x, string y)
		{
			if (!Exts.TryParseInt32Invariant(x, out var dx) || !Exts.TryParseInt32Invariant(y, out var dy) || (dx == 0 && dy == 0))
				throw new YamlException($"InterfaceSteps: step `{step}` needs whole numbers, not both 0.");

			return new int2(dx, dy);
		}
	}

	// A drawn run checks what a player sees and clicks, which a map's script can't reach: it runs inside the world, whose
	// ticks stop while a menu pauses the game, and has no access to the interface.
	public class InterfaceSteps : ITick, IWorldLoaded
	{
		// The moves that a step's drag gives between its two cells, as a finger's does at each frame.
		const int DragMoves = 8;

		readonly InterfaceStepsInfo info;
		readonly string directory;
		WorldRenderer worldRenderer;

		public InterfaceSteps(InterfaceStepsInfo info)
		{
			this.info = info;
			directory = Path.Combine(Platform.SupportDir, "Captures", "Interface");
		}

		void IWorldLoaded.WorldLoaded(World w, WorldRenderer wr)
		{
			worldRenderer = wr;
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
				case InterfaceStepKind.Tap:
					Tap(PointInWidget(index));
					break;
				case InterfaceStepKind.Hold:
					Hold(PointInWidget(index));
					break;
				case InterfaceStepKind.Pan:
					var from = PointInWidget(index);
					Drag(from, from + step.To.Value, MouseButton.Right);
					break;
				case InterfaceStepKind.TapCell:
					Tap(CellOnScreen(index, step.Point.Value));
					break;
				case InterfaceStepKind.OrderCell:
					Click(CellOnScreen(index, step.Point.Value), Game.Settings.Game.MouseButtonPreference.Action);
					break;
				case InterfaceStepKind.DragCell:
					Drag(CellOnScreen(index, step.Point.Value), CellOnScreen(index, step.To.Value), MouseButton.Left);
					break;
				case InterfaceStepKind.CursorCell:
					// As the game picks the cursor at each frame: from the widget on top at the point that answers one.
					var cursor = Ui.Root.GetCursorOuter(CellOnScreen(index, step.Point.Value)) ?? "default";
					if (cursor != step.Argument)
						throw Failed(index, $"found the cursor {cursor}");

					break;
				case InterfaceStepKind.Key:
					Press(step.Key, step.Modifiers);
					break;
			}
		}

		int2 PointInWidget(int index)
		{
			var step = info.ParsedSteps[index];
			var widget = FindOnScreen(Ui.Root, step.Argument) ?? throw Failed(index, "found no widget of that id on screen");
			var bounds = widget.RenderBounds;
			var point = bounds.Location + (step.Point ?? new int2(bounds.Width / 2, bounds.Height / 2));
			if (!bounds.Contains(point))
				throw Failed(index, $"found the point outside the widget, which is {bounds.Width} by {bounds.Height}");

			return point;
		}

		int2 CellOnScreen(int index, int2 cell)
		{
			var centre = worldRenderer.ScreenPxPosition(worldRenderer.World.Map.CenterOfCell(new CPos(cell.X, cell.Y)));
			var point = worldRenderer.Viewport.WorldToViewPx(centre);
			if (!new Rectangle(int2.Zero, Game.Renderer.Resolution).Contains(point))
				throw Failed(index, $"found the cell {cell.X} {cell.Y} off the screen");

			return point;
		}

		// As the touch screen's recognizer gives a tap: the pointer moves to it, then the left button goes down and up.
		static void Tap(int2 point)
		{
			Click(point, MouseButton.Left);
		}

		// A desktop gives orders with the right button in the modern mouse style and the left in the classic, which a map's
		// order step must not depend on.
		static void Click(int2 point, MouseButton button)
		{
			Ui.HandleInput(new MouseInput(MouseInputEvent.Move, MouseButton.None, point, int2.Zero, Modifiers.None, 0));
			Ui.HandleInput(new MouseInput(MouseInputEvent.Down, button, point, int2.Zero, Modifiers.None, 1));
			Ui.HandleInput(new MouseInput(MouseInputEvent.Up, button, point, int2.Zero, Modifiers.None, 1));
		}

		// As it gives a hold (docs/design/touch-input.md): the pointer moves to it, then the context-menu key goes down and
		// up, and the finger gives nothing more.
		static void Hold(int2 point)
		{
			Ui.HandleInput(new MouseInput(MouseInputEvent.Move, MouseButton.None, point, int2.Zero, Modifiers.None, 0));
			Press(Keycode.MENU, Modifiers.None);
		}

		// As it gives a drag of one finger, with the left button, or of two, with the right one at their midpoint: the
		// button goes down where the fingers did, moves held, and goes up where they lift. The moves carry no deltas: a
		// mouse's, given by the frame, need not chain with where they are, so whatever a drag moves must go by that.
		static void Drag(int2 from, int2 to, MouseButton button)
		{
			Ui.HandleInput(new MouseInput(MouseInputEvent.Move, MouseButton.None, from, int2.Zero, Modifiers.None, 0));
			Ui.HandleInput(new MouseInput(MouseInputEvent.Down, button, from, int2.Zero, Modifiers.None, 1));
			for (var move = 1; move <= DragMoves; move++)
			{
				var point = from + (to - from) * move / DragMoves;
				Ui.HandleInput(new MouseInput(MouseInputEvent.Move, button, point, int2.Zero, Modifiers.None, 0));
			}

			Ui.HandleInput(new MouseInput(MouseInputEvent.Up, button, to, int2.Zero, Modifiers.None, 1));
		}

		// As the keyboard gives a key's press, with the modifiers held: down, then up.
		static void Press(Keycode key, Modifiers modifiers)
		{
			Ui.HandleKeyPress(new KeyInput { Event = KeyInputEvent.Down, Key = key, Modifiers = modifiers });
			Ui.HandleKeyPress(new KeyInput { Event = KeyInputEvent.Up, Key = key, Modifiers = modifiers });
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
