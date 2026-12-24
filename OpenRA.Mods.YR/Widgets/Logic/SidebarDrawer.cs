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
	/// has the whole map. A screen that isn't compact keeps the sidebar open, as ra2 has it. A foldable iPhone's screen
	/// can turn compact or not as it closes or opens (D-286), and the drawer then starts again as on that screen.
	/// </summary>
	public sealed class SidebarDrawer
	{
		object lastPlacement;

		public SidebarDrawer(bool compact)
		{
			IsCompact = compact;
			IsOpen = !compact;
		}

		/// <summary>Whether the screen is compact, and the drawer can close at all.</summary>
		public bool IsCompact { get; private set; }

		public bool IsOpen { get; private set; }

		/// <summary>A tap on the tab.</summary>
		public void Toggle()
		{
			if (IsCompact)
				IsOpen = !IsOpen;
		}

		/// <summary>
		/// Once a tick: whether the screen is compact, and the structure's placement under way, which only its
		/// identity tells from another, or null. Only a placement's start closes the drawer, so that the player may
		/// open it again while placing, to pick another structure: whose placement, a new one, closes it again.
		/// </summary>
		public void Update(bool compact, object placement)
		{
			if (compact != IsCompact)
			{
				IsCompact = compact;
				IsOpen = !compact;
			}

			if (IsCompact && placement != null && placement != lastPlacement)
				IsOpen = false;

			lastPlacement = placement;
		}
	}
}
