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
	/// A slave's top-level activity while it has a miner, as docs/design/slave-miner.md describes: it gathers ore with the
	/// engine's FindAndDeliverResources and tells its miner whether it found any, and rides back in with
	/// <see cref="ReturnToSlaveMiner"/> while the miner calls its slaves in. It ends once the slave has no miner.
	/// </summary>
	public sealed class SlaveHarvest : Activity
	{
		public SlaveHarvest(Actor self)
		{
			throw new NotImplementedException();
		}

		public override bool Tick(Actor self)
		{
			throw new NotImplementedException();
		}
	}
}
