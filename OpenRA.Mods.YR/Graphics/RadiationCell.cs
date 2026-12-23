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

using OpenRA.Graphics;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Graphics
{
	/// <summary>A cell of ground tinted by its radiation, following the slope of its tile.</summary>
	public sealed class RadiationCell : IRenderable, IFinalizedRenderable
	{
		readonly Map map;
		readonly CPos cell;
		readonly Color color;
		float3[] corners;

		public RadiationCell(Map map, CPos cell, Color color, int alpha, int zOffset)
		{
			this.map = map;
			this.cell = cell;
			Pos = map.CenterOfCell(cell);
			this.color = color;
			ZOffset = zOffset;
			Alpha = alpha;
		}

		public int Alpha { get; set; }

		public WPos Pos { get; }
		public int ZOffset { get; }
		public bool IsDecoration => false;

		public IRenderable WithZOffset(int newOffset) { return this; }
		public IRenderable OffsetBy(in WVec vec) { return this; }
		public IRenderable AsDecoration() { return this; }
		public IFinalizedRenderable PrepareRender(WorldRenderer wr) { return this; }

		public void Render(WorldRenderer wr)
		{
			corners ??= Corners(wr);
			Game.Renderer.WorldRgbaColorRenderer.FillRect(corners[0], corners[1], corners[2], corners[3], Color.FromArgb(Alpha, color));
		}

		float3[] Corners(WorldRenderer wr)
		{
			var tile = map.Rules.TerrainInfo.GetTerrainInfo(map.Tiles[cell]);
			var ramp = map.Grid.Ramps[tile.RampType].Corners;
			var lift = new WVec(0, 0, ZOffset);
			var corners = new float3[ramp.Length];
			for (var i = 0; i < ramp.Length; i++)
				corners[i] = wr.Screen3DPxPosition(Pos + ramp[i] + lift);

			return corners;
		}

		public void RenderDebugGeometry(WorldRenderer wr) { }
		public Rectangle ScreenBounds(WorldRenderer wr) { return Rectangle.Empty; }
	}
}
