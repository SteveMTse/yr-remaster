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
	public enum MenuIcon
	{
		None, Play, Flag, Swords, People, Folder, Replay, Gear, Power, Grid, Command, Back,
		Building, Defence, Infantry, Vehicle, Aircraft, Ship, Sell, Repair, Deploy, Stop, Guard, AttackMove, ForceMove,
		ForceAttack, Scatter, QueueOrders, AttackAnything, Defend, ReturnFire, HoldFire, Cash, Bolt, ChevronDown, ChevronUp
	}

	/// <summary>
	/// The main menu's icons and the touch HUD's, drawn with lines as the game's fonts and art have none of them
	/// (docs/design/ios-layouts.md, "Main menu 2" and "The touch HUD's flat buttons"): each is a few strokes and filled
	/// triangles in a box 24 units square, after the designs' icons.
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

		// Selling and the credits share the sign of money.
		static readonly Shape[] Money =
		{
			Arc(12, 8.5f, 3.5f, 90, 330), Arc(12, 15.5f, 3.5f, 270, 510), Stroke(12, 3, 12, 21)
		};

		// The swords of the main menu's skirmish and of the stance that attacks anything.
		// Each sword's blade, its guard and its grip; guards that met would close a diamond under the blades.
		static readonly Shape[] CrossedSwords =
		{
			Stroke(4, 4, 15, 15), Stroke(13, 17, 17, 13), Stroke(15, 15, 19.5f, 19.5f),
			Stroke(20, 4, 9, 15), Stroke(7, 13, 11, 17), Stroke(9, 15, 4.5f, 19.5f)
		};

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
			{ MenuIcon.Swords, CrossedSwords },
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

			// The touch HUD's (D-301): its production tabs, its orders, its commands and stances, and its counters.
			{
				MenuIcon.Building, new[] { Closed(4, 11, 12, 4.5f, 20, 11, 20, 20, 4, 20), Stroke(10, 20, 10, 15, 14, 15, 14, 20) }
			},
			{
				// A wall with battlements.
				MenuIcon.Defence, new[]
				{
					Closed(
						4, 20, 4, 8, 7.5f, 8, 7.5f, 11, 10.25f, 11, 10.25f, 8, 13.75f, 8, 13.75f, 11, 16.5f, 11, 16.5f, 8, 20, 8,
						20, 20),
					Stroke(10, 20, 10, 16, 14, 16, 14, 20)
				}
			},
			{
				MenuIcon.Infantry, new[]
				{
					Circle(12, 6, 2.5f), Stroke(12, 9.5f, 12, 15), Stroke(7.5f, 12.5f, 16.5f, 12.5f),
					Stroke(8.5f, 21, 12, 15, 15.5f, 21)
				}
			},
			{
				// A tank on its tracks, which round its ends and show three wheels, rather than a hull that would read as
				// the ship's.
				MenuIcon.Vehicle, new[]
				{
					Closed(5.5f, 14.5f, 18.5f, 14.5f, 21, 17.25f, 18.5f, 20, 5.5f, 20, 3, 17.25f),
					Circle(7.5f, 17.25f, 0.75f), Circle(12, 17.25f, 0.75f), Circle(16.5f, 17.25f, 0.75f),
					Closed(7, 14.5f, 8.5f, 10.5f, 14, 10.5f, 15.5f, 14.5f), Stroke(14.5f, 12, 21, 10)
				}
			},
			{
				MenuIcon.Aircraft, new[]
				{
					Stroke(12, 3, 12, 21), Stroke(3.5f, 13.5f, 12, 9.5f, 20.5f, 13.5f), Stroke(8.5f, 20.5f, 12, 18.5f, 15.5f, 20.5f)
				}
			},
			{
				MenuIcon.Ship, new[]
				{
					Closed(3, 14, 21, 14, 18, 19, 6, 19), Closed(9, 14, 9, 10, 15, 10, 15, 14), Stroke(12, 10, 12, 4.5f)
				}
			},
			{ MenuIcon.Sell, Money },
			{
				// A wrench, its jaw open at the top right.
				MenuIcon.Repair, new[] { Stroke(4.5f, 19.5f, 12.3f, 11.7f), Arc(15.5f, 8.5f, 4.5f, 355, 635) }
			},
			{
				// An arrow down onto the ground.
				MenuIcon.Deploy, new[]
				{
					Stroke(12, 3.5f, 12, 14.5f), Stroke(7.5f, 10, 12, 14.5f, 16.5f, 10), Stroke(4, 15, 4, 20, 20, 20, 20, 15)
				}
			},
			{
				MenuIcon.Stop, new[]
				{
					Closed(9, 3.5f, 15, 3.5f, 20.5f, 9, 20.5f, 15, 15, 20.5f, 9, 20.5f, 3.5f, 15, 3.5f, 9), Stroke(8, 12, 16, 12)
				}
			},
			{
				// An eye that watches.
				MenuIcon.Guard, new[] { Closed(2.5f, 12, 6, 8, 12, 6, 18, 8, 21.5f, 12, 18, 16, 12, 18, 6, 16), Circle(12, 12, 3) }
			},
			{
				// An arrow that ends at a target.
				MenuIcon.AttackMove, new[]
				{
					Stroke(3, 12, 11.5f, 12), Stroke(8.5f, 8.5f, 12, 12, 8.5f, 15.5f), Circle(17, 12, 4.5f)
				}
			},
			{
				// An arrow that starts from a bar.
				MenuIcon.ForceMove, new[]
				{
					Stroke(4.5f, 6.5f, 4.5f, 17.5f), Stroke(8, 12, 20, 12), Stroke(15.5f, 7.5f, 20, 12, 15.5f, 16.5f)
				}
			},
			{
				// A target's cross hairs.
				MenuIcon.ForceAttack, new[]
				{
					Circle(12, 12, 6.5f), Stroke(12, 2.5f, 12, 7.5f), Stroke(12, 16.5f, 12, 21.5f), Stroke(2.5f, 12, 7.5f, 12),
					Stroke(16.5f, 12, 21.5f, 12)
				}
			},
			{
				// Four arrows out to the corners.
				MenuIcon.Scatter, new[]
				{
					Stroke(9.5f, 9.5f, 4.5f, 4.5f), Stroke(14.5f, 9.5f, 19.5f, 4.5f), Stroke(14.5f, 14.5f, 19.5f, 19.5f),
					Stroke(9.5f, 14.5f, 4.5f, 19.5f), Stroke(4.5f, 9, 4.5f, 4.5f, 9, 4.5f), Stroke(15, 4.5f, 19.5f, 4.5f, 19.5f, 9),
					Stroke(19.5f, 15, 19.5f, 19.5f, 15, 19.5f), Stroke(9, 19.5f, 4.5f, 19.5f, 4.5f, 15)
				}
			},
			{
				// A route through three waypoints.
				MenuIcon.QueueOrders, new[]
				{
					Circle(5.5f, 18, 2), Circle(12, 7, 2), Circle(18.5f, 15, 2), Stroke(6.5f, 16.3f, 11, 8.7f),
					Stroke(13.3f, 8.6f, 17.2f, 13.4f)
				}
			},
			{ MenuIcon.AttackAnything, CrossedSwords },
			{ MenuIcon.Defend, new[] { Closed(12, 3, 19, 6, 19, 12, 17.2f, 16.4f, 12, 21, 6.8f, 16.4f, 5, 12, 5, 6) } },
			{
				// An arrow that turns back.
				MenuIcon.ReturnFire, new[] { Stroke(19.5f, 19, 19.5f, 14, 17.5f, 10.5f, 14, 9, 5, 9), Stroke(9, 5, 5, 9, 9, 13) }
			},
			{ MenuIcon.HoldFire, new[] { Circle(12, 12, 8), Stroke(6.3f, 17.7f, 17.7f, 6.3f) } },
			{ MenuIcon.Cash, Money },
			{ MenuIcon.Bolt, new[] { Closed(13.5f, 2.5f, 5.5f, 13.5f, 11.5f, 13.5f, 10, 21.5f, 18.5f, 10, 12.5f, 10) } },
			{ MenuIcon.ChevronDown, new[] { Stroke(6, 9, 12, 15, 18, 9) } },
			{ MenuIcon.ChevronUp, new[] { Stroke(6, 15, 12, 9, 18, 15) } },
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
