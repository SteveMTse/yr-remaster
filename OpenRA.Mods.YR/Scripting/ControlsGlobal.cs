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

using System.Linq;
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Scripting;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Scripting
{
	// For test maps alone. A script's own orders reach any player's units, past the engine's check of who may give them
	// (ClickOrderProperties). These ask the engine for what the player can select and command. What is selected is known
	// at this machine only, so a script that goes by it would have the machines of a game with several fall apart.
	[ScriptGlobal("Controls")]
	public class ControlsGlobal : ScriptGlobal
	{
		readonly World world;

		public ControlsGlobal(ScriptContext context)
			: base(context)
		{
			world = context.World;
		}

		[Desc("What the player at this machine has selected.")]
		public Actor[] Selected => world.Selection.Actors.ToArray();

		[Desc("The key that the player at this machine has for a hotkey of the mod's, as the hotkeys panel shows it, or an empty",
			"string for one without a key.")]
		public string KeyOf(string hotkey)
		{
			var key = Game.ModData.Hotkeys[hotkey].GetValue();
			return key.IsValid() ? key.DisplayString() : "";
		}

		[Desc("Selects what the player at this machine would by dragging the mouse from one place to another, or by a click",
			"where the two are the same.")]
		public void Drag(WPos from, WPos to)
		{
			var actors = SelectionUtils.SelectActorsInBoxWithDeadzone(world, PixelOf(from), PixelOf(to), Modifiers.None);
			world.Selection.Combine(world, actors, false, from == to);
		}

		[Desc("Selects what the player at this machine does with the key for all units, wherever those are.")]
		public void SelectAll()
		{
			var players = SelectionUtils.GetPlayersToIncludeInSelection(world);
			var actors = SelectionUtils.SelectActorsInWorld(world, null, players).SubsetWithHighestSelectionPriority(Modifiers.None);
			world.Selection.Combine(world, actors, false, false);
		}

		[Desc("Makes what is selected a control group of the player at this machine.")]
		public void MakeGroup(int number)
		{
			world.ControlGroups.CreateControlGroup(number);
		}

		[Desc("Selects a control group of the player at this machine.")]
		public void SelectGroup(int number)
		{
			world.ControlGroups.SelectControlGroup(number);
		}

		[Desc("Gives what is selected the orders of a click of the player at this machine on the middle of a cell. They take the",
			"way of every player's order, so that the units obey a few ticks later.")]
		public void Click(CPos cell)
		{
			var pixel = PixelOf(world.Map.CenterOfCell(cell));
			foreach (var order in world.OrderGenerator.Order(world, cell, pixel, ClickAt(pixel)).ToArray())
				world.IssueOrder(order);
		}

		[Desc("Whether a click of the player at this machine on an actor would send there what is selected, with the mouse",
			"style that has the same button select and order. It would select the actor if not.")]
		public bool WouldSendTo(Actor actor)
		{
			var pixel = PixelOf(actor.CenterPosition);
			return ((UnitOrderGenerator)world.OrderGenerator).InputOverridesSelection(world, pixel, ClickAt(pixel));
		}

		MouseInput ClickAt(int2 pixel)
		{
			var button = Game.Settings.Game.MouseButtonPreference.Action;
			return new MouseInput(
				MouseInputEvent.Up, button, Context.WorldRenderer.Viewport.WorldToViewPx(pixel), int2.Zero, Modifiers.None, 1);
		}

		int2 PixelOf(WPos position)
		{
			return Context.WorldRenderer.ScreenPxPosition(position);
		}
	}
}
