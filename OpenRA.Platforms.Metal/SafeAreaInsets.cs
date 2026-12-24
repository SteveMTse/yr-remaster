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

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The edges of an iOS screen that the Dynamic Island, the rounded corners and the home indicator cover, as
	/// UIKit's insets give them, in whole points. The game is drawn inside them, and the window counts from their
	/// corner (D-278).
	/// </summary>
	readonly struct SafeAreaInsets : IEquatable<SafeAreaInsets>
	{
		public readonly int Top;
		public readonly int Left;
		public readonly int Bottom;
		public readonly int Right;

		/// <summary>Each inset rounded up to whole points, so that nothing is drawn under what covers the
		/// screen.</summary>
		public SafeAreaInsets(float top, float left, float bottom, float right)
		{
			Top = WholePoints(top);
			Left = WholePoints(left);
			Bottom = WholePoints(bottom);
			Right = WholePoints(right);
		}

		public bool IsNone => Top == 0 && Left == 0 && Bottom == 0 && Right == 0;

		/// <summary>
		/// A size of the whole window, in units of which there are <paramref name="unitsPerPoint"/> to a point,
		/// less the insets in those units; never less than one unit, whatever the insets.
		/// </summary>
		public Size Inside(Size window, float unitsPerPoint)
		{
			var width = window.Width - Units(Left, unitsPerPoint) - Units(Right, unitsPerPoint);
			var height = window.Height - Units(Top, unitsPerPoint) - Units(Bottom, unitsPerPoint);
			return new Size(Math.Max(width, 1), Math.Max(height, 1));
		}

		/// <summary>Each inset in units of which there are <paramref name="unitsPerPoint"/> to a point, as
		/// <see cref="Inside"/> takes it away: left, top, right, bottom.</summary>
		public (int Left, int Top, int Right, int Bottom) InUnits(float unitsPerPoint)
		{
			return (Units(Left, unitsPerPoint), Units(Top, unitsPerPoint), Units(Right, unitsPerPoint),
				Units(Bottom, unitsPerPoint));
		}

		/// <summary>
		/// A point of the whole window counted from the safe area's corner instead, and kept inside the safe area of
		/// size <paramref name="inside"/>: a finger that lands on a black band acts at the safe area's edge.
		/// </summary>
		public float2 FromWindow(float2 point, float unitsPerPoint, Size inside)
		{
			var x = point.X - Units(Left, unitsPerPoint);
			var y = point.Y - Units(Top, unitsPerPoint);
			return new float2(Math.Clamp(x, 0, inside.Width - 1), Math.Clamp(y, 0, inside.Height - 1));
		}

		/// <summary>As <see cref="FromWindow(float2, float, Size)"/>, for the whole units of the mouse's
		/// positions.</summary>
		public int2 FromWindow(int2 point, float unitsPerPoint, Size inside)
		{
			var x = point.X - Units(Left, unitsPerPoint);
			var y = point.Y - Units(Top, unitsPerPoint);
			return new int2(Math.Clamp(x, 0, inside.Width - 1), Math.Clamp(y, 0, inside.Height - 1));
		}

		/// <summary>A point of the safe area, in its units, as a point of the whole window in points.</summary>
		public float2 ToWindowPoints(float2 point, float unitsPerPoint)
		{
			return new float2(point.X / unitsPerPoint + Left, point.Y / unitsPerPoint + Top);
		}

		// A negative inset, or one that isn't a number, is none.
		static int WholePoints(float inset) => inset > 0 ? (int)MathF.Ceiling(inset) : 0;

		static int Units(int points, float unitsPerPoint) => (int)MathF.Round(points * unitsPerPoint);

		public bool Equals(SafeAreaInsets other) =>
			Top == other.Top && Left == other.Left && Bottom == other.Bottom && Right == other.Right;

		public override bool Equals(object obj) => obj is SafeAreaInsets other && Equals(other);

		public override int GetHashCode() => HashCode.Combine(Top, Left, Bottom, Right);

		public static bool operator ==(SafeAreaInsets a, SafeAreaInsets b) => a.Equals(b);

		public static bool operator !=(SafeAreaInsets a, SafeAreaInsets b) => !a.Equals(b);

		public override string ToString() => $"top {Top}, left {Left}, bottom {Bottom}, right {Right}";
	}
}
