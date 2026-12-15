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
using OpenRA.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("The dock of a slave miner: it takes only its own slaves, as many at once as it has, follows them to the miner",
		"while it moves, and has each wait ReloadDelay after it unloads, as docs/design/slave-miner.md describes.")]
	public class SlaveDockInfo : DockHostInfo, Requires<SlaveMinerParentInfo>
	{
		public override object Create(ActorInitializer init) { return new SlaveDock(init.Self, this); }
	}

	public class SlaveDock : DockHost
	{
		public SlaveDock(Actor self, SlaveDockInfo info)
			: base(self, info) { }

		public override bool IsDockingPossible(Actor clientActor, IDockClient client, bool ignoreReservations = false)
		{
			throw new NotImplementedException();
		}

		public override bool Reserve(Actor self, DockClientManager client)
		{
			throw new NotImplementedException();
		}

		public override bool QueueMoveActivity(
			Activity moveToDockActivity, Actor self, Actor clientActor, DockClientManager client, MoveCooldownHelper moveCooldownHelper)
		{
			throw new NotImplementedException();
		}

		public override void QueueDockActivity(Activity moveToDockActivity, Actor self, Actor clientActor, DockClientManager client)
		{
			throw new NotImplementedException();
		}
	}
}
