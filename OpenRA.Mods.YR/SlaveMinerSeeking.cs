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
	/// a row, and deploys only where it would stay. A deployed one takes stock once every kick delay: it leaves if its
	/// slaves lacked ore over the whole delay, and otherwise moves up to its nearest ore when that lies within the short
	/// scan but farther than the correction.
	/// </summary>
	public sealed class SlaveMinerSeeking
	{
		readonly int kickDelay;
		readonly int shortScan;
		readonly int correction;

		int idleTicks;
		int lackingTicks;
		int sinceStockTicks;

		/// <summary>Throws when <paramref name="kickDelay"/> is below 1 or either distance is negative.</summary>
		public SlaveMinerSeeking(int kickDelay, int shortScan, int correction)
		{
			if (kickDelay < 1)
				throw new ArgumentOutOfRangeException(nameof(kickDelay), "must be at least one tick");

			if (shortScan < 0)
				throw new ArgumentOutOfRangeException(nameof(shortScan), "must not be negative");

			if (correction < 0)
				throw new ArgumentOutOfRangeException(nameof(correction), "must not be negative");

			this.kickDelay = kickDelay;
			this.shortScan = shortScan;
			this.correction = correction;
		}

		/// <summary>A hash of the counts so far, for the trait's sync hash.</summary>
		public int Hash => (idleTicks * 31 + lackingTicks) * 31 + sinceStockTicks;

		/// <summary>
		/// One tick of an undeployed miner. Returns true on the tick it has been idle for the kick delay in a row, and starts
		/// counting again; a tick that isn't idle starts the count again.
		/// </summary>
		public bool TickUndeployed(bool idle)
		{
			if (!idle)
			{
				idleTicks = 0;
				return false;
			}

			idleTicks++;
			if (idleTicks >= kickDelay)
			{
				idleTicks = 0;
				return true;
			}

			return false;
		}

		/// <summary>
		/// One tick of a deployed miner, given whether its slaves lack ore now: every slave that is out found none when it
		/// last looked. Returns <see cref="DeployedMinerStep.Stay"/> on every tick but those that take stock, once every
		/// kick delay, which alone call <paramref name="nearestOreDistance"/>: the cells to the miner's nearest ore, or
		/// null when it knows of none. Leaving takes the place of moving up.
		/// </summary>
		public DeployedMinerStep TickDeployed(bool slavesLackOre, Func<int?> nearestOreDistance)
		{
			if (!slavesLackOre)
				lackingTicks = 0;
			else if (lackingTicks < kickDelay)
				lackingTicks++;

			sinceStockTicks++;
			if (sinceStockTicks < kickDelay)
				return DeployedMinerStep.Stay;

			sinceStockTicks = 0;

			if (lackingTicks >= kickDelay)
				return DeployedMinerStep.LeaveForOre;

			return MovesUp(nearestOreDistance()) ? DeployedMinerStep.MoveUp : DeployedMinerStep.Stay;
		}

		/// <summary>
		/// Whether a deployed miner moves up to its nearest ore outside its footprint, <paramref name="nearestOreDistance"/>
		/// cells off, or null when it knows of none, as it takes stock: when that ore lies within the short scan but
		/// farther than the correction.
		/// </summary>
		public bool MovesUp(int? nearestOreDistance)
		{
			return nearestOreDistance > correction && nearestOreDistance <= shortScan;
		}

		/// <summary>
		/// Whether a miner deployed where its nearest ore outside its footprint lies <paramref name="nearestOreDistance"/>
		/// cells off would stay, which it does only where its slaves, which search <paramref name="slaveScan"/> cells
		/// around it, find that ore, and where <paramref name="stockTaking"/>, the rules it takes stock by, don't move it
		/// up to it. A null distance, where it has no ore, never stays; a miner that never takes stock passes null rules.
		/// An undeployed miner deploys only where this holds, so that it never deploys where it would leave again.
		/// </summary>
		public static bool WouldStay(int? nearestOreDistance, int slaveScan, SlaveMinerSeeking stockTaking)
		{
			return nearestOreDistance <= slaveScan && (stockTaking == null || !stockTaking.MovesUp(nearestOreDistance));
		}
	}
}
