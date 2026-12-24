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
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Hides its widget on a compact screen (D-279), where a copy of its own shows in its place. It follows the screen
	/// as a foldable iPhone opens and closes (D-286).
	/// </summary>
	public class HideOnCompactScreenLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public HideOnCompactScreenLogic(Widget widget)
			: this(widget, CompactScreen.ScreenHeight) { }

		public HideOnCompactScreenLogic(Widget widget, Func<int> screenHeight)
		{
			widget.IsVisible = () => !CompactScreen.IsCompact(screenHeight());
		}
	}
}
