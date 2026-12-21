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
using OpenRA.Graphics;
using OpenRA.Mods.Cnc.FileFormats;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Makes the models of images out of voxels that it evens out first: every section gets the usual scale (D-138), and
	/// all the voxels of an image have the same kind of normals, Red Alert 2's where they have both games' (D-137).
	/// </summary>
	public sealed class UniformModels
	{
		readonly Func<string, VxlReader> readVoxel;
		readonly Func<string, HvaReader> readAnimation;
		readonly Func<VxlReader, HvaReader, (string Vxl, string Hva), IModel> makeModel;
		readonly Dictionary<(string Vxl, string Hva, bool Unified), IModel> models = new();

		public UniformModels(Func<string, VxlReader> readVoxel, Func<string, HvaReader> readAnimation,
			Func<VxlReader, HvaReader, (string Vxl, string Hva), IModel> makeModel)
		{
			this.readVoxel = readVoxel;
			this.readAnimation = readAnimation;
			this.makeModel = makeModel;
		}

		/// <summary>
		/// The models of one image's sequences, by their names, each of the voxel and the animation that
		/// <paramref name="files"/> has for it.
		/// </summary>
		public Dictionary<string, IModel> OfImage(Dictionary<string, (string Vxl, string Hva)> files)
		{
			var voxels = files.Values.Select(f => f.Vxl).Distinct().ToDictionary(vxl => vxl, readVoxel);
			var sections = voxels.Values.SelectMany(v => v.Limbs).ToArray();
			var unified = sections.Select(s => s.Type).Distinct().Count() > 1;
			if (unified)
				foreach (var section in sections)
					VoxelNormals.TurnIntoRedAlert2s(section);

			var shiftFactors = voxels.ToDictionary(v => v.Key, v => VoxelScale.MakeUsual(v.Value.Limbs));
			return files.ToDictionary(f => f.Key, f => Model(f.Value, voxels[f.Value.Vxl], shiftFactors[f.Value.Vxl], unified));
		}

		IModel Model((string Vxl, string Hva) files, VxlReader voxel, float[] shiftFactors, bool unified)
		{
			// Images that share a voxel share its place on the sheet as well, unless one of them had its normals changed.
			var key = (files.Vxl, files.Hva, unified);
			if (!models.TryGetValue(key, out var model))
			{
				var animation = readAnimation(files.Hva);
				VoxelScale.MultiplyShifts(animation, shiftFactors);
				models.Add(key, model = makeModel(voxel, animation, files));
			}

			return model;
		}
	}
}
