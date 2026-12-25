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
	/// (docs/design/ios-layouts.md, "Main menu 2"), dark with light text as the extras' are unless the chrome gives
	/// other colours, as it gives the preview's amber button. One of the extras' buttons stands for the classic menu's
	/// button that it names (D-295).
	/// </summary>
	public class FlatButtonWidget : ButtonWidget
	{
		[Desc("The button's fill.")]
		public Color FillColor = Color.FromArgb(0x1F, 0x29, 0x37);

		[Desc("The button's fill under the pointer.")]
		public Color HoverColor = Color.FromArgb(0x27, 0x34, 0x49);

		[Desc("The button's fill while it is pressed.")]
		public Color PressedColor = Color.FromArgb(0x11, 0x18, 0x27);

		[Desc("The button's fill while it can't be pressed.")]
		public Color DisabledColor = Color.FromArgb(0x1F, 0x29, 0x37);

		[Desc("The id of the classic menu's button whose click this button stands for, if any.")]
		public string Clicks = null;

		[Desc("The layouts that show the button.")]
		public MenuLayouts Layouts = MenuLayouts.Classic | MenuLayouts.Touch;

		[ObjectCreator.UseCtor]
		public FlatButtonWidget(ModData modData)
			: base(modData)
		{
			VisualHeight = 0;
			Font = "Bold";
			TextColor = Color.FromArgb(0xF8, 0xFA, 0xFC);
			TextColorDisabled = Color.FromArgb(0x94, 0xA3, 0xB8);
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
