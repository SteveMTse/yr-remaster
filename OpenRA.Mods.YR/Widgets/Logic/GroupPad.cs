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
	/// Whether the closed iPhone Duo's pad of control groups is open (D-300). Where the screen folds the groups behind
	/// the Groups button, a tap on the button opens or closes the pad, and a pick from it or another flyout's opening
	/// closes it. A foldable iPhone's screen folds the groups or not as it closes or opens, and the pad then starts
	/// closed, so the strip of the open screen never comes with a pad that the closed one left open.
	/// </summary>
	public sealed class GroupPad
	{
		public GroupPad(bool foldsGroups)
		{
			FoldsGroups = foldsGroups;
		}

		/// <summary>Whether the screen shows the Groups button and its pad rather than the strip.</summary>
		public bool FoldsGroups { get; private set; }

		public bool IsOpen { get; private set; }

		/// <summary>A tap on the Groups button.</summary>
		public void Toggle()
		{
			if (FoldsGroups)
				IsOpen = !IsOpen;
		}

		/// <summary>A pick from the pad, or the opening of a flyout that opens where the pad does.</summary>
		public void Close()
		{
			IsOpen = false;
		}

		/// <summary>A new layout, whose screen folds the groups or not.</summary>
		public void Relayout(bool foldsGroups)
		{
			if (foldsGroups == FoldsGroups)
				return;

			FoldsGroups = foldsGroups;
			IsOpen = false;
		}
	}
}
