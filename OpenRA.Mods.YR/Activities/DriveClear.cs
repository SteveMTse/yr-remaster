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
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Drives the vehicle to the nearest cell, its own first, that no building or other immovable actor holds and that it
	/// may stay in, as out of the cells of the bunker it has left. The cell is chosen when the activity starts, as the
	/// bunker may be gone by then. The vehicle stays where it is if there is no such cell within MaxRange.
	/// </summary>
	public sealed class DriveClear : Activity
	{
		// As far as the engine's own search for a cell to move to looks.
		const int MaxRange = 10;

		readonly Mobile mobile;

		public DriveClear(Actor self)
		{
			mobile = self.Trait<Mobile>();
		}

		protected override void OnFirstRun(Actor self)
		{
			// The engine's NearestMoveableCell keeps the vehicle on its own cell even when a building holds it.
			var cell = mobile.NearestCell(self.Location, CanStay, 1, MaxRange);
			if (cell != self.Location)
				QueueChild(mobile.MoveTo(cell));
		}

		bool CanStay(CPos cell)
		{
			return mobile.CanEnterCell(cell, check: BlockedByActor.Immovable) && mobile.CanStayInCell(cell);
		}
	}
}
