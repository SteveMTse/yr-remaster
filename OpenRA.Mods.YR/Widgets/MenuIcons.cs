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
using System.Collections.Generic;
using OpenRA.Primitives;

namespace OpenRA.Mods.YR.Widgets
{
	public enum MenuIcon { None, Play, Flag, Swords, People, Folder, Replay, Gear, Power, Grid, Command, Back }

	/// <summary>
	/// The main menu's icons, drawn with lines as the game's fonts and art have none of them (docs/design/ios-layouts.md,
	/// "Main menu 2"): each is a few strokes and filled triangles in a box 24 units square, after the designs' icons.
	/// </summary>
	public static class MenuIcons
	{
		const float BoxSize = 24;

		// A stroke, open or closed, or a filled triangle, with the buffer that it is drawn from, so that drawing it each
		// frame makes nothing new. The UI draws on one thread.
		sealed class Shape
		{
			public readonly float2[] Points;
			public readonly float3[] Drawn;
			public readonly bool Closed;
			public readonly bool Filled;

			public Shape(float2[] points, bool closed = false, bool filled = false)
			{
				Points = points;
				Drawn = new float3[points.Length];
				Closed = closed;
				Filled = filled;
			}
		}

		static readonly Dictionary<MenuIcon, Shape[]> Shapes = new()
		{
			{ MenuIcon.None, Array.Empty<Shape>() },
			{ MenuIcon.Play, new[] { Triangle(7, 4.5f, 7, 19.5f, 19, 12) } },
			{
				MenuIcon.Flag, new[]
				{
					Stroke(5, 21, 5, 4),
					Stroke(5, 4, 17, 4, 14.5f, 8, 17, 12, 5, 12)
				}
			},
			{
				MenuIcon.Swords, new[]
				{
					Stroke(4, 4, 15, 15),
					Stroke(12, 18, 18, 12),
					Stroke(20, 4, 9, 15),
					Stroke(6, 12, 12, 18)
				}
			},
			{
				MenuIcon.People, new[]
				{
					Circle(9, 8, 3),
					Stroke(3, 20, 3.5f, 17.5f, 5, 15.6f, 7, 14.4f, 9, 14, 11, 14.4f, 13, 15.6f, 14.5f, 17.5f, 15, 20),
					Circle(17, 8.5f, 2.5f),
					Stroke(16, 14, 18.5f, 14.6f, 20.3f, 16.4f, 21, 19)
				}
			},
			{ MenuIcon.Folder, new[] { Closed(3, 6, 10, 6, 12, 8, 21, 8, 21, 19, 3, 19) } },
			{ MenuIcon.Replay, new[] { Circle(12, 12, 9), Triangle(10, 8.5f, 10, 15.5f, 15.5f, 12) } },
			{
				MenuIcon.Gear, new[]
				{
					Circle(12, 12, 3),
					Stroke(12, 2, 12, 5), Stroke(12, 19, 12, 22), Stroke(2, 12, 5, 12), Stroke(19, 12, 22, 12),
					Stroke(4.9f, 4.9f, 7, 7), Stroke(17, 17, 19.1f, 19.1f), Stroke(4.9f, 19.1f, 7, 17), Stroke(17, 7, 19.1f, 4.9f)
				}
			},
			{ MenuIcon.Power, new[] { Stroke(12, 3, 12, 12), Arc(12, 11.86f, 7, -50, 230) } },
			{
				MenuIcon.Grid, new[]
				{
					Closed(4, 4, 10, 4, 10, 10, 4, 10), Closed(14, 4, 20, 4, 20, 10, 14, 10),
					Closed(4, 14, 10, 14, 10, 20, 4, 20), Closed(14, 14, 20, 14, 20, 20, 14, 20)
				}
			},
			{
				// The command key's sign: a square whose sides run on into a loop at each corner.
				MenuIcon.Command, new[]
				{
					Stroke(9, 6, 9, 18), Stroke(15, 6, 15, 18), Stroke(6, 9, 18, 9), Stroke(6, 15, 18, 15),
					Arc(6, 6, 3, 90, 360), Arc(18, 6, 3, 180, 450), Arc(18, 18, 3, 270, 540), Arc(6, 18, 3, 0, 270)
				}
			},
			{
				// A sheet's way back (D-299): a chevron twice as tall as it is wide, as an iOS app's.
				MenuIcon.Back, new[] { Stroke(15, 5, 8, 12, 15, 19) }
			},
		};

		/// <summary>Draws <paramref name="icon"/> in the square of <paramref name="size"/> at <paramref name="topLeft"/>.</summary>
		public static void Draw(MenuIcon icon, int2 topLeft, int size, Color color, float lineWidth)
		{
			var renderer = Game.Renderer.RgbaColorRenderer;
			var scale = size / BoxSize;
			foreach (var shape in Shapes[icon])
			{
				for (var i = 0; i < shape.Points.Length; i++)
					shape.Drawn[i] = new float3(topLeft.X + shape.Points[i].X * scale, topLeft.Y + shape.Points[i].Y * scale, 0);

				if (shape.Filled)
					renderer.FillRect(shape.Drawn[0], shape.Drawn[1], shape.Drawn[2], shape.Drawn[2], color);
				else if (shape.Closed)
					renderer.DrawPolygon(shape.Drawn, lineWidth, color);
				else
					renderer.DrawLine(shape.Drawn, lineWidth, color, true);
			}
		}

		static float2[] Points(float[] coordinates)
		{
			var points = new float2[coordinates.Length / 2];
			for (var i = 0; i < points.Length; i++)
				points[i] = new float2(coordinates[2 * i], coordinates[2 * i + 1]);

			return points;
		}

		static Shape Stroke(params float[] coordinates) => new(Points(coordinates));

		static Shape Closed(params float[] coordinates) => new(Points(coordinates), closed: true);

		static Shape Triangle(params float[] coordinates) => new(Points(coordinates), filled: true);

		static Shape Circle(float x, float y, float radius) => Arc(x, y, radius, 0, 360);

		// From the angle `from` to `to`, in degrees clockwise from the right, as the screen's Y grows downwards.
		static Shape Arc(float x, float y, float radius, float from, float to)
		{
			const int SegmentsPerCircle = 24;
			var segments = Math.Max(1, (int)Math.Ceiling(SegmentsPerCircle * (to - from) / 360));
			var points = new float2[segments + 1];
			for (var i = 0; i <= segments; i++)
			{
				var angle = (from + (to - from) * i / segments) * MathF.PI / 180;
				points[i] = new float2(x + radius * MathF.Cos(angle), y + radius * MathF.Sin(angle));
			}

			return new Shape(points);
		}
	}
}
