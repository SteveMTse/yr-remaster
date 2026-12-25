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
using System.Linq;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Orders
{
	/// <summary>
	/// Places a building by drag, then confirm (docs/design/ios-layouts.md, D-293): the footprint stays where a finger's
	/// drag or tap left it, and the touch HUD's check mark places it through the engine's own placing. A finger's drag
	/// moves it by as many cells as the finger moves, wherever the finger went down, and a tap outside it puts its lowest
	/// cell on the screen where the finger touched. The buttons and the taps keep the first variant's footprint: yr's
	/// buildings have no variants.
	/// </summary>
	public class TouchPlaceBuildingOrderGenerator : PlaceBuildingOrderGenerator
	{
		readonly World world;
		readonly BuildingInfo building;

		// From the footprint's top left cell to the cell drawn lowest on the screen, which a tap puts under the finger.
		readonly CVec toLowestCell;

		CPos topLeft;

		// The cell where the finger that moves the footprint went down and the footprint's cell then, while it is down.
		CPos? pressCell;
		CPos topLeftAtPress;
		bool dragged;

		public TouchPlaceBuildingOrderGenerator(ProductionQueue queue, string name, WorldRenderer worldRenderer)
			: base(queue, name, worldRenderer)
		{
			world = queue.Actor.World;
			building = world.Map.Rules.Actors[name].TraitInfo<BuildingInfo>();

			var middle = world.Map.CellContaining(worldRenderer.Viewport.CenterPosition);
			topLeft = middle - new CVec(building.Dimensions.X / 2, building.Dimensions.Y / 2);
			toLowestCell = LowestCell(worldRenderer, building, topLeft) - topLeft;
		}

		/// <summary>The cells that the footprint stands on.</summary>
		public IEnumerable<CPos> Footprint => building.Tiles(topLeft);

		protected override CPos TopLeft => topLeft;

		public override IEnumerable<Order> Order(World world, CPos cell, int2 worldPixel, MouseInput mi)
		{
			// The right button's release cancels the placing, as a two-finger tap is a right click.
			if (mi.Button != MouseButton.Left)
				return base.Order(world, cell, worldPixel, mi);

			switch (mi.Event)
			{
				case MouseInputEvent.Down:
					pressCell = cell;
					topLeftAtPress = topLeft;
					dragged = false;
					break;

				// A press that another widget took, and a release that it took, leave no finger here to follow.
				case MouseInputEvent.Move when pressCell.HasValue:
					topLeft = topLeftAtPress + (cell - pressCell.Value);
					dragged |= cell != pressCell.Value;
					break;

				case MouseInputEvent.Up when pressCell.HasValue:
					if (!dragged && !Footprint.Contains(cell))
						topLeft = cell - toLowestCell;

					pressCell = null;
					break;
			}

			return Enumerable.Empty<Order>();
		}

		/// <summary>
		/// Places the building where the footprint stands, as a click of the left button there would: with the same
		/// legality and refusal, and the same orders to the units in the way. A placement that goes through ends the placing.
		/// </summary>
		public void Confirm()
		{
			// A keyboard's Shift places a single segment of a wall, as the outline shows it while Shift is held.
			var press = new MouseInput(MouseInputEvent.Down, MouseButton.Left, int2.Zero, int2.Zero, Game.GetModifierKeys(), 1);
			var orders = base.Order(world, topLeft, int2.Zero, press).ToArray();
			orders.PlayVoiceForOrders();
			foreach (var order in orders)
				world.IssueOrder(order);
		}

		/// <summary>Ends the placing, as the right button does.</summary>
		public void Cancel()
		{
			world.CancelInputMode();
		}

		// The footprint's cell drawn lowest on the flat ground, the middle one where a row of them is: the building's picture
		// rises above it, so the finger that put it there hides none of the building.
		static CPos LowestCell(WorldRenderer worldRenderer, BuildingInfo building, CPos topLeft)
		{
			var map = worldRenderer.World.Map;
			int2 ScreenPosition(CPos cell)
			{
				var centre = map.CenterOfCell(cell);
				return worldRenderer.ScreenPxPosition(new WPos(centre.X, centre.Y, 0));
			}

			var cells = building.Tiles(topLeft).Select(c => (Cell: c, Position: ScreenPosition(c))).ToList();
			var bottom = cells.Max(c => c.Position.Y);
			var lowest = cells.Where(c => c.Position.Y == bottom).OrderBy(c => c.Position.X).ToList();
			return lowest[lowest.Count / 2].Cell;
		}
	}
}
