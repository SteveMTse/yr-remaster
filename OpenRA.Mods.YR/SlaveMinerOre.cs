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
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Finds the ore a slave miner works by, as docs/design/slave-miner.md describes: the cells holding a resource its
	/// slaves gather, nearest first, in the order in which the map lists cells by distance, so that every game finds the
	/// same cell.
	/// </summary>
	public sealed class SlaveMinerOre
	{
		readonly Map map;
		readonly IResourceLayer resourceLayer;
		readonly string[] resourceTypes;

		/// <summary>Searches the ore of <paramref name="world"/> for the given resource types.</summary>
		/// <param name="world">The world whose resource layer holds the ore.</param>
		/// <param name="resourceTypes">The resource types the slaves gather.</param>
		public SlaveMinerOre(World world, string[] resourceTypes)
		{
			map = world.Map;
			resourceLayer = world.WorldActor.TraitOrDefault<IResourceLayer>();
			this.resourceTypes = resourceTypes;
		}

		/// <summary>
		/// Finds the nearest cell within <paramref name="radius"/> cells of <paramref name="center"/> that holds a resource
		/// the slaves gather and that <paramref name="accept"/>, when given, accepts. Returns false when there is none, or
		/// when the radius is negative. <paramref name="distance"/> is the cell's distance from the centre in cells, rounded
		/// up, so that a cell lies within N cells exactly when its distance is at most N. The search goes no further than the
		/// map's own search range.
		/// </summary>
		public bool TryFindNearest(CPos center, int radius, Func<CPos, bool> accept, out CPos cell, out int distance)
		{
			cell = CPos.Zero;
			distance = 0;

			if (resourceLayer == null || radius < 0)
				return false;

			// The map refuses a range beyond its own search range, so cap the request there.
			var maxRange = Math.Min(radius, map.Grid.MaximumTileSearchRange);

			foreach (var c in map.FindTilesInCircle(center, maxRange))
			{
				var type = resourceLayer.GetResource(c).Type;
				if (type == null || Array.IndexOf(resourceTypes, type) < 0)
					continue;

				if (accept != null && !accept(c))
					continue;

				cell = c;
				distance = Exts.ISqrt((c - center).LengthSquared, Exts.ISqrtRoundMode.Ceiling);
				return true;
			}

			return false;
		}
	}
}
