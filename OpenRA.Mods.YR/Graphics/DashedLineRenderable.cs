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

using System.Collections.Generic;
using OpenRA.Graphics;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Graphics
{
	/// <summary>
	/// A dashed line between two points of the world, with a mark at its end (D-094). It is drawn in the
	/// screen's pixels, as the engine's order lines are, so it is an annotation: the world's pass draws in the
	/// world's pixels.
	/// </summary>
	public sealed class DashedLineRenderable : IRenderable, IFinalizedRenderable
	{
		// Only the main thread renders, so one buffer serves every line.
		static readonly List<(float2 Start, float2 End)> DashBuffer = new();

		readonly WPos to;
		readonly Color color;
		readonly int width;
		readonly int markerWidth;
		readonly int dashLength;

		public DashedLineRenderable(WPos from, WPos to, Color color, int width, int markerWidth, int dashLength)
		{
			Pos = from;
			this.to = to;
			this.color = color;
			this.width = width;
			this.markerWidth = markerWidth;
			this.dashLength = dashLength;
		}

		public WPos Pos { get; }
		public int ZOffset => 0;
		public bool IsDecoration => true;

		public IRenderable WithZOffset(int newOffset) { return this; }

		public IRenderable OffsetBy(in WVec vec)
		{
			return new DashedLineRenderable(Pos + vec, to + vec, color, width, markerWidth, dashLength);
		}

		public IRenderable AsDecoration() { return this; }

		public IFinalizedRenderable PrepareRender(WorldRenderer wr) { return this; }

		public void Render(WorldRenderer wr)
		{
			var a = wr.Viewport.WorldToViewPx(wr.Screen3DPosition(Pos));
			var b = wr.Viewport.WorldToViewPx(wr.Screen3DPosition(to));

			// A line may cross the whole map, and only the dashes on the screen, or reaching onto it, need drawing.
			var screen = wr.Viewport.WorldToViewPx(wr.Viewport.BottomRight);
			var bounds = Rectangle.FromLTRB(-width, -width, screen.X + width, screen.Y + width);
			DashBuffer.Clear();
			Dashes.Along(a, b, dashLength, dashLength, DashBuffer, bounds);

			foreach (var (start, end) in DashBuffer)
				Game.Renderer.RgbaColorRenderer.DrawLine(start, end, width, color);

			TargetLineRenderable.DrawTargetMarker(color, b, markerWidth);
		}

		public void RenderDebugGeometry(WorldRenderer wr) { }
		public Rectangle ScreenBounds(WorldRenderer wr) { return Rectangle.Empty; }
	}
}
