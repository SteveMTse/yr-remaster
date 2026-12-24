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
	/// On a compact screen (D-279), shows the lobby's map only with the lobby's options, which make room for it beside
	/// them, so that the players' rows can take the screen's whole width (docs/design/adaptive-ui.md). It follows
	/// LobbyLogic on the lobby's widget, as the options are what LobbyLogic loads, and it follows the screen as a
	/// foldable iPhone opens and closes (D-286).
	/// </summary>
	public class CompactLobbyMapLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public CompactLobbyMapLogic(Widget widget)
			: this(widget, CompactScreen.ScreenHeight) { }

		public CompactLobbyMapLogic(Widget widget, Func<int> screenHeight)
		{
			var options = widget.Get("LOBBY_OPTIONS_BIN");
			var map = widget.Get("MAP_PREVIEW_ROOT");
			var shows = map.IsVisible;
			map.IsVisible = () => CompactScreen.IsCompact(screenHeight()) ? options.IsVisible() : shows();
		}
	}
}
