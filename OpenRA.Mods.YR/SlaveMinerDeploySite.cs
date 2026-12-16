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
using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// What a slave miner's deployed form would do on a site, as <see cref="SlaveMinerDeploySite"/> judges it.
	/// </summary>
	public enum DeploySiteUse
	{
		/// <summary>Its slaves would find no ore there.</summary>
		None,

		/// <summary>Its slaves would find ore there, but only ore its stock-take would move it up to.</summary>
		GatherOnly,

		/// <summary>Its slaves would find ore there, and it would stay.</summary>
		Stay
	}

	/// <summary>
	/// Judges where a slave miner that carries its slaves may deploy, as docs/design/slave-miner.md describes: by the ore
	/// its deployed form's slaves could reach from there outside its footprint, as <see cref="SlaveMinerStockTaking"/>
	/// decides whether that form would stay there or only gather.
	/// </summary>
	public sealed class SlaveMinerDeploySite
	{
		readonly Map map;
		readonly SlaveMinerOre ore;
		readonly CVec[] footprint;
		readonly WVec centerOffset;
		readonly int slaveScan;
		readonly SlaveMinerStockTaking stockTaking;
		readonly Func<CPos, bool> isBeyondFootprint;

		// The top-left cell of the footprint being judged, which isBeyondFootprint reads, so that judging a cell allocates
		// no delegate.
		CPos topLeft;

		/// <summary>Judges sites for a deployed form with the given building and rules.</summary>
		/// <param name="world">The world the miner is in.</param>
		/// <param name="building">The deployed form's building, or null when it is a unit, which stands on one cell.</param>
		/// <param name="deployed">The deployed form's slave miner rules: its slaves and how it takes stock.</param>
		public SlaveMinerDeploySite(World world, BuildingInfo building, SlaveMinerParentInfo deployed)
		{
			map = world.Map;
			ore = new SlaveMinerOre(world, deployed);
			footprint = building?.OccupiedTiles(CPos.Zero).Select(c => c - CPos.Zero).ToArray() ?? new[] { CVec.Zero };
			centerOffset = building?.CenterOffset(world) ?? WVec.Zero;
			slaveScan = deployed.SlaveScan;
			if (deployed.KickDelay > 0)
				stockTaking = new SlaveMinerStockTaking(deployed.ShortScan, deployed.ScanCorrection);

			isBeyondFootprint = cell => Array.IndexOf(footprint, cell - topLeft) < 0;
		}

		/// <summary>
		/// What the deployed form would do with the top-left cell of its footprint on <paramref name="site"/>.
		/// </summary>
		public DeploySiteUse Judge(CPos site)
		{
			// One search for the ore answers both, as a seek asks both of every cell it passes.
			var distance = NearestOreDistance(site);
			if (SlaveMinerStockTaking.WouldStay(distance, slaveScan, stockTaking))
				return DeploySiteUse.Stay;

			return SlaveMinerStockTaking.WouldGather(distance, slaveScan) ? DeploySiteUse.GatherOnly : DeploySiteUse.None;
		}

		// The cells to the deployed form's nearest ore outside its footprint, measured from its centre as it measures them
		// once there, or null when its slaves would find none.
		int? NearestOreDistance(CPos site)
		{
			topLeft = site;
			var center = map.CellContaining(map.CenterOfCell(site) + centerOffset);
			return ore.TryFindNearest(center, slaveScan, isBeyondFootprint, out _, out var distance) ? distance : null;
		}
	}
}
