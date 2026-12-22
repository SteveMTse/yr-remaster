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
using System.Linq;
using OpenRA.Mods.Cnc.FileFormats;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The two games' tables of normals. A voxel stores each of its normals as an index into one of them, and each of
	/// its sections says which. The engine lights all the voxels of an image by the one that the actor's normals palette
	/// holds, so an image that has both kinds has to be brought to one (D-137).
	/// </summary>
	public static class VoxelNormals
	{
		// The normal in Red Alert 2's table that points most nearly the same way as each of Tiberian Sun's, at most
		// eight degrees from it.
		static readonly byte[] InRedAlert2sTable =
		{
			62, 32, 67, 57, 49, 51, 58, 3, 35, 68, 24, 73,
			75, 92, 186, 8, 188, 177, 180, 154, 171, 231, 159, 148,
			181, 169, 229, 203, 190, 208, 239, 212, 232, 202, 217, 222
		};

		/// <summary>
		/// The kind of normals by which an image is lit whose voxels have those of <paramref name="kinds"/>: theirs, or
		/// if they have both, Red Alert 2's, whose table is the finer one.
		/// </summary>
		public static NormalType SharedKind(IReadOnlySet<NormalType> kinds)
		{
			return kinds.Count == 1 ? kinds.First() : NormalType.RedAlert2;
		}

		/// <summary>
		/// Gives <paramref name="section"/> Red Alert 2's normals for Tiberian Sun's, if it has those. An index past the
		/// end of Tiberian Sun's table stands for its last normal.
		/// </summary>
		public static void TurnIntoRedAlert2s(VxlLimb section)
		{
			if (section.Type != NormalType.TiberianSun)
				return;

			section.Type = NormalType.RedAlert2;
			foreach (var column in section.VoxelMap)
			{
				if (column == null)
					continue;

				foreach (var height in column.Keys.ToArray())
				{
					var voxel = column[height];
					var normal = InRedAlert2sTable[Math.Min(voxel.Normal, InRedAlert2sTable.Length - 1)];
					column[height] = new VxlElement(voxel.Color, normal);
				}
			}
		}
	}
}
