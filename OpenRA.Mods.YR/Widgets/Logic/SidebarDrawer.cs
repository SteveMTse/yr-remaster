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

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Whether the iPhone's sidebar drawer is open (docs/design/adaptive-ui.md). On a compact screen it starts closed;
	/// a tap on its tab opens or closes it, and the start of a structure's placement closes it, so that the placement
	/// has the whole map. A screen that isn't compact keeps the sidebar open, as ra2 has it.
	/// </summary>
	public sealed class SidebarDrawer
	{
		bool wasPlacing;

		public SidebarDrawer(bool compact)
		{
			IsCompact = compact;
			IsOpen = !compact;
		}

		/// <summary>Whether the screen is compact, and the drawer can close at all.</summary>
		public bool IsCompact { get; }

		public bool IsOpen { get; private set; }

		/// <summary>A tap on the tab.</summary>
		public void Toggle()
		{
			if (IsCompact)
				IsOpen = !IsOpen;
		}

		/// <summary>
		/// Once a tick: whether the player is placing a structure now. Only a placement's start closes the drawer, so
		/// that the player may open it again while placing, to pick another.
		/// </summary>
		public void Update(bool placingStructure)
		{
			if (IsCompact && placingStructure && !wasPlacing)
				IsOpen = false;

			wasPlacing = placingStructure;
		}
	}
}
