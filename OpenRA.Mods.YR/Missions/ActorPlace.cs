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

using System.Linq;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Where an actor stands for the engine's shroud, which shows the actor to a player who has explored that much of the
	/// map: the cells of its footprint, or its centre.
	/// </summary>
	public sealed class ActorPlace
	{
		readonly Actor self;
		readonly Map map;
		readonly Mobile mobile;
		readonly bool sharesCell;

		// A building that freezes under the fog the engine finds by every cell of its footprint, even those that it
		// doesn't take up, as those of a service depot that units drive onto. They never change.
		readonly PPos[] footprint;

		// How the engine finds the rest: by the cells that it takes up, or by its centre.
		readonly VisibilityType foundBy;

		public ActorPlace(Actor self)
		{
			this.self = self;
			map = self.World.Map;
			mobile = self.TraitOrDefault<Mobile>();
			sharesCell = mobile != null && mobile.Info.LocomotorInfo.SharesCell;
			foundBy = self.Info.TraitInfoOrDefault<HiddenUnderShroudInfo>()?.Type ?? VisibilityType.Footprint;
			if (self.Info.HasTraitInfo<FrozenUnderFogInfo>())
				footprint = self.Info.TraitInfo<BuildingInfo>().FrozenUnderFogTiles(self.Location)
					.SelectMany(c => map.ProjectedCellsCovering(c.ToMPos(map))).ToArray();
		}

		/// <summary>
		/// Whether a unit on its way from one cell to another takes up the one behind as well, as the engine counts the
		/// cells that it takes up: not where it stands in one, and not where it shares its cell, as a soldier does.
		/// </summary>
		public static bool TakesUpCellBehind(CPos from, CPos to, bool sharesCell)
		{
			return from != to && !sharesCell;
		}

		/// <summary>Where the engine's shroud measures from for what doesn't go by its footprint, at that position.</summary>
		public static WPos MeasuredAt(Map map, WPos position, VisibilityType type)
		{
			return type == VisibilityType.GroundPosition
				? position - new WVec(WDist.Zero, WDist.Zero, map.DistanceAboveTerrain(position))
				: position;
		}

		/// <summary>
		/// Whether the player sees the actor where <paramref name="record"/> has the map explored: whether it stands there,
		/// and nothing hides it from them, as a cloak would.
		/// </summary>
		public bool IsSeenBy(Player player, ExplorationRecord record)
		{
			// The engine's answer makes an array for a unit, so only what stands where the player has explored is asked about.
			return self.IsInWorld && StandsOn(record) && self.CanBeViewedByPlayer(player);
		}

		bool StandsOn(ExplorationRecord record)
		{
			if (footprint != null)
				return record.AnyExplored(footprint);

			if (foundBy != VisibilityType.Footprint)
				return record.IsExplored(map.ProjectedCellCovering(MeasuredAt(map, self.CenterPosition, foundBy)));

			// The engine would make an array of a unit's cells.
			if (mobile != null)
				return record.IsExplored(mobile.ToCell)
					|| (TakesUpCellBehind(mobile.FromCell, mobile.ToCell, sharesCell) && record.IsExplored(mobile.FromCell));

			// What takes no room, as a lamp, stands on its cell all the same, as it does in the original.
			var cells = self.OccupiesSpace.OccupiedCells();
			if (cells.Length == 0)
				return record.IsExplored(self.Location);

			foreach (var (cell, _) in cells)
				if (record.IsExplored(cell))
					return true;

			return false;
		}
	}
}
