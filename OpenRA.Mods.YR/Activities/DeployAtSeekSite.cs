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

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// The deploy at the end of a slave miner's seek. It deploys only where the seek's move took the miner, since one that
	/// stopped short would deploy where no slave may reach the ore, and only while no order waits behind it, since an
	/// order queued behind the seek takes over from it.
	/// </summary>
	public sealed class DeployAtSeekSite : Activity
	{
		readonly CPos site;
		readonly Action deploy;

		public DeployAtSeekSite(CPos site, Action deploy)
		{
			this.site = site;
			this.deploy = deploy;
		}

		public override bool Tick(Actor self)
		{
			if (self.Location == site && NextActivity == null)
				deploy();

			return true;
		}
	}
}
