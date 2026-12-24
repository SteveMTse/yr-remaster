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
using OpenRA.Mods.Common.Orders;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// The iPhone's sidebar drawer (docs/design/adaptive-ui.md): shows the sidebar while the drawer is open, and moves
	/// the rail with the menu button and the tab to the sidebar's left edge, or to the screen's when it is closed. The
	/// sidebar doesn't move: its power meter draws its bars where it was laid out. The widgets that the logic's
	/// HideWhileOpen names, which reach under the open drawer, hide while it is open on a compact screen; the tooltip
	/// container that its TooltipContainer names is emptied as it closes.
	/// </summary>
	public sealed class SidebarDrawerLogic : ChromeLogic
	{
		readonly World world;
		readonly SidebarDrawer drawer;
		readonly Widget rail;
		readonly int railClosedX;
		readonly int railOpenX;
		readonly string[] hiddenWhileOpen = Array.Empty<string>();
		readonly string tooltipContainer;
		bool lookedForHidden;

		[ObjectCreator.UseCtor]
		public SidebarDrawerLogic(Widget widget, World world, Dictionary<string, MiniYaml> logicArgs)
		{
			this.world = world;
			if (logicArgs.TryGetValue("HideWhileOpen", out var ids))
				hiddenWhileOpen = FieldLoader.GetValue<string[]>("HideWhileOpen", ids.Value);

			if (logicArgs.TryGetValue("TooltipContainer", out var container))
				tooltipContainer = container.Value;

			drawer = new SidebarDrawer(CompactScreen.IsCompact(Game.Renderer.Resolution.Height));

			var sidebar = widget.Get("SIDEBAR");
			sidebar.IsVisible = () => drawer.IsOpen;

			rail = widget.Get("SIDEBAR_RAIL");
			rail.IsVisible = () => drawer.IsCompact;
			railClosedX = rail.Bounds.X;
			railOpenX = railClosedX - sidebar.Bounds.Width;

			// Its arrow points where the drawer goes.
			var tab = rail.Get<ButtonWidget>("SIDEBAR_TAB");
			tab.GetText = () => drawer.IsOpen ? ">" : "<";
			tab.OnClick = () =>
			{
				var wasOpen = drawer.IsOpen;
				drawer.Toggle();
				FollowDrawer(wasOpen);
			};

			FollowDrawer(drawer.IsOpen);
		}

		public override void Tick()
		{
			// The touch controls are loaded after the player's chrome, before its first tick.
			if (!lookedForHidden)
			{
				HideWhileOpen();
				lookedForHidden = true;
			}

			var wasOpen = drawer.IsOpen;
			drawer.Update(world.OrderGenerator as PlaceBuildingOrderGenerator);
			FollowDrawer(wasOpen);
		}

		void HideWhileOpen()
		{
			foreach (var id in hiddenWhileOpen)
			{
				var hidden = Ui.Root.GetOrNull(id);
				if (hidden == null)
					continue;

				var shows = hidden.IsVisible;
				hidden.IsVisible = () => shows() && !(drawer.IsCompact && drawer.IsOpen);
			}
		}

		void FollowDrawer(bool wasOpen)
		{
			rail.Bounds.X = drawer.IsOpen ? railOpenX : railClosedX;

			// A finger leaves the pointer where it lifted, and the engine looks again for what is under it only when
			// it moves: the tooltip of the icon that started a placement would stay over the map until the next
			// touch. Only a phone has the drawer, so its tooltip goes and none takes its place; the engine's
			// ResetTooltips would raise the tooltip of whatever the map has under that spot.
			if (wasOpen && !drawer.IsOpen && tooltipContainer != null)
				Game.RunAfterTick(RemoveTooltip);
		}

		void RemoveTooltip()
		{
			Ui.Root.GetOrNull<TooltipContainerWidget>(tooltipContainer)?.RemoveTooltip();
		}
	}
}
