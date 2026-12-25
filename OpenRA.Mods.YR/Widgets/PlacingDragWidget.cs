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

using OpenRA.Graphics;
using OpenRA.Mods.YR.Orders;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// The map's part of placing a building by drag, then confirm (D-293): while a touch placing is on, it takes a left
	/// press that reaches the map and keeps the pointer until the press lets go, handing the press, its moves and its
	/// release to the placing. The map's interaction widget below lets the pointer go after each event of a placing,
	/// so that a press lifted over a build card would end there and leave the placing waiting for its release, and a
	/// mouse's moves, given by the frame, could not be told from another press's. It stands over the map's own widgets
	/// and under the HUD, which still takes its presses first, and takes nothing else: the right button's pans and taps
	/// and the pointer's rests go to the map's widgets, as the command ring's hold needs them to, and the map's widgets
	/// choose the cursor.
	/// </summary>
	public class PlacingDragWidget : Widget
	{
		readonly World world;
		readonly WorldRenderer worldRenderer;

		// The placing that the press held now went down for. Another widget that takes the pointer mid-press leaves it
		// set, unused, until the next press.
		TouchPlaceBuildingOrderGenerator placing;

		[ObjectCreator.UseCtor]
		public PlacingDragWidget(World world, WorldRenderer worldRenderer)
		{
			this.world = world;
			this.worldRenderer = worldRenderer;
			IgnoreMouseOver = true;
		}

		protected PlacingDragWidget(PlacingDragWidget other)
			: base(other)
		{
			world = other.world;
			worldRenderer = other.worldRenderer;
		}

		public override Widget Clone() { return new PlacingDragWidget(this); }

		// A widget's default cursor would hide every order cursor of the map's widgets below, on every layout.
		public override string GetCursor(int2 pos) { return null; }

		public override bool HandleMouseInput(MouseInput mi)
		{
			// A press that comes while one is held means that the held one's release was lost, as a mouse's can be when
			// a window takes it mid-press: the held press ends, and the new one goes where any press would, the HUD first.
			if (HasMouseFocus && mi.Event == MouseInputEvent.Down)
			{
				LetGo(mi);
				return false;
			}

			if (mi.Event == MouseInputEvent.Down && mi.Button == MouseButton.Left)
			{
				if (world.OrderGenerator is not TouchPlaceBuildingOrderGenerator generator || !TakeMouseFocus(mi))
					return false;

				placing = generator;
				placing.Press(CellAt(mi.Location));
				return true;
			}

			if (!HasMouseFocus)
				return false;

			// The placing can end while the press is held, as when the building's production is cancelled.
			if (world.OrderGenerator != placing)
			{
				LetGo(mi);
				return true;
			}

			switch (mi.Event)
			{
				case MouseInputEvent.Move:
					placing.DragTo(CellAt(mi.Location));
					return true;
				case MouseInputEvent.Up when mi.Button == MouseButton.Left:
					placing.Release(CellAt(mi.Location));
					LetGo(mi);
					return true;
				default:
					return false;
			}
		}

		void LetGo(MouseInput mi)
		{
			placing = null;
			YieldMouseFocus(mi);
		}

		CPos CellAt(int2 location)
		{
			return worldRenderer.Viewport.ViewToWorld(location);
		}
	}
}
