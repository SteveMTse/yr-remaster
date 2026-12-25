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
using System.Linq;

namespace OpenRA.Mods.YR.Orders
{
	/// <summary>
	/// What a finger does to a building's footprint while it is placed by drag, then confirm (D-293), in cells: a drag
	/// moves the footprint by as many cells as the finger moves, wherever the finger went down, and a tap outside it puts
	/// its lowest cell where the finger touched. The map's PlacingDragWidget holds a press until it lets go, so that a
	/// press, its moves and its release come here together, from a finger or a mouse.
	/// </summary>
	public sealed class FootprintDrag
	{
		// While a press is held: the cell where it went down, the footprint's top left cell then, and whether the press
		// has left its first cell.
		CPos? pressCell;
		CPos topLeftAtPress;
		bool dragged;

		public FootprintDrag(CPos topLeft)
		{
			TopLeft = topLeft;
		}

		/// <summary>The footprint's top left cell.</summary>
		public CPos TopLeft { get; private set; }

		/// <summary>A press went down over <paramref name="cell"/>.</summary>
		public void Down(CPos cell)
		{
			pressCell = cell;
			topLeftAtPress = TopLeft;
			dragged = false;
		}

		/// <summary>The press moved over <paramref name="cell"/>.</summary>
		public void Move(CPos cell)
		{
			if (!pressCell.HasValue)
				return;

			TopLeft = topLeftAtPress + (cell - pressCell.Value);
			dragged |= cell != pressCell.Value;
		}

		/// <summary>
		/// The press let go over <paramref name="cell"/>, where the footprint covers <paramref name="footprint"/> and has its
		/// lowest cell <paramref name="toLowestCell"/> from its top left one.
		/// </summary>
		public void Up(CPos cell, IEnumerable<CPos> footprint, CVec toLowestCell)
		{
			if (!pressCell.HasValue)
				return;

			// A mouse lets go where its last move may not have reached: the footprint follows to there first.
			Move(cell);
			if (!dragged && !footprint.Contains(cell))
				TopLeft = cell - toLowestCell;

			pressCell = null;
		}
	}
}
