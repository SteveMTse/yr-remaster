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
	/// <summary>What a deployed slave miner does next, as <see cref="SlaveMinerSeeking"/> decides it.</summary>
	public enum DeployedMinerStep
	{
		/// <summary>It stays where it is.</summary>
		Stay,

		/// <summary>It calls its slaves in and undeploys to look for ore further off.</summary>
		LeaveForOre,

		/// <summary>It calls its slaves in and undeploys to move up to nearer ore.</summary>
		MoveUp
	}

	/// <summary>
	/// When a slave miner seeks ore, as docs/design/slave-miner.md describes: one tick at a time, in whole ticks and cells,
	/// so that it can be tested without a world. An undeployed miner seeks ore once it has been idle for the kick delay in
	/// a row. A deployed one takes stock once every kick delay: it leaves if its slaves lacked ore over the whole delay,
	/// and otherwise moves up to its nearest ore when that lies within the short scan but farther than the correction.
	/// </summary>
	public sealed class SlaveMinerSeeking
	{
		/// <summary>Throws when <paramref name="kickDelay"/> is below 1 or either distance is negative.</summary>
		public SlaveMinerSeeking(int kickDelay, int shortScan, int correction)
		{
			throw new NotImplementedException();
		}

		/// <summary>A hash of the counts so far, for the trait's sync hash.</summary>
		public int Hash => throw new NotImplementedException();

		/// <summary>
		/// One tick of an undeployed miner. Returns true on the tick it has been idle for the kick delay in a row, and starts
		/// counting again; a tick that isn't idle starts the count again.
		/// </summary>
		public bool TickUndeployed(bool idle)
		{
			throw new NotImplementedException();
		}

		/// <summary>
		/// One tick of a deployed miner, given whether its slaves lack ore now: every slave that is out found none when it
		/// last looked. Returns <see cref="DeployedMinerStep.Stay"/> on every tick but those that take stock, once every
		/// kick delay, which alone call <paramref name="nearestOreDistance"/>: the cells to the miner's nearest ore, or
		/// null when it knows of none. Leaving takes the place of moving up.
		/// </summary>
		public DeployedMinerStep TickDeployed(bool slavesLackOre, Func<int?> nearestOreDistance)
		{
			throw new NotImplementedException();
		}
	}
}
