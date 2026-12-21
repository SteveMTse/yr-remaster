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
using System.IO;
using System.Linq;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The axis of the cells that a high bridge leads along.</summary>
	public enum HighBridgeWay { X, Y }

	/// <summary>A high bridge as the engine's ElevatedBridgePlaceholder wants it: three cells wide, from the bridgehead at its
	/// Location to the one that lies Length cells on.</summary>
	public sealed record HighBridgeDeck(CPos Location, HighBridgeWay Way, int Length, byte Height);

	/// <summary>Finds the high bridges of a map, which has an overlay for each step along the middle of a deck.
	/// A deck that breaks off or runs over the edge of the map leads nowhere, and isn't among them.</summary>
	public static class HighBridgeDecks
	{
		public static List<HighBridgeDeck> Find(IReadOnlyDictionary<CPos, HighBridgeWay> steps, Func<CPos, byte> height)
		{
			var decks = new List<HighBridgeDeck>();
			foreach (var (first, way) in steps.OrderBy(step => step.Key.Y).ThenBy(step => step.Key.X))
			{
				var along = way == HighBridgeWay.X ? new CVec(1, 0) : new CVec(0, 1);
				if (IsStep(first - along))
					continue;

				var count = 1;
				while (IsStep(first + count * along))
					count++;

				// The bridgeheads are ground, and lie before the first step and after the last.
				var start = first - along;
				var end = first + count * along;
				if (height(start) <= height(first) || height(end) <= height(end - along))
					continue;

				if (height(start) != height(end))
					throw new InvalidDataException($"The high bridge from {start} to {end} has its ends at two heights.");

				var side = way == HighBridgeWay.X ? new CVec(0, 1) : new CVec(1, 0);
				decks.Add(new HighBridgeDeck(start - side, way, count + 1, height(start)));

				bool IsStep(CPos cell) => steps.TryGetValue(cell, out var other) && other == way;
			}

			return decks;
		}
	}
}
