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
	/// How far a particle of smoke has risen. It rises by its speed on each tick, and then loses a share of that speed.
	/// Both are kept in thousandths of a WDist, so that a slow particle still slows.
	/// </summary>
	public sealed class SmokeMotion
	{
		long height;
		long speed;
		readonly int slowing;

		/// <summary>A particle that has yet to live its first tick.</summary>
		/// <param name="riseSpeed">How far it rises in its first tick: not below zero.</param>
		/// <param name="slowing">The share of its speed that it loses on each tick, in thousandths: from 0 to 1000.</param>
		public SmokeMotion(WDist riseSpeed, int slowing)
		{
			if (riseSpeed.Length < 0)
				throw new ArgumentOutOfRangeException(nameof(riseSpeed), riseSpeed, "Smoke can't sink.");

			if (slowing < 0 || slowing > 1000)
				throw new ArgumentOutOfRangeException(nameof(slowing), slowing, "Smoke loses from none to all of its speed.");

			speed = riseSpeed.Length * 1000L;
			this.slowing = slowing;
		}

		/// <summary>How far it has risen, in whole WDist.</summary>
		public WDist Height => new((int)(height / 1000));

		/// <summary>Lives one tick: rises by the speed, then loses the share of it.</summary>
		public void Tick()
		{
			height += speed;
			speed -= speed * slowing / 1000;
		}
	}
}
