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

using System;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes a unit into a grinder of its owner's, which pays the owner for it, as docs/design/grinder.md describes. A
	/// transport puts its passengers out at the door first. The unit waits at the door of a paused grinder, and gives up
	/// once the grinder no longer takes it in or either of them has changed hands since the order.
	/// </summary>
	public sealed class Grind : Enter
	{
		public Grind(Actor self, in Target target, GrindableInfo info)
			: base(self, target, info.TargetLineColor)
		{
			throw new NotImplementedException();
		}

		protected override void TickInner(Actor self, in Target target, bool targetIsDeadOrHiddenActor)
		{
			throw new NotImplementedException();
		}

		protected override bool TryStartEnter(Actor self, Actor targetActor)
		{
			throw new NotImplementedException();
		}

		protected override void OnEnterComplete(Actor self, Actor targetActor)
		{
			throw new NotImplementedException();
		}
	}
}
