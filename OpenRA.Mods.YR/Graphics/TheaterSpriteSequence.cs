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
using OpenRA.Graphics;
using OpenRA.Mods.Common.Graphics;

namespace OpenRA.Mods.YR.Graphics
{
	public class TheaterSpriteSequenceLoader : DefaultSpriteSequenceLoader
	{
		public TheaterSpriteSequenceLoader(ModData modData)
			: base(modData) { }

		public override ISpriteSequence CreateSequence(
			ModData modData, string tileset, SpriteCache cache, string image, string sequence, MiniYaml data, MiniYaml defaults)
		{
			return new TheaterSpriteSequence(cache, this, image, sequence, data, defaults);
		}
	}

	[Desc("A sequence whose files differ by tileset, as TilesetSpecificSpriteSequence. For a theater of Yuri's Revenge that",
		"TilesetFilenames doesn't name, the file is found by the original's own rule, from the name of the urban one's.",
		"One that sets SteppedAlphaFade fades out as the original's translucent animations do.")]
	public class TheaterSpriteSequence : TilesetSpecificSpriteSequence
	{
		const string Key = "TilesetFilenames";

		// The original's translucent animations get a quarter more see-through with each quarter of their frames.
		const int FadeSteps = 4;

		// The importer can't give an Alpha for each frame instead, as it doesn't know how many frames a file has.
		[Desc("Fade the sequence out in steps, as the original's translucent animations do: each frame is as see-through as",
			"the quarter of the sequence that it begins in, opaque in the first and a quarter more see-through in each after it.",
			"Cannot be used with Alpha, AlphaFade or Reverses.")]
		protected static readonly SpriteSequenceField<bool> SteppedAlphaFade = new(nameof(SteppedAlphaFade), false);

		readonly bool steppedAlphaFade;

		public TheaterSpriteSequence(SpriteCache cache, ISpriteSequenceLoader loader, string image, string sequence, MiniYaml data, MiniYaml defaults)
			: base(cache, loader, image, sequence, data, defaults)
		{
			steppedAlphaFade = LoadField(SteppedAlphaFade, data, defaults, out var location);
			if (steppedAlphaFade && (alpha != null || alphaFade || reverses))
				throw new YamlException(
					$"{location}: {SteppedAlphaFade.Key} cannot be used with {Alpha.Key}, {AlphaFade.Key} or {Reverses.Key}.");
		}

		public override float GetAlpha(int frame)
		{
			return steppedAlphaFade ? SteppedAlpha(frame, length.Value) : base.GetAlpha(frame);
		}

		/// <summary>How opaque a frame of a stepped fade is drawn, of a sequence with <paramref name="length"/> frames.</summary>
		public static float SteppedAlpha(int frame, int length)
		{
			return 1f - (float)(frame * FadeSteps / length) / FadeSteps;
		}

		protected override IEnumerable<ReservationInfo> ParseFilenames(ModData modData, string tileset, int[] frames, MiniYaml data, MiniYaml defaults)
		{
			return base.ParseFilenames(modData, tileset, frames, Named(modData, tileset, data), Named(modData, tileset, defaults));
		}

		protected override IEnumerable<ReservationInfo> ParseCombineFilenames(ModData modData, string tileset, int[] frames, MiniYaml data)
		{
			return base.ParseCombineFilenames(modData, tileset, frames, Named(modData, tileset, data));
		}

		/// <summary>The node with a file for the tileset, if it names files for others.</summary>
		static MiniYaml Named(ModData modData, string tileset, MiniYaml yaml)
		{
			var named = yaml.NodeWithKeyOrDefault(Key);
			var file = TheaterFiles.ForUnnamed(named?.Value, tileset, modData.DefaultFileSystem.Exists);
			if (file == null)
				return yaml;

			var files = named.Value.WithNodesAppended(new[] { new MiniYamlNode(tileset, file) });
			return yaml.WithNodes(yaml.Nodes.Select(node => node == named ? node.WithValue(files) : node));
		}
	}

	/// <summary>How the original names the files of its theaters.</summary>
	public static class TheaterFiles
	{
		/// <summary>The theater that those of Yuri's Revenge take after.</summary>
		public const string Urban = "URBAN";

		const char Generic = 'g';

		// The second letter of a building's file, and the extension of a tree's, in each theater that upstream doesn't have.
		static readonly Dictionary<string, (char Letter, string Extension)> Theaters = new()
		{
			{ "NEWURBAN", ('n', ".ubn") },
			{ "DESERT", ('d', ".des") },
			{ "LUNAR", ('l', ".lun") }
		};

		/// <summary>
		/// The file that a sequence's TilesetFilenames gives a theater that it doesn't name, from the urban one's. Null where
		/// there are none, where they name the theater or no urban file, and for a theater that upstream has.
		/// </summary>
		public static string ForUnnamed(MiniYaml tilesetFilenames, string tileset, Predicate<string> exists)
		{
			if (tilesetFilenames == null || tilesetFilenames.NodeWithKeyOrDefault(tileset) != null)
				return null;

			var urban = tilesetFilenames.NodeWithKeyOrDefault(Urban);
			return urban == null ? null : Find(urban.Value.Value, tileset, exists);
		}

		/// <summary>
		/// The file that a theater has where the urban one has `urban`: the one with its own letter or extension; else the one
		/// that serves every theater; else the urban one. Null for a theater that upstream has.
		/// </summary>
		public static string Find(string urban, string tileset, Predicate<string> exists)
		{
			if (!Theaters.TryGetValue(tileset, out var theater))
				return null;

			var names = Path.GetExtension(urban) == ".shp"
				? new[] { WithLetter(urban, theater.Letter), WithLetter(urban, Generic) }
				: new[] { Path.ChangeExtension(urban, theater.Extension) };

			return Array.Find(names, exists) ?? urban;
		}

		static string WithLetter(string file, char letter)
		{
			return $"{file[0]}{letter}{file[2..]}";
		}
	}
}
