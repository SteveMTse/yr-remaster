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
	/// An exponential slider whose thumb keeps its size where a compact screen makes the slider a touch target high
	/// (docs/design/ios-layouts.md). A press anywhere on it moves the thumb there, as on common's slider, which draws a
	/// thumb as high as itself in a drawing whose thumb's place is its own. One no taller than its thumb draws as
	/// common's does.
	/// </summary>
	public class TouchSliderWidget : ExponentialSliderWidget
	{
		[Desc("The side of the thumb, at most the slider's height.")]
		public readonly int ThumbSize = 24;

		public TouchSliderWidget() { }

		public TouchSliderWidget(TouchSliderWidget other)
			: base(other)
		{
			ThumbSize = other.ThumbSize;
		}

		/// <summary>Where the thumb of a slider at <paramref name="bounds"/> stands, its middle <paramref name="middle"/>
		/// from the slider's left.</summary>
		public static Rectangle ThumbAt(Rectangle bounds, int middle, int thumbSize)
		{
			var side = Math.Min(thumbSize, bounds.Height);
			return new Rectangle((int)(bounds.X + middle - side / 2f), bounds.Y + (bounds.Height - side) / 2, side, side);
		}

		public override void Draw()
		{
			if (!IsVisible())
				return;

			UpdateValue(GetValue());

			var rb = RenderBounds;
			var thumb = ThumbAt(rb, PxFromValue(Value), ThumbSize);
			var trackWidth = rb.Width - rb.Height;
			var trackOrigin = rb.X + rb.Height / 2;
			var trackRect = new Rectangle(trackOrigin - 1, rb.Y + (rb.Height - TrackHeight) / 2, trackWidth + 2, TrackHeight);

			var tick = ChromeProvider.GetImage("slider", "tick");
			for (var i = 0; i < Ticks; i++)
			{
				var tickPos = new float2(
					trackOrigin + i * (trackRect.Width - (int)tick.Size.X) / (Ticks - 1) - tick.Size.X / 2,
					trackRect.Bottom);

				WidgetUtils.DrawSprite(tick, tickPos);
			}

			WidgetUtils.DrawPanel(Track, trackRect);

			// The slider holds the mouse's focus while its thumb is being dragged.
			var hover = Ui.MouseOverWidget == this && thumb.Contains(Viewport.LastMousePos);
			ButtonWidget.DrawBackground(Thumb, thumb, IsDisabled(), HasMouseFocus, hover, false);
		}

		public override Widget Clone() { return new TouchSliderWidget(this); }
	}
}
