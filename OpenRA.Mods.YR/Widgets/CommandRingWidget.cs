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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// What a held finger does (docs/design/touch-input.md): it comes as the context-menu key, which opens a ring of
	/// the command bar's four commands at the spot held on the map, presses a button that places a building or cancels
	/// its placing, and gives a right click anywhere else.
	/// </summary>
	public class CommandRingWidget : Widget
	{
		[Desc("The id of the command bar whose buttons the ring presses.")]
		public string CommandBar = "COMMAND_BAR";

		[Desc("The id of the child that holds the ring's buttons, each with the id of the command bar's button that it presses.")]
		public string Ring = "RING";

		readonly World world;

		Widget ring;
		Widget commandBar;
		bool isOpen;
		int2 heldSpot;
		(int2 Spot, MouseButton Button)? pendingClick;
		string pendingCommand;

		[ObjectCreator.UseCtor]
		public CommandRingWidget(World world)
		{
			this.world = world;
			IgnoreMouseOver = true;
		}

		protected CommandRingWidget(CommandRingWidget other)
			: base(other)
		{
			world = other.world;
			CommandBar = other.CommandBar;
			Ring = other.Ring;
		}

		public override Widget Clone() { return new CommandRingWidget(this); }

		// Drawn only while open, so that the ring needs its buttons wired only from its first opening.
		public override void DrawOuter()
		{
			if (isOpen)
				base.DrawOuter();
		}

		// Asked about the mouse only while the ring is open, and then about any press, so that one away from the
		// ring's buttons closes it. Closed, it takes nothing where its buttons stay: where it last opened, or at
		// first over the strip at the top left.
		public override bool EventBoundsContains(int2 location)
		{
			return isOpen && base.EventBoundsContains(location);
		}

		public override bool HandleKeyPress(KeyInput e)
		{
			if (e.Key != Keycode.MENU)
				return false;

			if (e.Event == KeyInputEvent.Down)
				Hold(Viewport.LastMousePos);

			return true;
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			switch (mi.Event)
			{
				case MouseInputEvent.Down:
					isOpen = false;
					return TakeMouseFocus(mi);
				case MouseInputEvent.Up:
					return HasMouseFocus && YieldMouseFocus(mi);
				case MouseInputEvent.Scroll:
					// A pinch closes the ring and still zooms the map.
					isOpen = false;
					return false;
				default:
					return false;
			}
		}

		// The clicks go through the UI's input as a finger's would, which is safe only outside its dispatch: here.
		public override void Tick()
		{
			if (world.Selection.Actors.Count == 0 || world.OrderGenerator is not UnitOrderGenerator)
				isOpen = false;

			if (pendingClick.HasValue)
			{
				var (spot, button) = pendingClick.Value;
				pendingClick = null;
				ClickAt(spot, button);
			}

			if (pendingCommand != null)
			{
				var command = pendingCommand;
				pendingCommand = null;
				GiveCommand(command);
			}
		}

		void Hold(int2 at)
		{
			if (isOpen)
			{
				isOpen = false;
				return;
			}

			// Over the map a hold is for the selection's commands, and does nothing in another mode, such as
			// placing a building, whose right click would cancel it. On the placing's buttons it presses them, as
			// a slow tap means to: they let the right button through to the map. Elsewhere it is a right click, as
			// on a build icon.
			if (Ui.MouseOverWidget is WorldInteractionControllerWidget or ViewportControllerWidget)
			{
				if (world.Selection.Actors.Count > 0 && world.OrderGenerator is UnitOrderGenerator)
					OpenAt(at);
			}
			else
				pendingClick = (at, Ui.MouseOverWidget is MarkButtonWidget ? MouseButton.Left : MouseButton.Right);
		}

		void OpenAt(int2 at)
		{
			// The loader gives a widget its children after its Initialize, so they are looked up here.
			ring ??= WireRing();
			heldSpot = at;
			var x = Math.Clamp(at.X - RenderOrigin.X - ring.Bounds.Width / 2, 0, Bounds.Width - ring.Bounds.Width);
			var y = Math.Clamp(at.Y - RenderOrigin.Y - ring.Bounds.Height / 2, 0, Bounds.Height - ring.Bounds.Height);
			ring.Bounds.X = x;
			ring.Bounds.Y = y;
			isOpen = true;
		}

		Widget WireRing()
		{
			var buttons = Get(Ring);
			foreach (var child in buttons.Children)
			{
				if (child is not ButtonWidget button)
					continue;

				var command = button.Id;
				button.IsDisabled = () =>
				{
					var commandButton = CommandButton(command);
					return commandButton == null || commandButton.IsDisabled();
				};

				button.OnClick = () =>
				{
					isOpen = false;
					pendingCommand = command;
				};
			}

			return buttons;
		}

		// Puts on the command bar's mode, as a tap on its button does, and clicks at the spot held, which gives the
		// order and ends the mode.
		void GiveCommand(string command)
		{
			var button = CommandButton(command);
			if (button == null || button.IsDisabled())
				return;

			if (!button.IsHighlighted())
				button.OnClick();

			var mode = world.OrderGenerator;
			ClickAt(heldSpot, MouseButton.Left);

			// Guard where there is nothing to guard gives no order and leaves its mode on, which the next tap would use.
			if (world.OrderGenerator == mode)
				world.CancelInputMode();
		}

		ButtonWidget CommandButton(string id)
		{
			commandBar ??= Ui.Root.GetOrNull(CommandBar);
			return commandBar?.GetOrNull<ButtonWidget>(id);
		}

		static void ClickAt(int2 at, MouseButton button)
		{
			var modifiers = Game.GetModifierKeys();
			Ui.HandleInput(new MouseInput(MouseInputEvent.Move, MouseButton.None, at, int2.Zero, modifiers, 0));
			Ui.HandleInput(new MouseInput(MouseInputEvent.Down, button, at, int2.Zero, modifiers, 1));
			Ui.HandleInput(new MouseInput(MouseInputEvent.Up, button, at, int2.Zero, modifiers, 1));
		}
	}
}
