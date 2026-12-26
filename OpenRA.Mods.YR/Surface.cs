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
using System.Collections.Generic;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// What a thing in the world rests on where a high bridge crosses it: the ground, or the bridge's deck over it. The
	/// engine measures heights from the ground alone, and finds the actors on a deck only by its layer. A height belongs
	/// to the surface nearest to it, and to both where a deck meets the ground, at the bridge's ends.
	/// </summary>
	public static class Surface
	{
		/// <summary>The place straight above or below <paramref name="position"/> on the surface nearest to it.</summary>
		public static WPos Nearest(World world, WPos position)
		{
			var ground = position.Z - world.Map.DistanceAboveTerrain(position).Length;
			var deck = DeckHeight(world, world.Map.CellContaining(position));
			var onDeck = deck.HasValue && IsNearer(position.Z, deck.Value, ground);
			return new WPos(position.X, position.Y, onDeck ? deck.Value : ground);
		}

		/// <summary>The actors that occupy the cell of <paramref name="position"/> on the surface nearest to it.</summary>
		public static IEnumerable<Actor> ActorsAt(World world, WPos position)
		{
			var cell = world.Map.CellContaining(position);
			var ground = world.Map.CenterOfCell(cell).Z;
			var deck = DeckHeight(world, cell);

			if (!deck.HasValue || !IsNearer(position.Z, deck.Value, ground))
				foreach (var actor in world.ActorMap.GetActorsAt(cell))
					yield return actor;

			if (deck.HasValue && !IsNearer(position.Z, ground, deck.Value))
				foreach (var actor in world.ActorMap.GetActorsAt(OnDeck(cell)))
					yield return actor;
		}

		/// <summary>Whether <paramref name="height"/> is nearer to <paramref name="surface"/> than to the other.</summary>
		public static bool IsNearer(int height, int surface, int other)
		{
			return Math.Abs(height - surface) < Math.Abs(height - other);
		}

		/// <summary>The height of the deck over the cell, or null where there is none.</summary>
		public static int? DeckHeight(World world, CPos cell)
		{
			var layers = world.GetCustomMovementLayers();
			var decks = layers.Length > CustomMovementLayerType.ElevatedBridge
				? layers[CustomMovementLayerType.ElevatedBridge] : null;
			if (decks == null || !world.Map.Contains(cell))
				return null;

			// The layer leaves the centre of a cell without a deck at zero, the map's corner, where no cell has its centre.
			var center = decks.CenterOfCell(cell);
			return center != WPos.Zero ? center.Z : null;
		}

		static CPos OnDeck(CPos cell)
		{
			return new CPos(cell.X, cell.Y, CustomMovementLayerType.ElevatedBridge);
		}
	}
}
