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
using System.Globalization;
using OpenRA.Mods.Common.Widgets;
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// A control group's key (docs/design/touch-input.md), which also takes the right button that a touch screen's hold
	/// gives off the map: the groups' logic makes the selection a group with it. Its label dims while its group holds no
	/// units, and on the closed iPhone Duo's pad it shows how many the group holds (D-300).
	/// </summary>
	public class ControlGroupButtonWidget : ButtonWidget
	{
		[Desc("Whether the key shows how many units its group holds, below its label, where the group holds any.")]
		public readonly bool ShowsCount = false;

		[Desc("The colour of the label while the group holds no units.")]
		public readonly Color TextColorEmpty = Color.FromArgb(0x7C, 0x8B, 0xA1);

		[Desc("The colour of the count of the group's units.")]
		public readonly Color CountColor = Color.FromArgb(0xFB, 0xBF, 0x24);

		[Desc("The font of the count of the group's units.")]
		public readonly string CountFont = "TinyBold";

		public Action OnRightClick = () => { };

		/// <summary>How many units the key's group holds, which the groups' logic counts once a tick.</summary>
		public Func<int> GetUnitCount = () => 0;

		readonly CachedTransform<int, string> countText = new(count => count.ToString(NumberFormatInfo.CurrentInfo));

		[ObjectCreator.UseCtor]
		public ControlGroupButtonWidget(ModData modData)
			: base(modData) { }

		protected ControlGroupButtonWidget(ControlGroupButtonWidget other)
			: base(other)
		{
			ShowsCount = other.ShowsCount;
			TextColorEmpty = other.TextColorEmpty;
			CountColor = other.CountColor;
			CountFont = other.CountFont;
			OnRightClick = other.OnRightClick;
			GetUnitCount = other.GetUnitCount;
		}

		public override bool HandleMouseInput(MouseInput mi)
		{
			if (mi.Button != MouseButton.Right)
				return base.HandleMouseInput(mi);

			if (mi.Event == MouseInputEvent.Down)
				return TakeMouseFocus(mi);

			if (mi.Event != MouseInputEvent.Up || !HasMouseFocus)
				return false;

			// Like a left click, it counts only where it was pressed.
			if (RenderBounds.Contains(mi.Location) && !IsDisabled())
				OnRightClick();

			return YieldMouseFocus(mi);
		}

		public override void Draw()
		{
			var bounds = RenderBounds;
			var hover = Ui.MouseOverWidget == this;
			DrawBackground(bounds, IsDisabled(), Depressed, hover, IsHighlighted());

			var count = GetUnitCount();
			var font = Game.Renderer.Fonts[Font];
			var label = GetText();
			var labelSize = font.Measure(label);
			var labelColor = count > 0 ? TextColor : TextColorEmpty;

			// Alone, the label stands where a button's does; with the count below it, the two stand as one block there.
			if (!ShowsCount || count == 0)
			{
				var labelTop = bounds.Y + (bounds.Height - labelSize.Y - font.TopOffset) / 2;
				font.DrawText(label, Centred(bounds, labelSize, labelTop), labelColor);
				return;
			}

			var smallFont = Game.Renderer.Fonts[CountFont];
			var text = countText.Update(count);
			var textSize = smallFont.Measure(text);
			var top = bounds.Y + (bounds.Height - labelSize.Y - textSize.Y - font.TopOffset) / 2;
			font.DrawText(label, Centred(bounds, labelSize, top), labelColor);
			smallFont.DrawText(text, Centred(bounds, textSize, top + labelSize.Y), CountColor);
		}

		static int2 Centred(Rectangle bounds, int2 size, int top)
		{
			return new int2(bounds.X + (bounds.Width - size.X) / 2, top);
		}

		public override Widget Clone() { return new ControlGroupButtonWidget(this); }
	}
}
