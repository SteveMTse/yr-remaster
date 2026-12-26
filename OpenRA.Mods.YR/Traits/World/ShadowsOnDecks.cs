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

		// A world without the deck layer has no high bridges to stand on.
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
			var aboveGround = world.Map.DistanceAboveTerrain(pos).Length;
			var cell = world.Map.CellContaining(pos);
			if (decks == null || !world.Map.Contains(cell))
				return new WDist(aboveGround);

			return new WDist(ShadowDepth(pos.Z, aboveGround, Surface.DeckHeight(world, cell), decks.IsDestroyed(cell)));
		}

		/// <summary>
		/// How far below a thing at <paramref name="height"/> its shadow falls: on a deck below it that stands, or else on
		/// the ground. A deck above the thing, over a boat or a shell beneath it, takes no shadow of it.
		/// </summary>
		public static int ShadowDepth(int height, int aboveGround, int? deck, bool deckDestroyed)
		{
			if (deck == null || deckDestroyed)
				return aboveGround;

			var aboveDeck = height - deck.Value;
			return aboveDeck >= 0 && aboveDeck < aboveGround ? aboveDeck : aboveGround;
		}
	}
}
