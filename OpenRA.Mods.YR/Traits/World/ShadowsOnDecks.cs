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
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("Lets shadows fall on the deck of a high bridge where a thing is over the deck, and not on the ground beneath it.")]
	public sealed class ShadowsOnDecksInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new ShadowsOnDecks(init.World); }
	}

	public sealed class ShadowsOnDecks : IShadowSurface
	{
		readonly World world;

		public ShadowsOnDecks(World world)
		{
			this.world = world;
		}

		WDist IShadowSurface.DistanceAboveShadowSurface(WPos pos)
		{
			// The deck is the surface nearest to anything above it, and the ground to a boat beneath it.
			return new WDist(pos.Z - Surface.Nearest(world, pos).Z);
		}
	}
}
