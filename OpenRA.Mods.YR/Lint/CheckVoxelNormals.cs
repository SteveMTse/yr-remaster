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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Cnc.Traits.Render;
using OpenRA.Mods.Common.Lint;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each voxel model is lit by a normals palette of its own kind. A voxel stores each normal as an
	/// index into one game's table of normals, and the renderer reads the actor's normals palette at that index, so a
	/// model drawn with the other game's palette is lit wrongly, or not at all where its indices run past the
	/// palette's end, and draws dark or black. No other check sees it, and no test map can.
	/// </summary>
	public class CheckVoxelNormals : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			var palettes = rules.Actors[SystemActors.World].TraitInfos<VoxelNormalsPaletteInfo>()
				.ToDictionary(p => p.Name, p => p.Type);

			Check(emitError, rules.Actors.Values, rules.ModelSequences, palettes, file => NormalsOf(modData, file));
		}

		/// <summary>
		/// The normals' kinds of the voxel <paramref name="file"/> names, without its extension, one for each of its
		/// sections, or null where the mod's packages hold no such voxel, as where the content isn't installed.
		/// </summary>
		static NormalType[] NormalsOf(ModData modData, string file)
		{
			if (!modData.DefaultFileSystem.TryOpen(file + ".vxl", out var stream))
				return null;

			using (stream)
				return new VxlReader(stream).Limbs.Select(l => l.Type).ToArray();
		}

		/// <summary>
		/// Reports each actor among <paramref name="actors"/> with a <c>RenderVoxels</c> whose image's voxels all have
		/// normals of a different kind from the palette its <c>NormalsPalette</c> names, once for each, naming the
		/// actor, those voxels, the palette and both kinds.
		/// <list type="bullet">
		/// <item>The image is the <c>RenderVoxels</c>' <c>Image</c>, or the actor's name if it gives none, and its voxels
		/// are those its sequences in <paramref name="modelSequences"/> draw: a sequence draws the voxel that the first
		/// comma-separated field of its value names, trimmed, the rest naming its animation, or the image's own if it
		/// has no value, as the engine's voxel cache reads it.</item>
		/// <item>An image whose voxels have normals of both kinds is passed over: <c>RenderVoxels</c> lights all of an
		/// actor's voxels with one palette, so none fits such an image, and no rule can mend it.</item>
		/// <item><paramref name="normalsOf"/> gives a voxel's kinds, section by section, and is asked once for each voxel
		/// an image draws; a voxel it gives null for is passed over, and so are an image that
		/// <paramref name="modelSequences"/> doesn't list and a palette that <paramref name="palettes"/> doesn't name,
		/// which other checks and the game itself report.</item>
		/// </list>
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors,
			IReadOnlyDictionary<string, MiniYamlNode> modelSequences, IReadOnlyDictionary<string, NormalType> palettes,
			Func<string, NormalType[]> normalsOf)
		{
			foreach (var actor in actors)
			{
				foreach (var voxels in actor.TraitInfos<RenderVoxelsInfo>())
				{
					var image = voxels.Image ?? actor.Name;
					if (!palettes.TryGetValue(voxels.NormalsPalette, out var paletteKind) || !modelSequences.TryGetValue(image, out var sequences))
						continue;

					var files = new HashSet<string>();
					var drawn = new List<string>();
					var kinds = new HashSet<NormalType>();
					foreach (var sequence in sequences.Value.Nodes)
					{
						var fields = sequence.Value.Value?.Split(',', StringSplitOptions.RemoveEmptyEntries);
						var file = fields?.Length > 0 ? fields[0].Trim() : image;
						if (!files.Add(file) || normalsOf(file) is not NormalType[] fileKinds)
							continue;

						drawn.Add(file);
						kinds.UnionWith(fileKinds);
					}

					if (kinds.Count != 1 || kinds.Contains(paletteKind))
						continue;

					var named = drawn.Count == 1 ? "voxel " + drawn[0] : "voxels " + string.Join(", ", drawn);
					emitError($"{actor.Name}: {LintText.TraitKey(voxels)} draws the {named}, whose normals are {kinds.First()}'s, "
						+ $"with the normals palette {voxels.NormalsPalette}, which is {paletteKind}'s.");
				}
			}
		}
	}
}
