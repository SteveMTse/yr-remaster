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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A checkbox whose box keeps its size where a compact screen makes the checkbox a touch target high
	/// (docs/design/ios-layouts.md): the box stands at its left, centred in its height, and its text half a box after it.
	/// Common's checkbox draws a box as high as itself. One no taller than its box draws as common's does.
	/// </summary>
	public class TouchCheckboxWidget : CheckboxWidget
	{
		[Desc("The side of the box, at most the checkbox's height.")]
		public readonly int BoxSize = 24;

		readonly CachedTransform<(string Checkmark, bool Checked), CachedTransform<(bool, bool, bool, bool, bool), Sprite>> checkmarks =
			new(args => WidgetUtils.GetCachedStatefulImage("checkmark-" + args.Checkmark, args.Checked ? "checked" : "unchecked"));

		[ObjectCreator.UseCtor]
		public TouchCheckboxWidget(ModData modData)
			: base(modData) { }

		protected TouchCheckboxWidget(TouchCheckboxWidget other)
			: base(other)
		{
			BoxSize = other.BoxSize;
		}

		/// <summary>Where the box of a checkbox at <paramref name="bounds"/> stands.</summary>
		public static Rectangle Box(Rectangle bounds, int boxSize)
		{
			var side = Math.Min(boxSize, bounds.Height);
			return new Rectangle(bounds.X, bounds.Y + (bounds.Height - side) / 2, side, side);
		}

		public override void Draw()
		{
			var disabled = IsDisabled();
			var hover = Ui.MouseOverWidget == this;
			var box = Box(RenderBounds, BoxSize);
			DrawBackground(Background, box, disabled, Depressed, hover, IsHighlighted());

			var font = Game.Renderer.Fonts[Font];
			var text = GetText();
			var color = disabled ? GetColorDisabled() : GetColor();
			var textPosition = new float2(box.Left + box.Width * 1.5f, RenderOrigin.Y + (Bounds.Height - font.Measure(text).Y - font.TopOffset) / 2);
			if (Contrast)
				font.DrawTextWithContrast(text, textPosition, color, GetContrastColorDark(), GetContrastColorLight(), 2);
			else
				font.DrawText(text, textPosition, color);

			var checkmark = checkmarks
				.Update((GetCheckmark(), IsChecked()))
				.Update((disabled, Depressed, hover, false, IsHighlighted()));
			WidgetUtils.DrawSprite(checkmark, new float2(
				box.Right - (int)((box.Height + checkmark.Size.X) / 2),
				box.Top + (int)((box.Height - checkmark.Size.Y) / 2)));
		}

		public override Widget Clone() { return new TouchCheckboxWidget(this); }
	}
}
