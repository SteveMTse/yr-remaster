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

using System.Collections.Generic;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Loads the player's HUD into its widget: ra2's classic HUD, or the touch HUD where the UI is laid out for a touch
	/// screen (Graphics.TouchLayout, D-292; docs/design/ios-layouts.md).
	/// </summary>
	public class LoadPlayerHudLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public LoadPlayerHudLogic(Widget widget, World world, Dictionary<string, MiniYaml> logicArgs)
		{
			var hud = Game.Settings.Graphics.TouchLayout ? "TouchHud" : "ClassicHud";
			Game.LoadWidget(world, logicArgs[hud].Value, widget, new WidgetArgs());
		}
	}
}
