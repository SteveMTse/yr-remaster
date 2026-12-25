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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Mods.YR.Orders;
using OpenRA.Network;
using OpenRA.Orders;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>The touch HUD's production palette, whose finished buildings are placed by drag, then confirm (D-293).</summary>
	public class TouchProductionPaletteWidget : ProductionPaletteWidget
	{
		readonly WorldRenderer worldRenderer;

		[ObjectCreator.UseCtor]
		public TouchProductionPaletteWidget(ModData modData, OrderManager orderManager, World world, WorldRenderer worldRenderer)
			: base(modData, orderManager, world, worldRenderer)
		{
			this.worldRenderer = worldRenderer;
		}

		protected override IOrderGenerator CreatePlaceBuildingOrderGenerator(ProductionQueue queue, string actor)
		{
			return new TouchPlaceBuildingOrderGenerator(queue, actor, worldRenderer);
		}
	}
}
