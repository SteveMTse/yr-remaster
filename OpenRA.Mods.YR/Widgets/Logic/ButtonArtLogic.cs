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

using OpenRA.Mods.Common.Widgets;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets.Logic
{
	/// <summary>
	/// Makes its button the art of the button it stands in: ra2's art repeats rather than stretches, so a button larger
	/// than its art, as a touch target of 44 points is, shows the art at its own size inside (docs/design/ios-layouts.md).
	/// The art shows the outer button's state and gives it its presses.
	/// </summary>
	public class ButtonArtLogic : ChromeLogic
	{
		[ObjectCreator.UseCtor]
		public ButtonArtLogic(Widget widget)
		{
			var art = (ButtonWidget)widget;
			var button = (ButtonWidget)widget.Parent;
			art.IsDisabled = () => button.IsDisabled();
			art.IsHighlighted = () => button.IsHighlighted();
			art.OnMouseUp = mi => button.OnMouseUp(mi);
			art.OnClick = () => button.OnClick();
		}
	}
}
