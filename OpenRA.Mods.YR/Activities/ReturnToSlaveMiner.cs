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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Activities
{
	/// <summary>
	/// Takes a slave back into its miner, which may be on the move: it follows the miner as the engine's MoveWithinRange
	/// does, re-pathing whenever the miner's cell changes, and is taken in once within the miner's DockRange. It ends
	/// without being taken in if the miner is gone or stops calling its slaves in.
	/// </summary>
	public sealed class ReturnToSlaveMiner : Activity
	{
		public ReturnToSlaveMiner(Actor self, Actor minerActor, SlaveMinerParent miner)
		{
			throw new NotImplementedException();
		}

		public override bool Tick(Actor self)
		{
			throw new NotImplementedException();
		}
	}
}
