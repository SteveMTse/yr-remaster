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
using OpenRA.Primitives;
using OpenRA.Widgets;

namespace OpenRA.Mods.YR.Widgets
{
	/// <summary>
	/// The main menu's dark ground (docs/design/ios-layouts.md, "Main menu 2"): it fills its bounds but a window onto the
	/// menu's map, which its sibling named by <see cref="Window"/> stands over, draws the window's border, and darkens
	/// the window's lower part, where the preview's text stands.
	/// </summary>
	public class MenuBackdropWidget : Widget
	{
		public string Window = "PREVIEW";
		public Color Color = Color.FromArgb(0x0B, 0x12, 0x20);
		public Color BorderColor = Color.FromArgb(0x33, 0x41, 0x55);
		public int BorderWidth = 1;

		/// <summary>Where the window starts to darken, in hundredths of its height from its top.</summary>
		public int FadeStart = 40;

		/// <summary>The colour that the window's foot darkens to.</summary>
		public Color FadeColor = Color.FromArgb(242, 0x0B, 0x12, 0x20);

		// The widget loader adds a child before it reads the child's id, so the window is looked up as it is first drawn.
		readonly Lazy<Widget> window;

		public MenuBackdropWidget()
		{
			window = Exts.Lazy(() => Parent.Get(Window));
		}

		protected MenuBackdropWidget(MenuBackdropWidget other)
			: base(other)
		{
			Window = other.Window;
			Color = other.Color;
			BorderColor = other.BorderColor;
			BorderWidth = other.BorderWidth;
			FadeStart = other.FadeStart;
			FadeColor = other.FadeColor;
			window = Exts.Lazy(() => Parent.Get(Window));
		}

		public override void Draw()
		{
			var renderer = Game.Renderer.RgbaColorRenderer;
			var all = RenderBounds;
			var hole = window.Value.RenderBounds;
			void Fill(int left, int top, int right, int bottom)
			{
				if (right > left && bottom > top)
					renderer.FillRect(new float3(left, top, 0), new float3(right, bottom, 0), Color);
			}

			Fill(all.Left, all.Top, all.Right, hole.Top);
			Fill(all.Left, hole.Top, hole.Left, hole.Bottom);
			Fill(hole.Right, hole.Top, all.Right, hole.Bottom);
			Fill(all.Left, hole.Bottom, all.Right, all.Bottom);

			var fadeTop = hole.Top + hole.Height * FadeStart / 100;
			var clear = Color.FromArgb(0, FadeColor);
			renderer.FillRect(new float3(hole.Left, fadeTop, 0), new float3(hole.Right, fadeTop, 0),
				new float3(hole.Right, hole.Bottom, 0), new float3(hole.Left, hole.Bottom, 0), clear, clear, FadeColor, FadeColor);

			renderer.DrawRect(new float3(hole.Left, hole.Top, 0), new float3(hole.Right, hole.Bottom, 0), BorderWidth, BorderColor);
		}

		public override Widget Clone() { return new MenuBackdropWidget(this); }
	}
}
