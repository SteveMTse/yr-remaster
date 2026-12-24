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

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Shows its widget on a compact screen only (D-279): the iPhone's own copy of a part of the chrome, whose art or
	/// arrangement bounds alone can't change.
	/// </summary>
	public class ShowOnCompactScreenLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public ShowOnCompactScreenLogic(Widget widget)
			: this(widget, Game.Renderer.Resolution.Height) { }

		public ShowOnCompactScreenLogic(Widget widget, int windowHeight)
		{
			var compact = CompactScreen.IsCompact(windowHeight);
			widget.IsVisible = () => compact;
		}
	}

	/// <summary>Hides its widget on a compact screen (D-279), where a copy of its own shows in its place.</summary>
	public class HideOnCompactScreenLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public HideOnCompactScreenLogic(Widget widget)
			: this(widget, Game.Renderer.Resolution.Height) { }

		public HideOnCompactScreenLogic(Widget widget, int windowHeight)
		{
			var compact = CompactScreen.IsCompact(windowHeight);
			widget.IsVisible = () => !compact;
		}
	}
}
