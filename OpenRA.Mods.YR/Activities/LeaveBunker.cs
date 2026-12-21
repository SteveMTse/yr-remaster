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
using OpenRA.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Goes before every move of a vehicle that can be bunkered (Bunkerable's IWrapMove), the move queued after it, and
	/// before a vehicle drives out on its own. Outside a bunker it does nothing. Inside, the vehicle leaves when its
	/// latest order lets it or leaveAnyway is set, and drives clear of the bunker first, as the move may take it nowhere;
	/// while it can't move, as when a temporal beam holds it or units hold every cell beside it, it stays the bunker's.
	/// Else the vehicle stays, and the move is cancelled, with the activity it was for when that isn't this one.
	/// </summary>
	public sealed class LeaveBunker : Activity
	{
		readonly Bunkerable bunkerable;
		readonly Mobile mobile;
		readonly bool leaveAnyway;
		readonly WPos? heading;
		bool left;

		/// <summary>The vehicle drives out on the side of the <paramref name="heading"/>, or of where the move goes.</summary>
		public LeaveBunker(Actor self, Bunkerable bunkerable, bool leaveAnyway, WPos? heading = null)
		{
			this.bunkerable = bunkerable;
			this.leaveAnyway = leaveAnyway;
			this.heading = heading;
			mobile = self.Trait<Mobile>();
		}

		public override bool Tick(Actor self)
		{
			// The vehicle is clear of the bunker.
			if (left)
				return true;

			if (IsCanceling || bunkerable.Bunker == null)
				return true;

			if (leaveAnyway || bunkerable.LeaveRequested)
			{
				if (mobile.IsTraitDisabled || mobile.IsTraitPaused)
					return false;

				var towards = heading ?? MoveTarget(self);
				var wayOut = new WayOut(mobile, towards);
				if (wayOut.FreeCell(self) == null && wayOut.AskToMakeWay(self))
				{
					QueueChild(new Wait(WayOut.TicksBetweenTries));
					return false;
				}

				bunkerable.Leave(self);
				left = true;
				QueueChild(new DriveClear(self, towards));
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

		// Where the move queued after this one goes, or null if it doesn't say, as one after another vehicle doesn't.
		WPos? MoveTarget(Actor self)
		{
			var target = NextActivity?.GetTargets(self).FirstOrDefault() ?? Target.Invalid;
			return target.Type != TargetType.Invalid ? target.CenterPosition : null;
		}
	}
}
