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
	/// The edges of an iOS screen that the Dynamic Island, a camera's housing, the rounded corners and the home
	/// indicator cover, as UIKit's insets give them, in whole points. The world is drawn under them, and the UI is laid
	/// out inside them (D-285).
	/// </summary>
	readonly struct SafeAreaInsets : IEquatable<SafeAreaInsets>
	{
		public readonly int Top;
		public readonly int Left;
		public readonly int Bottom;
		public readonly int Right;

		/// <summary>Each inset rounded up to whole points, so that nothing of the UI is laid out under what covers the
		/// screen.</summary>
		public SafeAreaInsets(float top, float left, float bottom, float right)
		{
			Top = WholePoints(top);
			Left = WholePoints(left);
			Bottom = WholePoints(bottom);
			Right = WholePoints(right);
		}

		/// <summary>
		/// The safe area of a window of size <paramref name="window"/>, in units of which there are
		/// <paramref name="unitsPerPoint"/> to a point: the window less the insets in those units, never less than one
		/// unit wide or high, and inside the window whatever the insets, unless the window itself is empty.
		/// </summary>
		public Rectangle Of(Size window, float unitsPerPoint)
		{
			var left = Math.Min(Units(Left, unitsPerPoint), Math.Max(window.Width - 1, 0));
			var top = Math.Min(Units(Top, unitsPerPoint), Math.Max(window.Height - 1, 0));
			var width = window.Width - left - Units(Right, unitsPerPoint);
			var height = window.Height - top - Units(Bottom, unitsPerPoint);
			return new Rectangle(left, top, Math.Max(width, 1), Math.Max(height, 1));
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
