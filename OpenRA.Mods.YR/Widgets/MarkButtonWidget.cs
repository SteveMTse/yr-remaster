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
	/// touch HUD's buttons that place a building or cancel its placing (docs/design/ios-layouts.md). A held finger
	/// presses it too.
	/// </summary>
	public class MarkButtonWidget : ButtonWidget
	{
		[Desc("The mark that the button shows.")]
		public ButtonMark Mark = ButtonMark.Check;

		[Desc("The mark's and the border's colour.")]
		public Color MarkColor = Color.White;

		[Desc("The mark's and the border's colour while the button can't be pressed.")]
		public Color DisabledMarkColor = Color.Gray;

		[Desc("The square's colour.")]
		public Color FillColor = Color.FromArgb(176, 0, 0, 0);

		[Desc("The square's colour while the button is pressed.")]
		public Color PressedFillColor = Color.FromArgb(224, 0, 0, 0);

		[Desc("The mark's width, in the UI's units.")]
		public int MarkWidth = 4;

		[Desc("The border's width, in the UI's units.")]
		public int BorderWidth = 2;

		// The check mark's corners, set at each frame.
		readonly float3[] check = new float3[3];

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

		// A held finger comes as a right click away from the map (docs/design/touch-input.md), which a plain button lets
		// through to the map, where it would cancel the placing: here it presses the button, as a slow tap means to.
		public override bool HandleMouseInput(MouseInput mi)
		{
			if (mi.Button != MouseButton.Right)
				return base.HandleMouseInput(mi);

			if (mi.Event == MouseInputEvent.Down)
				Game.Sound.PlayNotification(ModRules, null, "Sounds", IsDisabled() ? ClickDisabledSound : ClickSound, null);
			else if (mi.Event == MouseInputEvent.Up && !IsDisabled())
				OnClick();

			return true;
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
			{
				check[0] = At(0.26f, 0.52f);
				check[1] = At(0.43f, 0.69f);
				check[2] = At(0.75f, 0.33f);
				renderer.DrawLine(check, MarkWidth, color, true);
			}
			else
			{
				renderer.DrawLine(At(0.31f, 0.31f), At(0.69f, 0.69f), MarkWidth, color);
				renderer.DrawLine(At(0.69f, 0.31f), At(0.31f, 0.69f), MarkWidth, color);
			}
		}

		public override Widget Clone() { return new MarkButtonWidget(this); }
	}
}
