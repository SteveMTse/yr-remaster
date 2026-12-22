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
	/// Where a spark is, from where it started. It moves by its speed on each tick, after which gravity takes from its
	/// upward speed.
	/// </summary>
	public sealed class SparkMotion
	{
		readonly int gravity;

		/// <summary>A spark that has yet to live its first tick.</summary>
		/// <param name="speed">How far it moves in its first tick.</param>
		/// <param name="gravity">The upward speed that it loses on each tick: not below zero.</param>
		public SparkMotion(WVec speed, WDist gravity)
		{
			if (gravity.Length < 0)
				throw new ArgumentOutOfRangeException(nameof(gravity), gravity, "Gravity pulls a spark down, not up.");

			Speed = speed;
			this.gravity = gravity.Length;
		}

		/// <summary>How far it is from where it started.</summary>
		public WVec Offset { get; private set; }

		/// <summary>How far it moves in its next tick.</summary>
		public WVec Speed { get; private set; }

		/// <summary>Lives one tick: moves by the speed, then loses the gravity from its upward speed.</summary>
		public void Tick()
		{
			Offset += Speed;
			Speed = new WVec(Speed.X, Speed.Y, Speed.Z - gravity);
		}

		/// <summary>
		/// A speed on an isometric map, from one along each of its cell axes and one upwards. A cell is 1024 along either
		/// axis, and a step of a cell along either adds 724 to both world coordinates (Map.CenterOfCell); each coordinate
		/// is rounded towards zero, so that opposite speeds stay opposite.
		/// </summary>
		public static WVec FromCellAxes(int alongX, int alongY, int up)
		{
			// Long, as the products of a large speed would not fit an int; the quotients do.
			return new WVec((int)((alongX - (long)alongY) * 724 / 1024), (int)((alongX + (long)alongY) * 724 / 1024), up);
		}
	}
}
