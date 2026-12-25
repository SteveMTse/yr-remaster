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
using OpenRA.Mods.YR.Widgets.Logic;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A button in a sheet's top bar (D-299). On a compact screen, where a panel is a sheet that fills the screen, it is
	/// its text in amber on the sheet's ground, as an iOS app's bar buttons are, led by a chevron where it is the way
	/// back; on a larger screen it is the button that it was. It stays the panel's own button, so the panel's logic and
	/// its key drive it on either, and it follows the screen as a foldable iPhone opens and closes (D-286).
	/// </summary>
	public class SheetBarButtonWidget : ButtonWidget
	{
		[Desc("Whether a chevron leads the text on a sheet, as it does on the panel's way back.")]
		public bool Chevron = false;

		[Desc("The text's and the chevron's colour on a sheet.")]
		public Color SheetColor = Color.FromArgb(0xFB, 0xBF, 0x24);

		[Desc("Their colour on a sheet while the button is pressed.")]
		public Color SheetPressedColor = Color.FromArgb(0xD9, 0x77, 0x06);

		[Desc("Their colour on a sheet while the button can't be pressed.")]
		public Color SheetDisabledColor = Color.FromArgb(0x94, 0xA3, 0xB8);

		[Desc("How far the chevron's square stands from the button's left edge, which puts its stroke in line with the " +
			"content's left edge 20 points in.")]
		public int ChevronLeft = 12;

		[Desc("The side of the chevron's square; the text follows it.")]
		public int ChevronSize = 22;

		[Desc("The width of the chevron's stroke.")]
		public float ChevronLineWidth = 2.2f;

		[ObjectCreator.UseCtor]
		public SheetBarButtonWidget(ModData modData)
			: base(modData) { }

		protected SheetBarButtonWidget(SheetBarButtonWidget other)
			: base(other)
		{
			Chevron = other.Chevron;
			SheetColor = other.SheetColor;
			SheetPressedColor = other.SheetPressedColor;
			SheetDisabledColor = other.SheetDisabledColor;
			ChevronLeft = other.ChevronLeft;
			ChevronSize = other.ChevronSize;
			ChevronLineWidth = other.ChevronLineWidth;
		}

		public override void Draw()
		{
			if (!CompactScreen.IsCompact(CompactScreen.ScreenHeight()))
			{
				base.Draw();
				return;
			}

			var rb = RenderBounds;
			var font = Game.Renderer.Fonts[Font];
			var text = GetText();
			var color = IsDisabled() ? SheetDisabledColor : Depressed ? SheetPressedColor : SheetColor;
			var textSize = font.Measure(text);
			var textTop = rb.Y + (rb.Height - textSize.Y - font.TopOffset) / 2;

			if (Chevron)
			{
				var chevron = new int2(rb.X + ChevronLeft, rb.Y + (rb.Height - ChevronSize) / 2);
				MenuIcons.Draw(MenuIcon.Back, chevron, ChevronSize, color, ChevronLineWidth);
				font.DrawText(text, new float2(chevron.X + ChevronSize, textTop), color);
			}
			else
				font.DrawText(text, new float2(rb.X + (rb.Width - textSize.X) / 2, textTop), color);
		}

		public override Widget Clone() { return new SheetBarButtonWidget(this); }
	}
}
