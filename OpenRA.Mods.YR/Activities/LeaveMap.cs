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

using OpenRA.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Goes to the nearest place at the edge of the map that a way leads to, and is gone there. A unit that no way leads out
	/// stays.
	/// </summary>
	public sealed class LeaveMap : Activity
	{
		// Within so many cells of the place a unit is out: others may stand on it.
		const int NearEnough = 2;

		// The ticks between two tries to get on, where others are in the way.
		const int RetryDelay = 25;

		readonly IMove move;
		readonly Standstill standstill = new();
		CPos? exit;

		public LeaveMap(Actor self)
		{
			move = self.Trait<IMove>();
		}

		protected override void OnFirstRun(Actor self)
		{
			// Without a match the engine gives a cell that no map has at its edge.
			var cell = self.World.Map.ChooseClosestMatchingEdgeCell(self.Location, c => TeamOrders.IsWayTo(self, c));
			if (TeamOrders.IsWayTo(self, cell))
				exit = cell;
		}

		public override bool Tick(Actor self)
		{
			if (IsCanceling || exit is not CPos cell)
				return true;

			if ((self.Location - cell).LengthSquared <= NearEnough * NearEnough)
			{
				self.Dispose();
				return true;
			}

			// Others may have shut it in, which no look at the ground tells.
			if (standstill.Look(self.Location, 0) >= TeamOrders.Patience)
				return true;

			QueueChild(move.MoveTo(cell, NearEnough));
			QueueChild(new Wait(RetryDelay));
			return false;
		}
	}
}
