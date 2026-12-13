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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The arc a launched missile flies from its launcher to its target: the engine's quadratic arc
	/// (<see cref="WPos.LerpQuadratic"/>) and its slope, for flights longer than that method can take. Its 64-bit
	/// arithmetic holds while the distance between the ends and the arc's total are below 2^21 world units, longer than
	/// any map.
	/// </summary>
	public static class BallisticArc
	{
		// WAngle.ArcTan multiplies its y by 1024 in 32 bits, and its x must fit an int. Shrinking both parts of the
		// slope below this keeps their ratio, which is all the angle depends on, far finer than one step of a WAngle.
		const int MaxArcTanPart = int.MaxValue / 1024;

		/// <summary>
		/// The point at <paramref name="travelled"/> of <paramref name="total"/> along the arc from
		/// <paramref name="source"/> to <paramref name="target"/> launched at <paramref name="launchPitch"/>: the point
		/// <see cref="WPos.LerpQuadratic"/> gives, without its 32-bit overflow when <paramref name="total"/> is above
		/// about 1,400.
		/// </summary>
		public static WPos Position(WPos source, WPos target, WAngle launchPitch, int travelled, int total)
		{
			CheckArguments(launchPitch, travelled, total);

			var d = target - source;
			var x = source.X + (long)d.X * travelled / total;
			var y = source.Y + (long)d.Y * travelled / total;
			var z = (decimal)(source.Z + (long)d.Z * travelled / total);

			// The engine's quadratic offset, in decimal as the engine computes it, but with a divisor that can't overflow.
			if (launchPitch.Angle != 0)
				z += (decimal)d.Length * launchPitch.Tan() * travelled * (total - travelled) / (1024m * total * total);

			return new WPos((int)x, (int)y, (int)Math.Clamp(z, int.MinValue, int.MaxValue));
		}

		/// <summary>
		/// The arc's pitch at <paramref name="travelled"/> of <paramref name="total"/>: its slope there, positive while
		/// it climbs. At the start it is <paramref name="launchPitch"/>, where the two ends are level.
		/// </summary>
		public static WAngle Pitch(WPos source, WPos target, WAngle launchPitch, int travelled, int total)
		{
			CheckArguments(launchPitch, travelled, total);

			// The arc's height is z0 + dz * t / T + L * tan * t * (T - t) / (1024 * T * T) after t of the T units of
			// its horizontal length H, so its slope is its climb, dz * 1024 * T + L * tan * (T - 2 * t), over its
			// run, H * 1024 * T, both scaled by 1024 * T * T.
			var d = target - source;
			var climb = (long)d.Z * 1024 * total + (long)d.Length * launchPitch.Tan() * (total - 2L * travelled);
			var run = (long)d.HorizontalLength * 1024 * total;
			while (Math.Abs(climb) > MaxArcTanPart || run > MaxArcTanPart)
			{
				climb /= 2;
				run /= 2;
			}

			return WAngle.ArcTan((int)climb, (int)run);
		}

		static void CheckArguments(WAngle launchPitch, int travelled, int total)
		{
			if (total <= 0)
				throw new ArgumentOutOfRangeException(nameof(total), total, "An arc must have a length.");

			if (travelled < 0 || travelled > total)
				throw new ArgumentOutOfRangeException(nameof(travelled), travelled, "A point must be on the arc.");

			// The tangent of a vertical pitch is the engine's stand-in for infinity, which no arc can bend by.
			if (launchPitch.Angle == 256 || launchPitch.Angle == 768)
				throw new ArgumentOutOfRangeException(nameof(launchPitch), launchPitch, "An arc can't start vertical.");
		}
	}
}
