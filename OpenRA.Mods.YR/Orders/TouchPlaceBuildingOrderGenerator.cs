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
	/// drag or tap left it (FootprintDrag), which the map's PlacingDragWidget hands over, and the touch HUD's check mark
	/// places it through the engine's own placing. The buttons and the taps keep the first variant's footprint: yr's
	/// buildings have no variants.
	/// </summary>
	public class TouchPlaceBuildingOrderGenerator : PlaceBuildingOrderGenerator
	{
		readonly BuildingInfo building;

		// From the footprint's top left cell to the cell drawn lowest on the screen, which a tap puts under the finger.
		readonly CVec toLowestCell;
		readonly FootprintDrag drag;

		public TouchPlaceBuildingOrderGenerator(ProductionQueue queue, string name, WorldRenderer worldRenderer)
			: base(queue, name, worldRenderer)
		{
			var world = queue.Actor.World;
			building = world.Map.Rules.Actors[name].TraitInfo<BuildingInfo>();

			var middle = world.Map.CellContaining(worldRenderer.Viewport.CenterPosition);
			var topLeft = middle - new CVec(building.Dimensions.X / 2, building.Dimensions.Y / 2);
			toLowestCell = LowestCell(worldRenderer, building, topLeft) - topLeft;
			drag = new FootprintDrag(topLeft);
		}

		/// <summary>The cells that the footprint stands on.</summary>
		public IEnumerable<CPos> Footprint => building.Tiles(drag.TopLeft);

		protected override CPos TopLeft => drag.TopLeft;

		// The left button's press comes from the map's PlacingDragWidget, which holds it until it lets go. The right
		// button's release cancels the placing, as a two-finger tap is a right click.
		public override IEnumerable<Order> Order(World world, CPos cell, int2 worldPixel, MouseInput mi)
		{
			return mi.Button == MouseButton.Left ? Enumerable.Empty<Order>() : base.Order(world, cell, worldPixel, mi);
		}

		/// <summary>A press went down on the map over <paramref name="cell"/>.</summary>
		public void Press(CPos cell)
		{
			drag.Down(cell);
		}

		/// <summary>The press moved over <paramref name="cell"/>, wherever it is on the screen.</summary>
		public void DragTo(CPos cell)
		{
			drag.Move(cell);
		}

		/// <summary>The press let go over <paramref name="cell"/>: a tap outside the footprint moves it there.</summary>
		public void Release(CPos cell)
		{
			drag.Up(cell, Footprint, toLowestCell);
		}

		/// <summary>
		/// Places the building where the footprint stands, as a click of the left button there would: with the same
		/// legality and refusal, and the same orders to the units in the way. A placement that goes through ends the placing.
		/// </summary>
		public void Confirm()
		{
			// A keyboard's Shift places a single segment of a wall, as the outline shows it while Shift is held.
			var world = Queue.Actor.World;
			var press = new MouseInput(MouseInputEvent.Down, MouseButton.Left, int2.Zero, int2.Zero, Game.GetModifierKeys(), 1);
			var orders = base.Order(world, drag.TopLeft, int2.Zero, press).ToArray();
			orders.PlayVoiceForOrders();
			foreach (var order in orders)
				world.IssueOrder(order);
		}

		/// <summary>Ends the placing, as the right button does.</summary>
		public void Cancel()
		{
			Queue.Actor.World.CancelInputMode();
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
