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

using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("Lets shadows fall on the deck of a high bridge under a thing on or over the deck, and not on the ground beneath it.")]
	public sealed class ShadowsOnDecksInfo : TraitInfo
	{
		public override object Create(ActorInitializer init) { return new ShadowsOnDecks(init.World); }
	}

	public sealed class ShadowsOnDecks : IShadowSurface, INotifyCreated
	{
		readonly World world;

		// A map whose high bridges all lead nowhere has no decks.
		ElevatedBridgeLayer decks;

		public ShadowsOnDecks(World world)
		{
			this.world = world;
		}

		void INotifyCreated.Created(Actor self)
		{
			decks = self.TraitOrDefault<ElevatedBridgeLayer>();
		}

		WDist IShadowSurface.DistanceAboveShadowSurface(WPos pos)
		{
			var aboveGround = world.Map.DistanceAboveTerrain(pos);
			var cell = world.Map.CellContaining(pos);
			if (decks == null || !world.Map.Contains(cell) || decks.IsDestroyed(cell))
				return aboveGround;

			// The layer leaves the centre of a cell without a deck at zero, the map's corner, where no cell has its centre.
			// A deck above the thing, over a boat or a shell beneath it, takes no shadow of it.
			var deck = ((ICustomMovementLayer)decks).CenterOfCell(new CPos(cell.X, cell.Y, CustomMovementLayerType.ElevatedBridge));
			var aboveDeck = pos.Z - deck.Z;
			return deck != WPos.Zero && aboveDeck >= 0 && aboveDeck < aboveGround.Length ? new WDist(aboveDeck) : aboveGround;
		}
	}
}
