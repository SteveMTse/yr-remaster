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
	public enum ButtonMark { Check, Cross }

	/// <summary>
	/// A button that shows a check mark or an X, drawn with lines on a dark square, as the game's font has neither: the
	/// touch HUD's buttons that place a building or cancel its placing (docs/design/ios-layouts.md).
	/// </summary>
	public class MarkButtonWidget : ButtonWidget
	{
		public ButtonMark Mark = ButtonMark.Check;
		public Color MarkColor = Color.White;
		public Color DisabledMarkColor = Color.Gray;
		public Color FillColor = Color.FromArgb(176, 0, 0, 0);
		public Color PressedFillColor = Color.FromArgb(224, 0, 0, 0);

		// The mark's and the border's widths, in the UI's units.
		public int MarkWidth = 4;
		public int BorderWidth = 2;

		[ObjectCreator.UseCtor]
		public MarkButtonWidget(ModData modData)
			: base(modData) { }

		protected MarkButtonWidget(MarkButtonWidget other)
			: base(other)
		{
			Mark = other.Mark;
			MarkColor = other.MarkColor;
			DisabledMarkColor = other.DisabledMarkColor;
			FillColor = other.FillColor;
			PressedFillColor = other.PressedFillColor;
			MarkWidth = other.MarkWidth;
			BorderWidth = other.BorderWidth;
		}

		public override void Draw()
		{
			base.Draw();

			var bounds = RenderBounds;
			var renderer = Game.Renderer.RgbaColorRenderer;
			var color = IsDisabled() ? DisabledMarkColor : MarkColor;
			renderer.FillRect(new float3(bounds.Left, bounds.Top, 0), new float3(bounds.Right, bounds.Bottom, 0),
				Depressed ? PressedFillColor : FillColor);
			renderer.DrawRect(new float3(bounds.Left, bounds.Top, 0), new float3(bounds.Right, bounds.Bottom, 0), BorderWidth, color);

			// The marks' points as shares of the button's size.
			float3 At(float x, float y) => new(bounds.Left + x * bounds.Width, bounds.Top + y * bounds.Height, 0);
			if (Mark == ButtonMark.Check)
				renderer.DrawLine(new[] { At(0.26f, 0.52f), At(0.43f, 0.69f), At(0.75f, 0.33f) }, MarkWidth, color, true);
			else
			{
				renderer.DrawLine(At(0.31f, 0.31f), At(0.69f, 0.69f), MarkWidth, color);
				renderer.DrawLine(At(0.69f, 0.31f), At(0.31f, 0.69f), MarkWidth, color);
			}
		}

		public override Widget Clone() { return new MarkButtonWidget(this); }
	}
}
