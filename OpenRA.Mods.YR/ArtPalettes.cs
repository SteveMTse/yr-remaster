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
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.Common.Terrain;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Radar;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.YR.Graphics;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR
{
	/// <summary>A palette as one theatre has it: its file, and what the engine gives a meaning of its own.</summary>
	public sealed record TheatrePalette(string Tileset, string Filename, int[] Shadow, int[] PlayerColor);

	/// <summary>A file that a sequence is drawn from in a theatre, and the frames of it that are drawn, or null for all.</summary>
	public sealed record ArtFile(string Tileset, string Filename, int[] Frames);

	/// <summary>
	/// The tilesets to list files for, and whether the mod has a file, which decides the file of a theater that a sequence
	/// doesn't name.
	/// </summary>
	public sealed record ArtTilesets(IReadOnlyCollection<string> Names, Predicate<string> Exists);

	/// <summary>
	/// Something that is drawn from a file: which file, which frames of it or null for all, in which theatre, and in which
	/// palette, or in none that the rules name. <paramref name="IsBody"/> tells what belongs to a unit or a building from
	/// the effects, icons and scenery around them, and <paramref name="IsJoined"/> what meets its neighbours edge to edge,
	/// as walls and bridges do. Of joined art that a deck repeats from cell to cell, <paramref name="DeckStep"/> tells where
	/// the next piece of the deck is drawn from it.
	/// </summary>
	public sealed record ArtUse(
		string Filename, int[] Frames, string Tileset, string Image, string Sequence, string Palette, bool IsBody, bool IsJoined,
		PixelStep DeckStep = null);

	/// <summary>A step on the screen, in the classic art's pixels: to the right and down.</summary>
	public sealed record PixelStep(int X, int Y);

	/// <summary>
	/// Finds out from a mod's rules which palettes each of its art files is drawn in. The sequences don't say it: a palette
	/// is named by whatever plays the sequence. For the HD batch it also gives where the next piece of a high bridge's deck
	/// is drawn.
	/// </summary>
	public sealed class ArtPalettes
	{
		const string PaletteSuffix = "Palette";

		// The terrain whose colour the radar gives a bridge's pieces.
		const string BridgeTerrain = "Bridge";

		// The traits of the actors that make up walls, gates and low bridges, named and not referred to, as the engine keeps
		// some of them to itself. A high bridge's pieces have none of them (IsBridgePiece).
		public static readonly IReadOnlyCollection<string> JoinedBodies = new[]
		{
			"WithWallSpriteBodyInfo", "WithGateSpriteBodyInfo", "WithBridgeSpriteBodyInfo", "WithDeadBridgeSpriteBodyInfo",
			"BridgePlaceholderInfo", "BridgeInfo", "GroundLevelBridgeInfo",
		};

		// The sequence fields whose names don't tell which palette fields go with them, by the class that declares them.
		public static readonly IReadOnlyDictionary<(string Class, string Sequence), string[]> OddPaletteFields =
			new Dictionary<(string, string), string[]>
			{
				{ ("SupportPowerInfo", "ClockSequence"), new[] { "BeaconPosterPalette" } },
				{ ("WithDeathAnimationInfo", "FallbackSequence"), new[] { "DeathSequencePalette" } },
				{ ("ChronoshiftPowerInfo", "ValidFootprintSequence"), new[] { "IconPalette" } },
				{ ("ChronoshiftPowerInfo", "InvalidFootprintSequence"), new[] { "IconPalette" } },
				{ ("ChronoshiftPowerInfo", "SourceFootprintSequence"), new[] { "TargetOverlayPalette", "IconPalette" } },
			};

		// The sequence fields that the engine draws in a palette of its own choosing, whatever the fields say.
		public static readonly IReadOnlyDictionary<(string Class, string Sequence), string> FixedPalettes =
			new Dictionary<(string, string), string>
			{
				{
					(nameof(GrantExternalConditionPowerInfo), nameof(GrantExternalConditionPowerInfo.FootprintSequence)),
					TileSet.TerrainPaletteInternalName
				},
			};

		// The sequence fields whose palette a trait of another actor names, the one that draws them: a garrisoned building draws
		// the muzzle flashes of the soldiers inside, of the image that they name. Where no actor has that trait, nothing does.
		// Such a drawer draws only an image that the field's holder names, never the holder's own.
		public static readonly IReadOnlyDictionary<(string Class, string Sequence), (string Class, string Field)>
			OthersPalettes = new Dictionary<(string, string), (string, string)>
			{
				{
					(nameof(GarrisonerInfo), nameof(GarrisonerInfo.MuzzleSequence)),
					(nameof(AttackFromGarrisonInfo), nameof(AttackFromGarrisonInfo.MuzzlePalette))
				},
			};

		// The sequence fields of the engine's that lack the mark that such fields have elsewhere, with the fields of the same
		// class that name their image and their palette.
		public static readonly IReadOnlyDictionary<(string Class, string Sequence), (string Image, string Palette)>
			UnmarkedFields = new Dictionary<(string, string), (string, string)>
			{
				{
					(nameof(OrderEffectsInfo), nameof(OrderEffectsInfo.TerrainFlashSequence)),
					(nameof(OrderEffectsInfo.TerrainFlashImage), nameof(OrderEffectsInfo.TerrainFlashPalette))
				},
			};

		// The sequences that the engine draws by names written in its code, by the palette field that it draws them in.
		public static readonly IReadOnlyDictionary<(string Class, string Palette), (string Image, CodedName[] Sequences)>
			CodedSequences = new Dictionary<(string, string), (string, CodedName[])>
			{
				{
					(nameof(FootprintPlaceBuildingPreviewInfo), nameof(FootprintPlaceBuildingPreviewInfo.Palette)),
					("overlay", new[]
					{
						new CodedName("build-valid", ByTileset: true),
						new CodedName("build-invalid", ByTileset: false),
					})
				},
			};

		// The sequence fields whose sequence the engine draws by the tileset's own name where the image has one, as
		// target-valid-snow in SNOW, and by the field's own value elsewhere, by the class that declares them.
		public static readonly IReadOnlyCollection<(string Class, string Sequence)> TilesetSequences = new[]
		{
			("ChronoshiftPowerInfo", "ValidFootprintSequence"),
		};

		// The sequence fields that the engine draws in the palette of the actor's own sprites, whatever its other fields say.
		public static readonly IReadOnlyCollection<(string Class, string Sequence)> OwnersPalettes = new[]
		{
			(nameof(SequencePlaceBuildingPreviewInfo), nameof(SequencePlaceBuildingPreviewInfo.Sequence)),
		};

		// The traits that name a sequence without drawing it: this one counts its facings. Rubble has it from ^SpriteActor, and
		// would count as drawing the whole building.
		public static readonly IReadOnlyCollection<string> Readers = new[] { "QuantizeFacingsFromSequenceInfo" };

		readonly Dictionary<string, Dictionary<string, List<ArtFile>>> images;
		readonly IReadOnlyCollection<string> tilesetNames;
		readonly string[] factions;
		readonly ILookup<(string Class, string Sequence), string> palettesOfDrawers;
		readonly IReadOnlyDictionary<string, PixelStep> deckSteps;
		readonly HashSet<ArtUse> uses = new();

		ArtPalettes(
			Dictionary<string, Dictionary<string, List<ArtFile>>> images, IReadOnlyCollection<string> tilesetNames,
			string[] factions, IEnumerable<ActorInfo> actors, IReadOnlyDictionary<string, PixelStep> deckSteps)
		{
			this.images = images;
			this.tilesetNames = tilesetNames;
			this.factions = factions;
			this.deckSteps = deckSteps;
			var traits = actors.SelectMany(actor => actor.TraitInfos<TraitInfo>()).ToArray();
			palettesOfDrawers = OthersPalettes
				.SelectMany(odd => traits
					.Select(trait => (Trait: trait, Field: trait.GetType().GetField(odd.Value.Field)))
					.Where(drawer => drawer.Field?.DeclaringType.Name == odd.Value.Class)
					.Select(drawer => (odd.Key, Palette: (string)drawer.Field.GetValue(drawer.Trait))))
				.Distinct()
				.ToLookup(drawn => drawn.Key, drawn => drawn.Palette);
		}

		/// <summary>
		/// Every use that the rules make of an art file, by the nodes of the mod's sequence files with inheritance resolved.
		/// <paramref name="deckSteps"/> has, for each actor whose art a deck repeats from cell to cell, where the next piece
		/// of the deck is drawn.
		/// </summary>
		public static IReadOnlyCollection<ArtUse> Uses(
			IReadOnlyCollection<ActorInfo> actors, IEnumerable<WeaponInfo> weapons, IEnumerable<MiniYamlNode> sequences,
			ArtTilesets tilesets, IReadOnlyDictionary<string, PixelStep> deckSteps = null)
		{
			var images = sequences
				.Where(image => !image.Key.StartsWith(ActorInfo.AbstractActorPrefix))
				.ToDictionary(image => image.Key.ToLowerInvariant(), image => FilesBySequence(image.Value, tilesets));

			var factions = actors.SelectMany(actor => actor.TraitInfos<FactionInfo>()).Select(f => f.InternalName).ToArray();
			var palettes = new ArtPalettes(images, tilesets.Names, factions, actors, deckSteps ?? new Dictionary<string, PixelStep>());
			var owners = actors.Select(actor => (Actor: actor, Owner: palettes.OwnerOf(actor))).ToArray();
			foreach (var (actor, owner) in owners)
				foreach (var trait in actor.TraitInfos<TraitInfo>())
					palettes.AddHolder(trait, owner);

			var nameless = new Owner(Array.Empty<string>(), null, false, false);
			foreach (var weapon in weapons)
				foreach (var part in weapon.Warheads.Cast<object>().Append(weapon.Projectile).Where(part => part != null))
					palettes.AddHolder(part, nameless);

			// The sequences for a damaged building and the like are played in place of those that a trait names, damaged-idle for
			// idle, and so in their palettes. Any other may be played by every actor with that image, unless the rules say
			// already in which palette those frames are drawn. What is left is drawn by nothing that the rules name.
			var named = palettes.uses.ToLookup(use => use.Image);
			var drawn = palettes.uses.Where(use => use.Palette != null).ToLookup(use => (use.Tileset, use.Filename), use => use.Frames);
			bool IsDrawn(ArtFile file) => drawn[(file.Tileset, file.Filename)]
				.Any(frames => frames == null || (file.Frames != null && file.Frames.All(frames.Contains)));

			var unnamed = images.SelectMany(image => image.Value.Keys.Select(sequence => (Image: image.Key, Sequence: sequence)))
				.Except(palettes.uses.Select(use => (use.Image, use.Sequence)))
				.ToArray();
			foreach (var (image, sequence) in unnamed)
			{
				var players = named[image].Where(use => sequence.EndsWith("-" + use.Sequence, StringComparison.Ordinal))
					.Select(use => new Owner(Array.Empty<string>(), use.Palette, use.IsBody, use.IsJoined, use.DeckStep)).Distinct().ToArray();
				foreach (var player in players)
					palettes.Add(image, sequence, player);

				if (players.Length > 0)
					continue;

				var files = images[image][sequence].Where(file => !IsDrawn(file)).ToArray();
				foreach (var owner in owners.Select(o => o.Owner).Where(o => o.Images.Contains(image)).DefaultIfEmpty(nameless))
					palettes.Add(image, sequence, files, owner);
			}

			return palettes.uses;
		}

		/// <summary>The uses that a tileset's templates make of their files, but for those with depths, which have no colours.</summary>
		public static IEnumerable<ArtUse> Uses(DefaultTerrain terrain)
		{
			return terrain.Templates.Values.Cast<DefaultTerrainTemplateInfo>().SelectMany(template => template.Images.Select(
				image => new ArtUse(image, null, terrain.Id, null, null, template.Palette ?? terrain.Palette, false, false)));
		}

		/// <summary>Each palette that the world actor makes from a file, by name.</summary>
		/// <param name="world">The world actor's node of the mod's rules, with inheritance resolved.</param>
		public static ILookup<string, TheatrePalette> Palettes(MiniYaml world)
		{
			var files = TraitsOf(world, "PaletteFromFile").ToLookup(p => p["Name"], p => new TheatrePalette(
				p.GetValueOrDefault("Tileset"), p["Filename"], Entries(p, "ShadowIndex"), Array.Empty<int>()));

			// Copies of one of these, some with the player's colour.
			var copies = TraitsOf(world, "PlayerColorPalette", "PaletteFromPaletteWithAlpha")
				.SelectMany(copy => files[copy["BasePalette"]].Select(palette => (
					Name: copy.GetValueOrDefault("Name") ?? copy.GetValueOrDefault("BaseName", "player"),
					Palette: palette with { PlayerColor = Entries(copy, "RemapIndex") })))
				.ToArray();

			// The players' palettes have the name of the one that they are made from.
			var recoloured = copies.Select(copy => copy.Name).ToHashSet();
			return files.Where(file => !recoloured.Contains(file.Key))
				.SelectMany(file => file.Select(palette => (Name: file.Key, Palette: palette)))
				.Concat(copies)
				.ToLookup(palette => palette.Name, palette => palette.Palette);
		}

		static IEnumerable<Dictionary<string, string>> TraitsOf(MiniYaml actor, params string[] names)
		{
			return actor.Nodes.Where(trait => names.Contains(trait.Key.Split('@')[0]))
				.Select(trait => trait.Value.Nodes.ToDictionary(field => field.Key, field => field.Value.Value));
		}

		static int[] Entries(Dictionary<string, string> fields, string name)
		{
			return fields.TryGetValue(name, out var entries) ? FieldLoader.GetValue<int[]>(name, entries) : Array.Empty<int>();
		}

		/// <summary>The files that each of an image's sequences is drawn from, and the theatre that each is for.</summary>
		public static Dictionary<string, List<ArtFile>> FilesBySequence(
			MiniYaml image, ArtTilesets tilesets)
		{
			var defaults = image.NodeWithKeyOrDefault("Defaults")?.Value;
			return image.Nodes.Where(sequence => sequence.Key != "Defaults")
				.ToDictionary(sequence => sequence.Key, sequence => FilesOf(sequence.Value, defaults, tilesets));
		}

		static List<ArtFile> FilesOf(
			MiniYaml sequence, MiniYaml defaults, ArtTilesets tilesets)
		{
			// The parts of a combined sequence have no defaults.
			var combined = sequence.NodeWithKeyOrDefault("Combine")?.Value.Nodes.Select(part => part.Value);

			var files = new List<ArtFile>();
			foreach (var part in combined ?? new[] { sequence })
			{
				MiniYaml Field(string key) =>
					(part.NodeWithKeyOrDefault(key) ?? (combined == null ? defaults?.NodeWithKeyOrDefault(key) : null))?.Value;

				if (Field("FilenamePattern") != null || Field("TilesetFilenamesPattern") != null)
					throw new NotSupportedException("Sequences that name their files by a pattern can't be listed yet.");

				var frames = combined == null ? LargerSpriteSequence.FramesOf(part, defaults) : LargerSpriteSequence.FramesOfPart(part);
				var tilesetFilenames = Field("TilesetFilenames");
				foreach (var tileset in tilesets.Names)
				{
					// As TheaterSpriteSequence draws them.
					var filename = tilesetFilenames?.NodeWithKeyOrDefault(tileset)?.Value.Value
						?? TheaterFiles.ForUnnamed(tilesetFilenames, tileset, tilesets.Exists)
						?? Field("Filename")?.Value;
					if (!string.IsNullOrEmpty(filename))
						files.Add(new ArtFile(tileset, filename, frames));
				}
			}

			return files;
		}

		/// <summary>
		/// The one of a class's palette fields that goes with its field <paramref name="sequence"/>, or null: the one whose
		/// name without "Palette" is the longest start of the other's, as in DeathSequence and DeathSequencePalette, or in
		/// TrailSequences and TrailPalette. Or else it is named like the field with the sequence's image, as EffectPalette is
		/// for a CloakEffectSequence of the EffectImage. A field called just Palette goes with all that have none of their own.
		/// </summary>
		public static string PaletteFieldOf(string sequence, string image, IReadOnlyCollection<string> paletteFields)
		{
			string NamedLike(string other) => paletteFields
				.Where(field => field != PaletteSuffix && field.EndsWith(PaletteSuffix, StringComparison.Ordinal)
					&& other.StartsWith(field[..^PaletteSuffix.Length], StringComparison.Ordinal))
				.MaxByOrDefault(field => field.Length);

			return NamedLike(sequence) ?? NamedLike(image ?? "") ?? paletteFields.FirstOrDefault(field => field == PaletteSuffix);
		}

		Owner OwnerOf(ActorInfo actor)
		{
			var body = actor.TraitInfoOrDefault<RenderSpritesInfo>();
			var own = body == null
				? Array.Empty<string>()
				: factions.Prepend(null).Select(faction => body.GetImage(actor, faction).ToLowerInvariant()).Distinct().ToArray();

			var isJoined = actor.TraitInfos<TraitInfo>().Any(trait => JoinedBodies.Contains(trait.GetType().Name)) || IsBridgePiece(actor);
			return new Owner(
				own,
				body == null ? null : body.Palette ?? body.PlayerPalette,
				actor.HasTraitInfo<MobileInfo>() || actor.HasTraitInfo<AircraftInfo>() || actor.HasTraitInfo<BuildingInfo>(),
				isJoined,
				isJoined && deckSteps.TryGetValue(actor.Name, out var step) ? step : null);
		}

		/// <summary>
		/// Where the next piece of each of <paramref name="pieces"/>' decks is drawn from it, in pixels, by its actor, on a map
		/// grid of the type <paramref name="gridType"/> with tiles of <paramref name="tileSize"/>.
		/// </summary>
		public static IReadOnlyDictionary<string, PixelStep> DeckSteps(MapGridType gridType, Size tileSize, IEnumerable<HighBridgePiece> pieces)
		{
			// The batch has each piece of a deck drawn over the one before, as the engine draws them on an isometric grid,
			// where a cell on along either axis lies further along the world's y, by which the engine orders what it draws.
			// With the depth buffer, the next piece still wins: where two pieces overlap their pixels get the same depth, as
			// their sequences ramp it by one (ZRamp), and both renderers let the later of two equal depths through.
			// Only that grid gets steps: no mod of ours has a rectangular one, which would draw a deck along x in no set order.
			if (gridType != MapGridType.RectangularIsometric)
				return new Dictionary<string, PixelStep>();

			return pieces.Distinct().ToDictionary(piece => piece.Actor, piece => StepOf(tileSize, HighBridgeDecks.Along(piece.Way)));
		}

		/// <summary>
		/// Where the art of a cell's neighbour <paramref name="cells"/> away is drawn from the cell's, in pixels, on an
		/// isometric grid with tiles of <paramref name="tileSize"/>.
		/// </summary>
		public static PixelStep StepOf(Size tileSize, CVec cells)
		{
			// As Map.CenterOfCell places cells and WorldRenderer.ScreenPosition draws them: a cell's neighbour along x lies
			// half a tile right and half a tile down, and one along y half a tile left and half down.
			return new PixelStep((cells.X - cells.Y) * tileSize.Width / 2, (cells.X + cells.Y) * tileSize.Height / 2);
		}

		// A high bridge's pieces have no trait of a bridge, though upstream's template for them shares its name with the map
		// world's trait that marks the deck's cells. The rules say what the pieces are by their radar colour, the bridge's
		// terrain, as they say it of a low bridge's ramps (D-167).
		internal static bool IsBridgePiece(ActorInfo actor)
		{
			return actor.TraitInfos<RadarColorFromTerrainInfo>().Any(radar => radar.Terrain == BridgeTerrain);
		}

		void AddHolder(object holder, Owner owner)
		{
			if (Readers.Contains(holder.GetType().Name))
				return;

			// Whatever sequences this image has are the smudges.
			if (holder is SmudgeLayerInfo smudges && images.TryGetValue(smudges.Sequence.ToLowerInvariant(), out var kinds))
				foreach (var kind in kinds.Keys)
					Add(smudges.Sequence.ToLowerInvariant(), kind, new Owner(Array.Empty<string>(), smudges.Palette, false, false));

			var fields = Utility.GetFields(holder.GetType()).ToArray();
			foreach (var field in fields)
			{
				if (IsDictionaryOfHolders(field.FieldType))
					foreach (var inner in ((IDictionary)field.GetValue(holder))?.Values ?? Array.Empty<object>())
						AddHolder(inner, owner);

				var key = (field.DeclaringType.Name, field.Name);
				if (CodedSequences.TryGetValue(key, out var coded))
				{
					var drawer = DrawerOf(owner, false, false, (string)field.GetValue(holder));
					foreach (var name in coded.Sequences)
						AddNamed(coded.Image, name.Name, name.ByTileset ? NameLookup.ByTileset : NameLookup.Exact, drawer);
				}

				var unmarkedImage = UnmarkedFields.GetValueOrDefault(key).Image;
				var reference = Utility.GetCustomAttributes<SequenceReferenceAttribute>(field, true).FirstOrDefault()
					?? (unmarkedImage == null ? null : new SequenceReferenceAttribute(unmarkedImage));
				if (reference == null)
					continue;

				// An overlay without an image has the actor's. A weapon's effect without one, which has no actor, isn't drawn.
				var named = string.IsNullOrEmpty(reference.ImageReference)
					? null
					: (string)fields.First(f => f.Name == reference.ImageReference).GetValue(holder);
				var isOwn = string.IsNullOrEmpty(named);

				// The actors that draw what OthersPalettes lists draw only the images that its holders name.
				if (isOwn && OthersPalettes.ContainsKey(key))
					continue;

				var played = isOwn ? owner.Images : new[] { named };
				var drawsBody = holder is WithSpriteBodyInfo;
				var drawers = PalettesOf(holder, fields, key, reference.ImageReference, owner.Palette)
					.Select(palette => DrawerOf(owner, isOwn, drawsBody, palette))
					.ToArray();
				var (names, arePrefixes) = NamesIn(holder, field, reference);
				var lookup = TilesetSequences.Contains(key) ? NameLookup.ByTileset : arePrefixes ? NameLookup.Prefix : NameLookup.Exact;
				foreach (var image in played.Select(image => image.ToLowerInvariant()))
					foreach (var name in names.Where(name => !string.IsNullOrEmpty(name)))
						foreach (var drawer in drawers)
							AddNamed(image, name, lookup, drawer);
			}
		}

		/// <summary>
		/// The palettes that the sequences of the field <paramref name="key"/> names are drawn in: the one that the engine
		/// chooses for them, or <paramref name="ownersPalette"/>, the palette of the actor's own sprites, or those of the
		/// actors that draw them, or else those that the holder's palette fields name, where <paramref name="ownersPalette"/>
		/// stands for a palette field that names none. <paramref name="imageField"/> is the field that names their image.
		/// </summary>
		IEnumerable<string> PalettesOf(
			object holder, FieldInfo[] fields, (string Class, string Sequence) key, string imageField, string ownersPalette)
		{
			if (FixedPalettes.TryGetValue(key, out var chosen))
				return new[] { chosen };

			if (OwnersPalettes.Contains(key))
				return new[] { ownersPalette };

			if (OthersPalettes.ContainsKey(key))
				return palettesOfDrawers[key];

			string PaletteIn(string name) =>
				(string)fields.FirstOrDefault(f => f.Name == name)?.GetValue(holder) ?? ownersPalette;
			if (OddPaletteFields.TryGetValue(key, out var odd))
				return odd.Select(PaletteIn);

			var paletteFields = fields.Where(Utility.HasAttribute<PaletteReferenceAttribute>).Select(f => f.Name).ToArray();
			return new[]
			{
				PaletteIn(UnmarkedFields.TryGetValue(key, out var unmarked)
					? unmarked.Palette
					: PaletteFieldOf(key.Sequence, imageField, paletteFields))
			};
		}

		/// <summary>The sequences that a field names, or what their names start with.</summary>
		static (IEnumerable<string> Names, bool ArePrefixes) NamesIn(object holder, FieldInfo field, SequenceReferenceAttribute reference)
		{
			// An actor has one of these traits for each palette that its deaths are drawn in, so the prefix alone would mix them up.
			if (holder is WithDeathAnimationInfo death && field.Name == nameof(death.DeathSequence))
				return (death.UseDeathTypeSuffix
					? death.DeathTypes.Values.SelectMany(suffixes => suffixes).Select(suffix => death.DeathSequence + suffix)
					: new[] { death.DeathSequence }, false);

			return (LintExts.GetFieldValues(holder, field, reference.DictionaryReference) ?? Enumerable.Empty<string>(), reference.Prefix);
		}

		static bool IsDictionaryOfHolders(Type type)
		{
			return typeof(IDictionary).IsAssignableFrom(type) && type.IsGenericType
				&& type.GenericTypeArguments[1].GetFields().Any(Utility.HasAttribute<SequenceReferenceAttribute>);
		}

		/// <summary>
		/// Adds what <paramref name="drawer"/> draws by the name <paramref name="name"/> of a sequence of an image. Where
		/// the engine looks it up by tileset, that is in each tileset the sequence named with the tileset's name appended,
		/// as build-valid-snow in SNOW, if the image has it, or else the named one, each with that tileset's files alone;
		/// nothing in a tileset where the image has neither. Otherwise it is every sequence whose name starts with a prefix,
		/// or the one so named.
		/// </summary>
		void AddNamed(string image, string name, NameLookup lookup, Owner drawer)
		{
			if (!images.TryGetValue(image, out var sequences))
				return;

			switch (lookup)
			{
				case NameLookup.ByTileset:
					foreach (var tileset in tilesetNames)
					{
						var own = $"{name}-{tileset.ToLowerInvariant()}";
						var sequence = sequences.ContainsKey(own) ? own : name;
						if (sequences.TryGetValue(sequence, out var files))
							Add(image, sequence, files.Where(file => file.Tileset == tileset), drawer);
					}

					break;
				case NameLookup.Prefix:
					foreach (var sequence in sequences.Keys.Where(sequence => sequence.StartsWith(name, StringComparison.Ordinal)))
						Add(image, sequence, drawer);

					break;
				case NameLookup.Exact:
					if (sequences.ContainsKey(name))
						Add(image, name, drawer);

					break;
			}
		}

		/// <summary>
		/// What draws a trait's art in <paramref name="palette"/> for its actor <paramref name="owner"/>. Art of another image
		/// is neither part of the actor's body nor joined to its neighbours. Of the actor's own image, what is drawn in its
		/// own palette belongs to the body, but only what the body trait draws (<paramref name="drawsBody"/>) is joined, as
		/// a wall's sprites are: not, for example, its icon. A sequence that another trait has the body play, as a make
		/// animation, counts as that trait's.
		/// </summary>
		static Owner DrawerOf(Owner owner, bool isOwnImage, bool drawsBody, string palette)
		{
			if (!isOwnImage)
				return new Owner(Array.Empty<string>(), palette, false, false);

			var isJoined = owner.IsJoined && drawsBody;
			var deckStep = isJoined ? owner.DeckStep : null;
			return palette == owner.Palette
				? owner with { IsJoined = isJoined, DeckStep = deckStep }
				: owner with { Palette = palette, IsBody = false, IsJoined = isJoined, DeckStep = deckStep };
		}

		void Add(string image, string sequence, Owner owner)
		{
			Add(image, sequence, images[image][sequence], owner);
		}

		void Add(string image, string sequence, IEnumerable<ArtFile> files, Owner owner)
		{
			foreach (var (tileset, filename, frames) in files)
				uses.Add(new ArtUse(filename, frames, tileset, image, sequence, owner.Palette, owner.IsBody, owner.IsJoined, owner.DeckStep));
		}

		/// <summary>What the traits of an actor draw with unless they name something else.</summary>
		sealed record Owner(string[] Images, string Palette, bool IsBody, bool IsJoined, PixelStep DeckStep = null);

		/// <summary>How the engine finds the sequences that a name stands for.</summary>
		enum NameLookup { Exact, Prefix, ByTileset }

		/// <summary>
		/// A sequence that the engine names in its code, and whether it draws a tileset's own in its place where the image
		/// has one, as build-valid-snow in SNOW.
		/// </summary>
		public sealed record CodedName(string Name, bool ByTileset);
	}
}
