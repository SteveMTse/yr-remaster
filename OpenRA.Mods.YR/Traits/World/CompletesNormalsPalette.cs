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

using OpenRA.Graphics;
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Traits
{
	[TraitLocation(SystemActors.World | SystemActors.EditorWorld)]
	[Desc("Lights the voxels whose normals run past the end of the table that a VoxelNormalsPalette holds, with the table's",
		"last normal. Red Alert 2's table ends with that normal once more than the engine's copy does (D-061).")]
	public class CompletesNormalsPaletteInfo : TraitInfo, Requires<VoxelNormalsPaletteInfo>
	{
		[PaletteReference]
		[FieldLoader.Require]
		[Desc("The palette of normals.")]
		public readonly string Palette = null;

		public override object Create(ActorInitializer init) { return new CompletesNormalsPalette(this); }
	}

	public class CompletesNormalsPalette : ILoadsPalettes
	{
		readonly CompletesNormalsPaletteInfo info;

		public CompletesNormalsPalette(CompletesNormalsPaletteInfo info)
		{
			this.info = info;
		}

		void ILoadsPalettes.LoadPalettes(WorldRenderer wr)
		{
			wr.ReplacePalette(info.Palette, Complete(wr.Palette(info.Palette).Palette));
		}

		/// <summary>The same palette with its last normal in every entry after it, which had none.</summary>
		public static ImmutablePalette Complete(IPalette normals)
		{
			var last = Palette.Size - 1;
			while (last > 0 && normals[last] == 0)
				last--;

			var entries = new uint[Palette.Size];
			for (var i = 0; i < entries.Length; i++)
				entries[i] = normals[i <= last ? i : last];

			return new ImmutablePalette(entries);
		}
	}
}
