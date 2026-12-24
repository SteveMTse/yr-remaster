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

using System.Collections.Generic;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Where the player has explored the map by their own means, by the cells of the shroud. As the engine's shroud, it
	/// never has a cell outside the map's bounds explored.
	/// </summary>
	public sealed class ExplorationRecord
	{
		readonly Map map;
		readonly ProjectedCellLayer<bool> explored;

		// Whether all of the map is explored, as a reveal of the whole map has it, since it last went dark.
		bool isAllExplored;

		public ExplorationRecord(Map map)
		{
			this.map = map;
			explored = new ProjectedCellLayer<bool>(map);
		}

		/// <summary>Marks those cells as explored.</summary>
		public void Explore(IEnumerable<PPos> cells)
		{
			foreach (var puv in cells)
				if (IsWithinBounds(puv))
					explored[puv] = true;
		}

		/// <summary>Marks the whole map as explored.</summary>
		public void ExploreAll()
		{
			if (isAllExplored)
				return;

			foreach (var puv in map.ProjectedCells)
				explored[puv] = true;

			isAllExplored = true;
		}

		/// <summary>Marks those cells as unexplored.</summary>
		public void Forget(IEnumerable<PPos> cells)
		{
			foreach (var puv in cells)
				if (explored.Contains(puv))
					explored[puv] = false;

			isAllExplored = false;
		}

		/// <summary>Whether that cell of the shroud is explored.</summary>
		public bool IsExplored(PPos puv)
		{
			return IsWithinBounds(puv) && explored[puv];
		}

		/// <summary>
		/// Whether the cell of the map is explored, as the engine's shroud answers: by any cell that covers it, where all
		/// that cover it are within the bounds.
		/// </summary>
		public bool IsExplored(CPos cell)
		{
			var covering = map.ProjectedCellsCovering(cell.ToMPos(map));
			foreach (var puv in covering)
				if (!IsWithinBounds(puv))
					return false;

			foreach (var puv in covering)
				if (explored[puv])
					return true;

			return false;
		}

		/// <summary>Whether any of those cells of the shroud is explored.</summary>
		public bool AnyExplored(PPos[] cells)
		{
			foreach (var puv in cells)
				if (IsExplored(puv))
					return true;

			return false;
		}

		// One rule for what the record marks and what it answers, as the engine's shroud has nothing beyond the bounds.
		bool IsWithinBounds(PPos puv)
		{
			return map.Contains(puv);
		}
	}
}
