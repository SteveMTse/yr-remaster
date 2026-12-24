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
using System.Linq;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Keeps a tooltip container hidden on a touch screen while it holds one of the listed tooltips (D-288). The
	/// engine raises a tooltip for what lies under the pointer, which a finger leaves where it lifted: the world's
	/// tooltip would name what lies under every tap's spot, over the map, until the next touch elsewhere.
	/// </summary>
	public sealed class HideTooltipsOnTouchScreenLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public HideTooltipsOnTouchScreenLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
			: this(widget, logicArgs, OperatingSystem.IsIOS()) { }

		public HideTooltipsOnTouchScreenLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs, bool touchScreen)
		{
			var hidden = logicArgs["Tooltips"].Nodes.Select(node => node.Key).ToHashSet();
			if (!touchScreen)
				return;

			// The container loads its tooltip as it first shows, so it holds the tooltip once it would show.
			var shows = widget.IsVisible;
			widget.IsVisible = () => shows() && !(widget.Children.Count > 0 && hidden.Contains(widget.Children[0].Id));
		}
	}
}
