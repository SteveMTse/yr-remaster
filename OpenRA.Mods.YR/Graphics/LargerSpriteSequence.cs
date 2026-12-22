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
using OpenRA.Mods.Common.Graphics;

namespace OpenRA.Mods.YR.Graphics
{
	public class LargerSpriteSequenceLoader : TilesetSpecificSpriteSequenceLoader, ISpriteSequenceLoader
	{
		readonly ModData modData;
		readonly WorldArtwork worldArtwork;

		public LargerSpriteSequenceLoader(ModData modData)
			: base(modData)
		{
			this.modData = modData;
			worldArtwork = modData.Manifest.Get<WorldArtwork>();
		}

		// Sheets grow with the sprites on them, so that every frame fits as the game's own does.
		int ISpriteSequenceLoader.IndexedSheetSize =>
			IndexedSheetSize * (worldArtwork.Selected(modData.ModFiles)?.Resolution ?? 1);

		public override ISpriteSequence CreateSequence(
			ModData modData, string tileset, SpriteCache cache, string image, string sequence, MiniYaml data, MiniYaml defaults)
		{
			var artwork = worldArtwork.Selected(modData.ModFiles);
			return new LargerSpriteSequence(cache, this, artwork, image, sequence, data, defaults);
		}
	}

	[Desc("A sprite sequence that is drawn from larger files where the player chose them. It stays as large in the world.",
		"Its files are first found for the theater as TheaterSpriteSequence finds them.")]
	public class LargerSpriteSequence : TheaterSpriteSequence
	{
		readonly LargerArtwork artwork;
		readonly Map map;

		public LargerSpriteSequence(
			SpriteCache cache, ISpriteSequenceLoader loader, LargerArtwork artwork,
			string image, string sequence, MiniYaml data, MiniYaml defaults)
			: base(cache, loader, image, sequence, data, defaults)
		{
			this.artwork = artwork;
			map = cache.FileSystem as Map;
		}

		/// <summary>The frames of its file that a sequence is drawn from, or null for the whole file.</summary>
		public static int[] FramesOf(MiniYaml data, MiniYaml defaults)
		{
			if (LoadField<string>(Length.Key, null, data, defaults) == "*")
				return null;

			var length = LoadField(Length, data, defaults);
			var facings = LoadField(Facings, data, defaults);
			return CalculateFrameIndices(
				LoadField(Start, data, defaults), length, LoadField(Stride.Key, length, data, defaults), Math.Abs(facings),
				LoadField(Frames, data, defaults), LoadField(Transpose, data, defaults), facings < 0,
				LoadField(ShadowStart, data, defaults)).Distinct().OrderBy(frame => frame).ToArray();
		}

		/// <summary>The same for a part of a combined sequence, which may only choose its frames.</summary>
		public static int[] FramesOfPart(MiniYaml part)
		{
			return LoadField(Frames, part) ?? FramesOf(
				new MiniYaml("", part.Nodes.Where(field => field.Key == Start.Key || field.Key == Length.Key)), null);
		}

		protected override IEnumerable<ReservationInfo> ParseFilenames(
			ModData modData, string tileset, int[] frames, MiniYaml data, MiniYaml defaults)
		{
			return base.ParseFilenames(modData, tileset, frames, data, defaults).Select(Larger);
		}

		protected override IEnumerable<ReservationInfo> ParseCombineFilenames(
			ModData modData, string tileset, int[] frames, MiniYaml data)
		{
			return base.ParseCombineFilenames(modData, tileset, frames, data).Select(Larger);
		}

		ReservationInfo Larger(ReservationInfo file)
		{
			// A sequence without a file fails later on, with the place in the YAML that lacks it. And a file that the map brings
			// along isn't the one that was made larger.
			var larger = file.Filename == null || artwork == null || (map?.Package.Contains(file.Filename) ?? false)
				? null
				: artwork.Find(file.Filename);
			return larger == null
				? file
				: new ReservationInfo(larger, file.LoadFrames, file.Frames, file.Location, artwork.Resolution);
		}
	}
}
