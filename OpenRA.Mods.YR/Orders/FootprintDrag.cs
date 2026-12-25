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
	/// its lowest cell where the finger touched. It follows only a finger that it saw go down, and stops at a move or a
	/// lift that doesn't go on from where it last saw the finger: another widget took what came between, as a build card
	/// takes a finger lifted over it.
	/// </summary>
	public sealed class FootprintDrag
	{
		// While a finger that went down here is down: the cell where it went down, the footprint's top left cell then,
		// the spot on the screen where it was last seen, and whether it has left its first cell.
		CPos? pressCell;
		CPos topLeftAtPress;
		int2 lastSpot;
		bool dragged;

		public FootprintDrag(CPos topLeft)
		{
			TopLeft = topLeft;
		}

		/// <summary>The footprint's top left cell.</summary>
		public CPos TopLeft { get; private set; }

		/// <summary>A finger went down at the spot <paramref name="spot"/> on the screen, over <paramref name="cell"/>.</summary>
		public void Down(CPos cell, int2 spot)
		{
			pressCell = cell;
			topLeftAtPress = TopLeft;
			lastSpot = spot;
			dragged = false;
		}

		/// <summary>The finger moved by <paramref name="delta"/> to <paramref name="spot"/>, over <paramref name="cell"/>.</summary>
		public void Move(CPos cell, int2 spot, int2 delta)
		{
			if (!Follows(spot - delta))
				return;

			TopLeft = topLeftAtPress + (cell - pressCell.Value);
			dragged |= cell != pressCell.Value;
			lastSpot = spot;
		}

		/// <summary>
		/// The finger lifted at <paramref name="spot"/>, over <paramref name="cell"/>, where the footprint covers
		/// <paramref name="footprint"/> and has its lowest cell <paramref name="toLowestCell"/> from its top left one.
		/// </summary>
		public void Up(CPos cell, int2 spot, IEnumerable<CPos> footprint, CVec toLowestCell)
		{
			if (!Follows(spot))
				return;

			if (!dragged && !footprint.Contains(cell))
				TopLeft = cell - toLowestCell;

			pressCell = null;
		}

		// Whether the finger is the one that went down here, last seen at the spot from which it goes on.
		bool Follows(int2 from)
		{
			if (pressCell.HasValue && from != lastSpot)
				pressCell = null;

			return pressCell.HasValue;
		}
	}
}
