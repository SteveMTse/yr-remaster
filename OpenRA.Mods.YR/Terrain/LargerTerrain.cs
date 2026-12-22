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
using System.Linq;
using OpenRA.FileSystem;
using OpenRA.Mods.Common.Terrain;

namespace OpenRA.Mods.YR.Terrain
{
	public class LargerTerrainLoader : ITerrainLoader
	{
		readonly ModData modData;

		public LargerTerrainLoader(ModData modData)
		{
			this.modData = modData;
		}

		public ITerrainInfo ParseTerrain(IReadOnlyFileSystem fileSystem, string path)
		{
			return new LargerTerrain(modData, fileSystem, path);
		}
	}

	/// <summary>A tileset that is drawn from larger files where the player chose them.</summary>
	public class LargerTerrain : DefaultTerrain
	{
		readonly ModData modData;

		public LargerTerrain(ModData modData, IReadOnlyFileSystem fileSystem, string path)
			: base(fileSystem, path)
		{
			this.modData = modData;
		}

		public override TileArtwork SelectArtwork(IReadOnlyFileSystem fileSystem)
		{
			var artwork = modData.Manifest.Get<WorldArtwork>().Selected(modData.ModFiles);
			return artwork == null ? base.SelectArtwork(fileSystem) : ArtworkFrom(artwork);
		}

		/// <summary>The tileset's files in a style, or its own if the style lacks any of them.</summary>
		public TileArtwork ArtworkFrom(LargerArtwork artwork)
		{
			// Larger tiles have finer edges than the game's own, so there would be gaps between the two.
			var missing = Templates.Values.Cast<DefaultTerrainTemplateInfo>()
				.SelectMany(template => template.Images.Concat(template.DepthImages ?? Array.Empty<string>()))
				.Distinct()
				.Count(image => artwork.Find(image) == null);
			if (missing == 0)
				return new LargerTiles(artwork);

			Log.Write("debug", $"The tileset {Id} is drawn from the game's own files, as {missing} of them have no larger artwork.");
			return new TileArtwork();
		}

		sealed class LargerTiles : TileArtwork
		{
			readonly LargerArtwork artwork;

			public LargerTiles(LargerArtwork artwork)
			{
				this.artwork = artwork;
			}

			public override int Resolution => artwork.Resolution;
			public override string Filename(string image) { return artwork.Find(image); }
		}
	}
}
