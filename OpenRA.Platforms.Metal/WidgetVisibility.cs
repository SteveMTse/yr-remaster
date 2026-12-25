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

using OpenRA.Widgets;

namespace OpenRA.Platforms.Metal
{
	static class WidgetVisibility
	{
		/// <summary>
		/// Whether the widget shows, which it does only while all of its parents do: the layout hides a container, not
		/// the field inside it.
		/// </summary>
		public static bool Shows(this Widget widget)
		{
			for (var shown = widget; shown != null; shown = shown.Parent)
				if (!shown.IsVisible())
					return false;

			return true;
		}
	}
}
