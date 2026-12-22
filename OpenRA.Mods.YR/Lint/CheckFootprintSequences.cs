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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each tile the engine draws to show where a building, a chronoshift or a minefield may go is there in
	/// every tileset. The engine looks such a tile up by its name with the tileset's appended, as <c>build-valid-snow</c>,
	/// and by the bare name in a tileset that has none of its own. Its sequence check reads none of these names in full:
	/// a building's are written in the engine's code, the minelayer's fields have no mark, and the Chronosphere's is
	/// marked as a prefix. So an image with the tiles of some tilesets passes it, and the game throws as a player places
	/// a building in another: as in the three that Yuri's Revenge adds, which upstream's tiles don't name.
	/// </summary>
	public class CheckFootprintSequences : ILintPass, ILintMapPass
	{
		/// <summary>The image of the tiles of a building's preview and of a minefield, which the engine's code names.</summary>
		public const string Overlay = "overlay";

		/// <summary>
		/// The engine's Chronosphere power, whose class its assembly keeps to itself, so it is known by name. Its other tiles
		/// have the mark that the engine's check reads.
		/// </summary>
		public const string ChronoshiftPowerInfo = "OpenRA.Mods.Cnc.Traits.ChronoshiftPowerInfo";

		// The fields of the Chronosphere's power that name its image and the tile that it looks up by tileset.
		const string ChronoshiftImage = "FootprintImage";
		const string ChronoshiftValidTile = "ValidFootprintSequence";

		// The engine runs each sequences pass once for each tileset, with sequences whose names are the same in all of them,
		// and again for a map's own sequences, with the mod's rules: each of its findings would come once for each tileset,
		// and a map's sequences would be checked in tilesets that the map isn't played in. So the mod's rules and sequences
		// are checked here once, in every tileset.
		void ILintPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData)
		{
			var tilesets = modData.DefaultTerrainInfo.Keys.OrderBy(tileset => tileset, StringComparer.Ordinal).ToArray();
			using (var sequences = new SequenceSet(modData.DefaultFileSystem, modData, tilesets[0], null))
			{
				Run(emitError, modData.DefaultRules, sequences, tilesets);
			}
		}

		// A map with neither its own rules nor its own sequences plays with the mod's, which the pass above checks.
		void ILintMapPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Map map)
		{
			if (map.RuleDefinitions != null || map.SequenceDefinitions != null)
				Run(emitError, map.Rules, map.Sequences, new[] { map.Tileset });
		}

		static void Run(Action<string> emitError, Ruleset rules, SequenceSet sequences, IEnumerable<string> tilesets)
		{
			var images = sequences.Images.ToHashSet();
			Check(emitError, Lookups(rules.Actors.Values), tilesets, images.Contains, sequences.HasSequence);
		}

		/// <summary>
		/// The tiles that the traits of <paramref name="actors"/> have the engine look up, as the engine's
		/// <c>FootprintPlaceBuildingPreview.cs</c>, <c>ChronoshiftPower.cs</c> and <c>Minelayer.cs</c> (its trait and its
		/// order generator) do. A building's preview looks up the tile for the cells where the building can't go by the bare
		/// name alone.
		/// </summary>
		public static IEnumerable<TileLookup> Lookups(IEnumerable<ActorInfo> actors)
		{
			foreach (var actor in actors)
			{
				foreach (var preview in actor.TraitInfos<FootprintPlaceBuildingPreviewInfo>())
				{
					yield return new TileLookup(Overlay, "build-valid", true, TraitName(preview));
					yield return new TileLookup(Overlay, "build-invalid", false, TraitName(preview));
				}

				foreach (var minelayer in actor.TraitInfos<MinelayerInfo>())
				{
					yield return new TileLookup(Overlay, minelayer.TileValidName, true, TraitName(minelayer));
					yield return new TileLookup(Overlay, minelayer.TileUnknownName, true, TraitName(minelayer));
					yield return new TileLookup(Overlay, minelayer.TileInvalidName, true, TraitName(minelayer));
				}

				foreach (var power in actor.TraitInfos<SupportPowerInfo>())
				{
					var type = power.GetType();
					if (type.FullName != ChronoshiftPowerInfo)
						continue;

					var image = (string)type.GetField(ChronoshiftImage).GetValue(power);
					var sequence = (string)type.GetField(ChronoshiftValidTile).GetValue(power);
					yield return new TileLookup(image, sequence, true, TraitName(power));
				}
			}
		}

		/// <summary>
		/// Reports each tile among <paramref name="lookups"/> that some of <paramref name="tilesets"/> don't find, once,
		/// naming them and the traits that draw it. A tile that the engine looks up by tileset is found under the tileset's
		/// own name, as <c>build-valid-snow</c> in the tileset SNOW, or under its bare name; one that a trait looks up by the
		/// bare name alone only under that, whatever other traits do. <paramref name="hasImage"/> tells whether the
		/// sequences define an image at all, and <paramref name="hasSequence"/> whether an image, as the first argument, has
		/// a sequence, as the second.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<TileLookup> lookups, IEnumerable<string> tilesets,
			Func<string, bool> hasImage, Func<string, string, bool> hasSequence)
		{
			var allTilesets = tilesets.OrderBy(tileset => tileset, StringComparer.Ordinal).ToArray();
			var tiles = lookups
				.GroupBy(lookup => (lookup.Image, lookup.Sequence))
				.OrderBy(tile => tile.Key.Image, StringComparer.Ordinal)
				.ThenBy(tile => tile.Key.Sequence, StringComparer.Ordinal);
			foreach (var tile in tiles)
			{
				var (image, sequence) = tile.Key;

				// The engine's sequences throw when asked about an image that they don't define.
				if (!hasImage(image))
				{
					emitError($"Image `{image}` isn't defined, but its sequence `{sequence}` is drawn by {Drawers(tile)}.");
					continue;
				}

				if (hasSequence(image, sequence))
					continue;

				if (!tile.All(lookup => lookup.ByTileset))
				{
					emitError($"Image `{image}` lacks the sequence `{sequence}`, which is drawn in every tileset by {Drawers(tile)}.");
					continue;
				}

				var lacking = allTilesets.Where(tileset => !hasSequence(image, OwnName(sequence, tileset))).ToArray();
				if (lacking.Length > 0)
					emitError($"Image `{image}` has neither the sequence `{sequence}` nor a tileset's own, as "
						+ $"`{OwnName(sequence, lacking[0])}`, for {string.Join(", ", lacking)}; it is drawn by {Drawers(tile)}.");
			}
		}

		// As the engine names a tileset's own tile: by the tileset's id, in lower case.
		static string OwnName(string sequence, string tileset)
		{
			return $"{sequence}-{tileset.ToLowerInvariant()}";
		}

		// As rules name a trait: by its class's name without the suffix that the engine adds.
		static string TraitName(TraitInfo info)
		{
			var name = info.GetType().Name;
			return name.Remove(name.Length - "Info".Length);
		}

		static string Drawers(IEnumerable<TileLookup> lookups)
		{
			var traits = lookups.Select(lookup => lookup.Trait).Distinct().OrderBy(trait => trait, StringComparer.Ordinal).ToArray();
			return (traits.Length == 1 ? "trait " : "traits ") + string.Join(", ", traits.Select(trait => $"`{trait}`"));
		}
	}

	/// <summary>
	/// A tile that a trait has the engine look up: its image and sequence, whether the tileset's own is looked for first,
	/// and the trait, as rules name it.
	/// </summary>
	public sealed record TileLookup(string Image, string Sequence, bool ByTileset, string Trait);
}
