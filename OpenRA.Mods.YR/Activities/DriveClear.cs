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

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Drives a vehicle that has left a bunker from the bunker's centre to its own cell's, and from there out of the
	/// bunker's cells, to the free cell beside it nearest to the heading, or to itself if it has none. While units hold
	/// the cells beside it, whoever's they are, it asks them to make way, as a transport asks those on its exits, and
	/// waits until one has gone. Nothing cuts this short, as the vehicle would come to rest in the bunker, without its
	/// bonuses and in the way of the next one. A vehicle whose own cell is free, the bunker being gone, stays on it, and
	/// so does one that buildings or the ground shut in, as those never make way.
	/// </summary>
	public sealed class DriveClear : Activity
	{
		readonly Mobile mobile;
		readonly WayOut wayOut;

		public DriveClear(Actor self, WPos? heading = null)
		{
			mobile = self.Trait<Mobile>();
			wayOut = new WayOut(mobile, heading);
			IsInterruptible = false;
		}

		protected override void OnFirstRun(Actor self)
		{
			QueueChild(mobile.ReturnToCell(self));
		}

		public override bool Tick(Actor self)
		{
			// A vehicle that a beam holds would else be in its own way.
			if (mobile.CanEnterCell(self.Location, self, BlockedByActor.Immovable) && mobile.CanStayInCell(self.Location))
				return true;

			var free = wayOut.FreeCell(self);
			if (free != null)
				QueueChild(mobile.MoveTo(free.Value));
			else if (wayOut.AskToMakeWay(self))
				QueueChild(new Wait(WayOut.TicksBetweenTries));
			else
				return true;

			return false;
		}
	}
}
