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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Goes before every move of a vehicle that can be bunkered (Bunkerable's IWrapMove), the move queued after it, and
	/// before a vehicle drives out on its own. Outside a bunker it does nothing. Inside, the vehicle leaves and drives
	/// from the bunker's centre to its cell's centre when its latest order lets it leave or leaveAnyway is set; else the
	/// vehicle stays, and the move is cancelled, with the activity it was for when that isn't this one.
	/// </summary>
	public sealed class LeaveBunker : Activity
	{
		readonly Bunkerable bunkerable;
		readonly Mobile mobile;
		readonly bool leaveAnyway;
		bool left;

		public LeaveBunker(Actor self, Bunkerable bunkerable, bool leaveAnyway)
		{
			this.bunkerable = bunkerable;
			this.leaveAnyway = leaveAnyway;
			mobile = self.Trait<Mobile>();
		}

		public override bool Tick(Actor self)
		{
			// The drive back to the centre of the cell has finished.
			if (left)
				return true;

			if (IsCanceling || bunkerable.Bunker == null)
				return true;

			if (leaveAnyway || bunkerable.LeaveRequested)
			{
				bunkerable.Leave(self);
				left = true;
				QueueChild(mobile.ReturnToCell(self));
				return false;
			}

			// The vehicle stays inside, so the move and what it was for are dropped: an attack on a target out of
			// reach ends, and the vehicle's auto-targeting picks one in reach, rather than waiting for a move that
			// never comes.
			NextActivity?.Cancel(self, true);

			if (self.CurrentActivity != this)
				self.CurrentActivity.Cancel(self, true);

			return true;
		}
	}
}
