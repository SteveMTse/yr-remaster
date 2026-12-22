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
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.YR.Graphics;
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
	/// as walls and bridges do.
	/// </summary>
	public sealed record ArtUse(
		string Filename, int[] Frames, string Tileset, string Image, string Sequence, string Palette, bool IsBody, bool IsJoined);

	/// <summary>
	/// Finds out from a mod's rules which palettes each of its art files is drawn in. The sequences don't say it: a palette
	/// is named by whatever plays the sequence.
	/// </summary>
	public sealed class ArtPalettes
	{
		const string PaletteSuffix = "Palette";

		// What the actors that make up walls and bridges are drawn by. Most of these are the engine's own business.
		public static readonly IReadOnlyCollection<string> JoinedBodies = new[]
		{
			"WithWallSpriteBodyInfo", "WithGateSpriteBodyInfo", "WithBridgeSpriteBodyInfo", "WithDeadBridgeSpriteBodyInfo",
			"BridgePlaceholderInfo", "BridgeInfo", "GroundLevelBridgeInfo", "ElevatedBridgePlaceholderInfo",
		};

		// The sequence fields whose names don't tell which palette fields go with them, by the class that has them.
		public static readonly IReadOnlyDictionary<(string Class, string Sequence), string[]> OddPaletteFields =
			new Dictionary<(string, string), string[]>
			{
				{ ("SupportPowerInfo", "ClockSequence"), new[] { "BeaconPosterPalette" } },
				{ ("WithDeathAnimationInfo", "FallbackSequence"), new[] { "DeathSequencePalette" } },
				{ ("ChronoshiftPowerInfo", "ValidFootprintSequence"), new[] { "IconPalette" } },
				{ ("ChronoshiftPowerInfo", "InvalidFootprintSequence"), new[] { "IconPalette" } },
				{ ("ChronoshiftPowerInfo", "SourceFootprintSequence"), new[] { "TargetOverlayPalette", "IconPalette" } },
			};

		// The traits that name a sequence without drawing it: this one counts its facings. Rubble has it from ^SpriteActor, and
		// would count as drawing the whole building.
		public static readonly IReadOnlyCollection<string> Readers = new[] { "QuantizeFacingsFromSequenceInfo" };

		readonly Dictionary<string, Dictionary<string, List<ArtFile>>> images;
		readonly string[] factions;
		readonly HashSet<ArtUse> uses = new();

		ArtPalettes(Dictionary<string, Dictionary<string, List<ArtFile>>> images, string[] factions)
		{
			this.images = images;
			this.factions = factions;
		}

		/// <summary>
		/// Every use that the rules make of an art file, by the nodes of the mod's sequence files with inheritance resolved.
		/// </summary>
		public static IReadOnlyCollection<ArtUse> Uses(
			IReadOnlyCollection<ActorInfo> actors, IEnumerable<WeaponInfo> weapons, IEnumerable<MiniYamlNode> sequences,
			ArtTilesets tilesets)
		{
			var images = sequences
				.Where(image => !image.Key.StartsWith(ActorInfo.AbstractActorPrefix))
				.ToDictionary(image => image.Key.ToLowerInvariant(), image => FilesBySequence(image.Value, tilesets));

			var factions = actors.SelectMany(actor => actor.TraitInfos<FactionInfo>()).Select(f => f.InternalName).ToArray();
			var palettes = new ArtPalettes(images, factions);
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
					.Select(use => new Owner(Array.Empty<string>(), use.Palette, use.IsBody, use.IsJoined)).Distinct().ToArray();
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

			return new Owner(
				own,
				body == null ? null : body.Palette ?? body.PlayerPalette,
				actor.HasTraitInfo<MobileInfo>() || actor.HasTraitInfo<AircraftInfo>() || actor.HasTraitInfo<BuildingInfo>(),
				actor.TraitInfos<TraitInfo>().Any(trait => JoinedBodies.Contains(trait.GetType().Name)));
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
			var paletteFields = fields.Where(Utility.HasAttribute<PaletteReferenceAttribute>).Select(field => field.Name).ToArray();
			foreach (var field in fields)
			{
				if (IsDictionaryOfHolders(field.FieldType))
					foreach (var inner in ((IDictionary)field.GetValue(holder))?.Values ?? Array.Empty<object>())
						AddHolder(inner, owner);

				var reference = Utility.GetCustomAttributes<SequenceReferenceAttribute>(field, true).FirstOrDefault();
				if (reference == null)
					continue;

				// An overlay without an image has the actor's. A weapon's effect without one, which has no actor, isn't drawn.
				var named = string.IsNullOrEmpty(reference.ImageReference)
					? null
					: (string)fields.First(f => f.Name == reference.ImageReference).GetValue(holder);
				var isOwn = string.IsNullOrEmpty(named);
				var played = isOwn ? owner.Images : new[] { named };

				var drawers = (OddPaletteFields.GetValueOrDefault((field.DeclaringType.Name, field.Name))
						?? new[] { PaletteFieldOf(field.Name, reference.ImageReference, paletteFields) })
					.Select(name => (string)fields.FirstOrDefault(f => f.Name == name)?.GetValue(holder) ?? owner.Palette)
					.Select(palette => isOwn && palette == owner.Palette ? owner : owner with { Palette = palette, IsBody = false })
					.ToArray();
				var (names, arePrefixes) = NamesIn(holder, field, reference);
				foreach (var image in played.Select(image => image.ToLowerInvariant()))
					foreach (var name in names.Where(name => !string.IsNullOrEmpty(name)))
						foreach (var sequence in SequencesOf(image, name, arePrefixes))
							foreach (var drawer in drawers)
								Add(image, sequence, drawer);
			}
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

		IEnumerable<string> SequencesOf(string image, string name, bool isPrefix)
		{
			if (!images.TryGetValue(image, out var sequences))
				return Enumerable.Empty<string>();

			return isPrefix
				? sequences.Keys.Where(sequence => sequence.StartsWith(name, StringComparison.Ordinal))
				: sequences.Keys.Where(sequence => sequence == name);
		}

		void Add(string image, string sequence, Owner owner)
		{
			Add(image, sequence, images[image][sequence], owner);
		}

		void Add(string image, string sequence, IEnumerable<ArtFile> files, Owner owner)
		{
			foreach (var (tileset, filename, frames) in files)
				uses.Add(new ArtUse(filename, frames, tileset, image, sequence, owner.Palette, owner.IsBody, owner.IsJoined));
		}

		/// <summary>What the traits of an actor draw with unless they name something else.</summary>
		sealed record Owner(string[] Images, string Palette, bool IsBody, bool IsJoined);
	}
}
