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

using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[Desc("While a player holds the building, his actors whose ReceivesMending names its type mend by themselves,",
		"wherever they are. Each building held adds to it (docs/design/tech-buildings.md).")]
	public class ProvidesMendingInfo : TraitInfo
	{
		[FieldLoader.Require]
		[Desc("What it mends, as the actors' ReceivesMending names it.")]
		public readonly string Type = null;

		[Desc("How many times over it mends them.")]
		public readonly int Shares = 1;

		public override object Create(ActorInitializer init) { return new ProvidesMending(this); }
	}

	public class ProvidesMending
	{
		public readonly ProvidesMendingInfo Info;

		public ProvidesMending(ProvidesMendingInfo info)
		{
			Info = info;
		}
	}
}
