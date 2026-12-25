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
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A background of one colour, as a compact screen's sheet (D-299) and the game menu's veil (D-298) are. It fills
	/// its bounds with one quad, where the engine would tile a panel's art across them, and as a background does, it
	/// takes the mouse inside them, so that nothing behind it answers.
	/// </summary>
	public class ColorBackgroundWidget : Widget
	{
		[Desc("The colour that fills the widget, with its alpha.")]
		public readonly Color Color = Color.Black;

		public ColorBackgroundWidget() { }

		protected ColorBackgroundWidget(ColorBackgroundWidget other)
			: base(other)
		{
			Color = other.Color;
		}

		public override void Draw()
		{
			WidgetUtils.FillRectWithColor(RenderBounds, Color);
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			return EventBounds.Contains(mi.Location);
		}

		public override Widget Clone() { return new ColorBackgroundWidget(this); }
	}
}
