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
	/// How a tractor beam moves the vehicle it lifts in one tick, in whole world units, so that the simulation stays
	/// the same on every machine: up to its lift height, down to the ground, and across towards the beam's firer.
	/// </summary>
	public static class LiftMotion
	{
		/// <summary>
		/// The height after a tick of rising: <paramref name="climbSpeed"/> higher, but no higher than
		/// <paramref name="liftHeight"/>. A vehicle already at or above the lift height keeps its height.
		/// </summary>
		/// <param name="height">The vehicle's height above the ground: at least 0.</param>
		/// <param name="liftHeight">The height it is lifted to: at least 1.</param>
		/// <param name="climbSpeed">How far it rises in a tick: at least 1.</param>
		public static int Rise(int height, int liftHeight, int climbSpeed)
		{
			if (height >= liftHeight)
				return height;

			return Math.Min(height + climbSpeed, liftHeight);
		}

		/// <summary>
		/// The height after a tick of falling: <paramref name="fallSpeed"/> lower, but never below the ground.
		/// </summary>
		/// <param name="height">The vehicle's height above the ground: at least 0.</param>
		/// <param name="fallSpeed">How far it falls in a tick: at least 1.</param>
		public static int Fall(int height, int fallSpeed)
		{
			return Math.Max(height - fallSpeed, 0);
		}

		/// <summary>
		/// How far from its firer a beam draws the vehicle in: to <paramref name="hangDistance"/>, or where that is
		/// closer than the beam can fire, to just outside its minimum range, as a beam that stops firing lets go.
		/// </summary>
		/// <param name="hangDistance">How far from the firer the vehicle hangs: at least 0.</param>
		/// <param name="minRange">The beam's minimum range, or 0 for none.</param>
		public static int HangDistance(int hangDistance, int minRange)
		{
			return minRange > 0 ? Math.Max(hangDistance, minRange + 1) : hangDistance;
		}

		/// <summary>
		/// The step across, towards the firer, in a tick: along <paramref name="toFirer"/>'s direction, at most
		/// <paramref name="dragSpeed"/> long, and no farther than leaves <paramref name="hangDistance"/> between the
		/// two; nothing once they are that close. Only the horizontal part of the offset counts, and the step has no
		/// vertical part. Each part of the step is rounded towards zero, so the step never overshoots, and a diagonal
		/// offset may leave the two a world unit or two farther apart than <paramref name="hangDistance"/>.
		/// </summary>
		/// <param name="toFirer">The offset from the vehicle's centre to the firer's.</param>
		/// <param name="dragSpeed">How far the vehicle is drawn in a tick: at least 0.</param>
		/// <param name="hangDistance">How far from the firer the vehicle stops: at least 0.</param>
		public static WVec Drag(WVec toFirer, int dragSpeed, int hangDistance)
		{
			var distance = toFirer.HorizontalLength;
			var step = Math.Min(dragSpeed, distance - hangDistance);
			if (step <= 0)
				return WVec.Zero;

			return new WVec((int)((long)toFirer.X * step / distance), (int)((long)toFirer.Y * step / distance), 0);
		}
	}
}
