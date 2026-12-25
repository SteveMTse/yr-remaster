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
	/// A button of flat colour, lighter under the pointer and darker while pressed: the main menu's preview's buttons
	/// (docs/design/ios-layouts.md, "Main menu 2"). One of the extras' buttons stands for the classic menu's button that
	/// it names (D-295).
	/// </summary>
	public class FlatButtonWidget : ButtonWidget
	{
		public Color FillColor = Color.FromArgb(0xF5, 0x9E, 0x0B);
		public Color HoverColor = Color.FromArgb(0xFB, 0xBF, 0x24);
		public Color PressedColor = Color.FromArgb(0xD9, 0x77, 0x06);
		public Color DisabledColor = Color.FromArgb(0x33, 0x41, 0x55);

		/// <summary>The id of the classic menu's button whose click this button stands for, if any.</summary>
		public string Clicks = null;

		public MenuLayouts Layouts = MenuLayouts.Classic | MenuLayouts.Touch;

		[ObjectCreator.UseCtor]
		public FlatButtonWidget(ModData modData)
			: base(modData)
		{
			VisualHeight = 0;
		}

		protected FlatButtonWidget(FlatButtonWidget other)
			: base(other)
		{
			FillColor = other.FillColor;
			HoverColor = other.HoverColor;
			PressedColor = other.PressedColor;
			DisabledColor = other.DisabledColor;
			Clicks = other.Clicks;
			Layouts = other.Layouts;
		}

		public override void DrawBackground(Rectangle rect, bool disabled, bool pressed, bool hover, bool highlighted)
		{
			var color = disabled ? DisabledColor : pressed ? PressedColor : hover ? HoverColor : FillColor;
			Game.Renderer.RgbaColorRenderer.FillRect(
				new float3(rect.Left, rect.Top, 0), new float3(rect.Right, rect.Bottom, 0), color);
		}

		public override Widget Clone() { return new FlatButtonWidget(this); }
	}
}
