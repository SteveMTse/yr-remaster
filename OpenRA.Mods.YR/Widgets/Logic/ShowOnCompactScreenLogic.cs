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
	/// Shows its widget on a compact screen only (D-279): the iPhone's own copy of a part of the chrome, whose art or
	/// arrangement bounds alone can't change. It follows the screen as a foldable iPhone opens and closes (D-286).
	/// </summary>
	public class ShowOnCompactScreenLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public ShowOnCompactScreenLogic(Widget widget)
			: this(widget, CompactScreen.ScreenHeight) { }

		public ShowOnCompactScreenLogic(Widget widget, Func<int> screenHeight)
		{
			widget.IsVisible = () => CompactScreen.IsCompact(screenHeight());
		}
	}
}
