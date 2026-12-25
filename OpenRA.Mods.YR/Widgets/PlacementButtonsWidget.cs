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
using System.Collections.Generic;
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Orders;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// Holds the buttons that place a building or cancel its placing, and shows them beside its outline while a placing
	/// by drag, then confirm is on (docs/design/ios-layouts.md, D-293). They are placed at each frame, as the outline is
	/// drawn, so that they keep up with a drag or a pan; the UI's ticks come less often.
	/// </summary>
	public class PlacementButtonsWidget : Widget
	{
		[Desc("The id of the child that cancels the placing.")]
		public string CancelButton = "PLACE_CANCEL";

		[Desc("The id of the child that places the building.")]
		public string ConfirmButton = "PLACE_CONFIRM";

		[Desc("The gap between the two buttons, in the UI's units.")]
		public int Gap = 8;

		[Desc("The space between the buttons and the outline, in the UI's units.")]
		public int Spacing = 8;

		readonly World world;
		readonly WorldRenderer worldRenderer;
		readonly List<int2> outline = new();

		// The widget loader adds a child before it reads the child's id, so the buttons are looked up once they are first
		// placed, by then loaded.
		readonly Lazy<ButtonWidget> cancel;
		readonly Lazy<ButtonWidget> confirm;

		[ObjectCreator.UseCtor]
		public PlacementButtonsWidget(World world, WorldRenderer worldRenderer)
		{
			this.world = world;
			this.worldRenderer = worldRenderer;

			// The buttons show only while a placing is on, and a press anywhere else goes through to what is below.
			IsVisible = () => Placing != null;
			IgnoreMouseOver = true;
			cancel = Exts.Lazy(() => Button(CancelButton, placing => placing.Cancel()));
			confirm = Exts.Lazy(() => Button(ConfirmButton, placing => placing.Confirm()));
		}

		TouchPlaceBuildingOrderGenerator Placing => world.OrderGenerator as TouchPlaceBuildingOrderGenerator;

		ButtonWidget Button(string id, Action<TouchPlaceBuildingOrderGenerator> press)
		{
			var button = Get<ButtonWidget>(id);
			button.OnClick = () =>
			{
				var placing = Placing;
				if (placing != null)
					press(placing);
			};

			return button;
		}

		public override void PrepareRenderables()
		{
			// Called only while shown, so while a placing is on: each frame places the buttons before they are drawn.
			var placing = Placing;
			if (placing == null)
				return;

			// Each cell's top and bottom corners, its highest and lowest points on the screen, raised by the ground's height.
			outline.Clear();
			var map = world.Map;
			var halfHeight = new int2(0, map.Grid.TileSize.Height / 2);
			foreach (var cell in placing.Footprint)
			{
				var centre = worldRenderer.ScreenPxPosition(map.CenterOfCell(cell));
				outline.Add(worldRenderer.Viewport.WorldToViewPx(centre - halfHeight));
				outline.Add(worldRenderer.Viewport.WorldToViewPx(centre + halfHeight));
			}

			var (lowest, highest) = PlacementButtonLayout.Extremes(outline);
			var (cancelBounds, confirmBounds) = PlacementButtonLayout.Place(
				lowest, highest, RenderBounds, confirm.Value.Bounds.Width, Gap, Spacing);

			// The screen's points are the window's, and a widget's bounds are within its parent's.
			var origin = ChildOrigin;
			cancel.Value.Bounds.X = cancelBounds.X - origin.X;
			cancel.Value.Bounds.Y = cancelBounds.Y - origin.Y;
			confirm.Value.Bounds.X = confirmBounds.X - origin.X;
			confirm.Value.Bounds.Y = confirmBounds.Y - origin.Y;
		}
	}
}
