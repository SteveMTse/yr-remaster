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
using System.Text.Json;
using OpenRA.Mods.Common.Terrain;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.UtilityCommands
{
	public sealed class ListArtPalettesCommand : IUtilityCommand
	{
		string IUtilityCommand.Name => "--list-art-palettes";

		bool IUtilityCommand.ValidateArguments(string[] args) { return args.Length == 1; }

		[Desc("Print as JSON which palettes each art file is drawn in, for tools/art: the palettes' files, and every use of " +
			"an art file that the rules and the tilesets make, with where the next piece of a high bridge's deck is drawn.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			// The rules need the mod's own loaders, which the engine keeps in one place.
			var modData = Game.ModData = utility.ModData;
			var rules = modData.DefaultRules;
			var sequences = MiniYaml.Load(modData.DefaultFileSystem, modData.Manifest.Sequences, null);

			var grid = modData.Manifest.Get<MapGrid>();
			var deckSteps = ArtPalettes.DeckSteps(grid.Type, grid.TileSize, HighBridgeDecks.Pieces.Values);

			var uses = ArtPalettes.Uses(rules.Actors.Values.ToList(), rules.Weapons.Values, sequences,
				new ArtTilesets(modData.DefaultTerrainInfo.Keys.ToList(), modData.DefaultFileSystem.Exists), deckSteps)
				.Concat(modData.DefaultTerrainInfo.Values.Cast<DefaultTerrain>().SelectMany(ArtPalettes.Uses));

			var world = MiniYaml.Load(modData.DefaultFileSystem, modData.Manifest.Rules, null)
				.First(actor => actor.Key.Equals("world", StringComparison.OrdinalIgnoreCase)).Value;

			var listing = new
			{
				palettes = ArtPalettes.Palettes(world).ToDictionary(group => group.Key, group => group),
				uses,
			};

			Console.WriteLine(JsonSerializer.Serialize(listing, new JsonSerializerOptions { WriteIndented = true }));
		}
	}
}
