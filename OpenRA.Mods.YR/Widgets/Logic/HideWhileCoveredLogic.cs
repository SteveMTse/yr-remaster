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
using System.Linq;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Hides each of the listed widgets beside its widget while one of its listed parts shows over it (D-283). The
	/// observer's widest statistics are wider than a phone's screen, or an unfolded iPhone's, less the radar's column
	/// beside them, and would cover the radar and the view's selector.
	/// </summary>
	public sealed class HideWhileCoveredLogic : ChromeLogic
	{
		readonly Widget[] parts;

		[ObjectCreator.UseCtor]
		public HideWhileCoveredLogic(Widget widget, Dictionary<string, MiniYaml> logicArgs)
		{
			parts = logicArgs["Parts"].Nodes.Select(node => widget.Get(node.Key)).ToArray();

			foreach (var node in logicArgs["Beside"].Nodes)
			{
				var beside = widget.Parent.Get(node.Key);
				var shows = beside.IsVisible;
				beside.IsVisible = () => shows() && !Covered(beside);
			}
		}

		bool Covered(Widget beside)
		{
			var bounds = beside.RenderBounds;
			foreach (var part in parts)
				if (part.IsVisible() && part.RenderBounds.IntersectsWith(bounds))
					return true;

			return false;
		}
	}
}
