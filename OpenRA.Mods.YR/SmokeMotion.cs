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
		/// <summary>A particle that has yet to live its first tick.</summary>
		/// <param name="riseSpeed">How far it rises in its first tick: not below zero.</param>
		/// <param name="slowing">The share of its speed that it loses on each tick, in thousandths: from 0 to 1000.</param>
		public SmokeMotion(WDist riseSpeed, int slowing)
		{
			throw new NotImplementedException();
		}

		/// <summary>How far it has risen, in whole WDist.</summary>
		public WDist Height => throw new NotImplementedException();

		/// <summary>Lives one tick: rises by the speed, then loses the share of it.</summary>
		public void Tick()
		{
			throw new NotImplementedException();
		}
	}
}
