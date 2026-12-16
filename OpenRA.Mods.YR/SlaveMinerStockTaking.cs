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
	/// The distances by which a deployed slave miner moves up to its ore as it takes stock, as docs/design/slave-miner.md
	/// describes, and from them whether a miner would gather or stay where it stood: fixed by its rules, so that a site
	/// can be judged before any miner deploys on it.
	/// </summary>
	public sealed class SlaveMinerStockTaking
	{
		readonly int shortScan;
		readonly int correction;

		/// <summary>Throws when either distance is negative.</summary>
		public SlaveMinerStockTaking(int shortScan, int correction)
		{
			if (shortScan < 0)
				throw new ArgumentOutOfRangeException(nameof(shortScan), "must not be negative");

			if (correction < 0)
				throw new ArgumentOutOfRangeException(nameof(correction), "must not be negative");

			this.shortScan = shortScan;
			this.correction = correction;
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
		/// The rules a deployed form takes stock by, from its <paramref name="shortScan"/> and <paramref name="correction"/>,
		/// or null for one that never moves up: a form that its seek brought down where it would move up at once to its
		/// nearest ore outside its footprint, <paramref name="nearestOreDistance"/> cells off, as the seek does only where no
		/// site would let it stay. Moving up could only bring it down where it would only gather again, or where it stood.
		/// Any other form keeps its move-up rules, and <paramref name="nearestOreDistance"/> isn't called for it.
		/// </summary>
		public static SlaveMinerStockTaking ForDeployedForm(int shortScan, int correction, bool broughtDownBySeek,
			Func<int?> nearestOreDistance)
		{
			var rules = new SlaveMinerStockTaking(shortScan, correction);
			return broughtDownBySeek && rules.MovesUp(nearestOreDistance()) ? null : rules;
		}

		/// <summary>
		/// Whether the slaves of a miner deployed where its nearest ore outside its footprint lies
		/// <paramref name="nearestOreDistance"/> cells off would find that ore, searching <paramref name="slaveScan"/> cells
		/// around it. A null distance, where it has no ore, never gathers.
		/// </summary>
		public static bool WouldGather(int? nearestOreDistance, int slaveScan)
		{
			return nearestOreDistance <= slaveScan;
		}

		/// <summary>
		/// Whether a miner deployed where its nearest ore outside its footprint lies <paramref name="nearestOreDistance"/>
		/// cells off would stay: where its slaves would find that ore and <paramref name="stockTaking"/>, the rules it
		/// takes stock by, don't move it up to it. A miner that never takes stock passes null rules.
		/// </summary>
		public static bool WouldStay(int? nearestOreDistance, int slaveScan, SlaveMinerStockTaking stockTaking)
		{
			return WouldGather(nearestOreDistance, slaveScan) && (stockTaking == null || !stockTaking.MovesUp(nearestOreDistance));
		}
	}
}
