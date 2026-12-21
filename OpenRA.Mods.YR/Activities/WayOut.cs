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

using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Pathfinder;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>Where a vehicle can drive from the cell of its bunker: to a cell beside it.</summary>
	sealed class WayOut
	{
		/// <summary>As long as a transport waits before it looks for a free exit again (the engine's UnloadCargo).</summary>
		public const int TicksBetweenTries = 10;

		readonly Mobile mobile;
		readonly WPos? heading;

		public WayOut(Mobile mobile, WPos? heading)
		{
			this.mobile = mobile;
			this.heading = heading;
		}

		/// <summary>The free cell nearest to the heading, or to the vehicle if it has none; null if all are closed.</summary>
		public CPos? FreeCell(Actor self)
		{
			var towards = heading ?? self.CenterPosition;
			CPos? nearest = null;
			var nearestDistance = long.MaxValue;
			foreach (var direction in CVec.Directions)
			{
				var cell = self.Location + direction;
				var distance = (self.World.Map.CenterOfCell(cell) - towards).HorizontalLengthSquared;
				if (distance >= nearestDistance || !LeadsTo(self, cell, BlockedByActor.All) || !mobile.CanStayInCell(cell))
					continue;

				nearest = cell;
				nearestDistance = distance;
			}

			return nearest;
		}

		/// <summary>
		/// Asks the units beside the vehicle to make way, which its friends do when idle. False if no unit stands where the
		/// vehicle could go once it has made way.
		/// </summary>
		public bool AskToMakeWay(Actor self)
		{
			var asked = false;
			foreach (var direction in CVec.Directions)
			{
				var cell = self.Location + direction;
				if (!LeadsTo(self, cell, BlockedByActor.None) || !IsHeldByUnitsAlone(self, cell))
					continue;

				self.NotifyBlocker(cell);
				asked = true;
			}

			return asked;
		}

		// The engine's CanEnterCell doesn't look at the heights, and its move takes a cell beside the vehicle without a
		// search, so a vehicle would drive up the side of a cliff and never come down again.
		bool LeadsTo(Actor self, CPos cell, BlockedByActor check)
		{
			return mobile.Locomotor.MovementCostToEnterCell(self, self.Location, cell, check, null)
				!= PathGraph.MovementCostForUnreachableCell;
		}

		static bool IsHeldByUnitsAlone(Actor self, CPos cell)
		{
			foreach (var other in self.World.ActorMap.GetActorsAt(cell))
				if (other.OccupiesSpace is not IMove)
					return false;

			return true;
		}
	}
}
