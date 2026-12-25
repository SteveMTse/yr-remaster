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
	/// menu's map, which its sibling named by <see cref="Window"/> stands over, with rounded corners, draws the window's
	/// border, and darkens the window's lower part, where the preview's text stands.
	/// </summary>
	public class MenuBackdropWidget : Widget
	{
		[Desc("The id of the sibling that the window shows: the menu's preview.")]
		public string Window = "PREVIEW";

		[Desc("The ground's colour.")]
		public Color Color = Color.FromArgb(0x0B, 0x12, 0x20);

		[Desc("The colour of the window's border.")]
		public Color BorderColor = Color.FromArgb(0x33, 0x41, 0x55);

		[Desc("The width of the window's border, in the UI's units.")]
		public int BorderWidth = 1;

		[Desc("The radius of the window's corners, in the UI's units.")]
		public int Radius = 0;

		[Desc("Where the window starts to darken, in hundredths of its height from its top.")]
		public int FadeStart = 40;

		[Desc("The colour that the window's foot darkens to.")]
		public Color FadeColor = Color.FromArgb(242, 0x0B, 0x12, 0x20);

		// The widget loader adds a child before it reads the child's id, so the window is looked up as it is first drawn.
		readonly Lazy<Widget> window;

		// The window's outline: its corners' arcs one after another, clockwise from the top left, worked out anew in
		// place at each frame, so that drawing it makes nothing new.
		float3[] outline;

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
			Radius = other.Radius;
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

			if (Radius <= 0)
			{
				renderer.DrawRect(new float3(hole.Left, hole.Top, 0), new float3(hole.Right, hole.Bottom, 0), BorderWidth, BorderColor);
				return;
			}

			// The ground covers each of the window's corners out to the corner's arc, the fade's too.
			var points = Outline(hole);
			var perCorner = points.Length / 4;
			for (var corner = 0; corner < 4; corner++)
			{
				var tip = new float3(corner == 1 || corner == 2 ? hole.Right : hole.Left, corner >= 2 ? hole.Bottom : hole.Top, 0);
				for (var i = corner * perCorner; i < (corner + 1) * perCorner - 1; i++)
					renderer.FillRect(tip, points[i], points[i + 1], points[i + 1], Color);
			}

			renderer.DrawPolygon(points, BorderWidth, BorderColor);
		}

		float3[] Outline(Rectangle hole)
		{
			var steps = Math.Max(2, Radius / 3);
			outline ??= new float3[4 * (steps + 1)];
			var radius = Math.Min(Radius, Math.Min(hole.Width, hole.Height) / 2);
			for (var corner = 0; corner < 4; corner++)
			{
				var x = corner == 1 || corner == 2 ? hole.Right - radius : hole.Left + radius;
				var y = corner >= 2 ? hole.Bottom - radius : hole.Top + radius;
				for (var i = 0; i <= steps; i++)
				{
					var angle = (180 + 90 * corner + 90f * i / steps) * MathF.PI / 180;
					outline[corner * (steps + 1) + i] = new float3(x + radius * MathF.Cos(angle), y + radius * MathF.Sin(angle), 0);
				}
			}

			return outline;
		}

		public override Widget Clone() { return new MenuBackdropWidget(this); }
	}
}
