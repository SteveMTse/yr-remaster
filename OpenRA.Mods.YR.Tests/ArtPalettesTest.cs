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
using NUnit.Framework;
using OpenRA.Mods.Common.Projectiles;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ArtPalettesTest
	{
		const string Sequences = @"
cat:
	Defaults:
		Filename: cat.shp
	idle:
	damaged-idle:
	die:
		Filename: ash.shp
	icon:
		Filename: caticon.shp
puff:
	small:
		Filename: puff.shp
	smaller:
		Filename: puffs.shp
	big:
		Combine:
			0:
				Filename: one.shp
			1:
				Filename: two.shp
^mouse:
	idle:
		Filename: mouse.shp
";

		const string Plain = "idle:\n\tFilename: plain.shp\n";
		const string UrbanDen = Plain + "\tTilesetFilenames:\n\t\tURBAN: cuden.shp\n";
		const string SnowOnly = Plain + "\tTilesetFilenames:\n\t\tSNOW: igloo.shp\n";
		const string DefaultUrbanDen = "Defaults:\n\tTilesetFilenames:\n\t\tURBAN: cuden.shp\n";
		const string CombinedUrbanDen =
			"idle:\n\tCombine:\n\t\t0:\n\t\t\tFilename: plain.shp\n\t\t\tTilesetFilenames:\n\t\t\t\tURBAN: cuden.shp\n";

		static readonly ArtTilesets Tilesets = new(new[] { "SNOW", "URBAN" }, _ => false);

		static List<ArtUse> Uses(params TraitInfo[] traits)
		{
			return ArtPalettes.Uses(
				new[] { new ActorInfo("cat", traits) }, Enumerable.Empty<GameRules.WeaponInfo>(), MiniYaml.FromString(Sequences, ""), Tilesets).ToList();
		}

		static (string Palette, bool IsBody)[] Of(IEnumerable<ArtUse> uses, string filename)
		{
			return uses.Where(use => use.Filename == filename).Select(use => (use.Palette, use.IsBody)).Distinct().ToArray();
		}

		static RenderSpritesInfo Body(params (string, string)[] fields)
		{
			return TraitYaml.Load<RenderSpritesInfo>(fields);
		}

		[Test]
		public void AnActorsOwnArtIsDrawnInItsPalette()
		{
			var uses = Uses(Body(), new WithSpriteBodyInfo(), new MobileInfo());

			Assert.That(Of(uses, "cat.shp"), Is.EqualTo(new[] { ("player", true) }));
			Assert.That(uses.Select(use => use.Sequence), Does.Contain("idle").And.Contain("damaged-idle"));
		}

		[Test]
		public void AnActorMayNameAnotherPalette()
		{
			Assert.That(Of(Uses(Body(("Palette", "fur")), new WithSpriteBodyInfo()), "cat.shp"), Is.EqualTo(new[] { ("fur", false) }));
		}

		[TestCase(false)]
		[TestCase(true)]
		public void ASequenceThatNoTraitNamesHasThePalettesOfAllActorsWithItsImage(bool isReversed)
		{
			var kitten = new ActorInfo("kitten", Body(("Image", "cat"), ("Palette", "fluff")));
			var actors = new[] { new ActorInfo("cat", Body(("Palette", "fur"))), kitten };
			var uses = ArtPalettes.Uses(
				isReversed ? actors.Reverse().ToArray() : actors,
				Enumerable.Empty<GameRules.WeaponInfo>(), MiniYaml.FromString(Sequences, ""), Tilesets);

			Assert.That(Of(uses, "ash.shp"), Is.EquivalentTo(new[] { ("fur", false), ("fluff", false) }));
		}

		[Test]
		public void AnActorsImageMayDependOnItsOwnersSide()
		{
			var world = new ActorInfo("world", TraitYaml.Load<FactionInfo>(("InternalName", "lions")));
			var body = new RenderSpritesInfo();
			FieldLoader.Load(body, new MiniYaml("", MiniYaml.FromString("FactionImages:\n\tlions: puff\n", "")));
			var uses = ArtPalettes.Uses(
				new[] { world, new ActorInfo("cat", body) }, Enumerable.Empty<GameRules.WeaponInfo>(), MiniYaml.FromString(Sequences, ""), Tilesets);

			Assert.That(uses.Select(use => use.Image).Distinct(), Is.EquivalentTo(new[] { "cat", "puff" }));
		}

		[Test]
		public void ATraitDrawsItsArtInThePaletteThatItNames()
		{
			var death = TraitYaml.Load<WithDeathAnimationInfo>(
				("DeathSequence", "die"), ("UseDeathTypeSuffix", "false"),
				("DeathSequencePalette", "smoke"), ("DeathPaletteIsPlayerPalette", "false"));

			Assert.That(Of(Uses(Body(), new MobileInfo(), death), "ash.shp"), Is.EqualTo(new[] { ("smoke", false) }));
		}

		[Test]
		public void AnAnimationInTheActorsOwnPaletteBelongsToTheActor()
		{
			var death = TraitYaml.Load<WithDeathAnimationInfo>(
				("DeathSequence", "die"), ("UseDeathTypeSuffix", "false"), ("DeathSequencePalette", "player"));

			Assert.That(Of(Uses(Body(), new MobileInfo(), death), "ash.shp"), Is.EqualTo(new[] { ("player", true) }));
		}

		[Test]
		public void AWeaponsArtIsDrawnInTheWeaponsPalettes()
		{
			var weapon = TraitYaml.Weapon(TraitYaml.Load<BulletInfo>(
				("Image", "puff"), ("Sequences", "big"), ("Palette", "shell"),
				("TrailImage", "puff"), ("TrailSequences", "smaller"), ("TrailPalette", "smoke")));
			var burst = TraitYaml.Load<CreateEffectWarhead>(("Image", "puff"), ("Explosions", "small"), ("ExplosionPalette", "fire"));
			typeof(GameRules.WeaponInfo).GetField(nameof(GameRules.WeaponInfo.Warheads)).SetValue(weapon, new List<IWarhead> { burst });

			var uses = ArtPalettes.Uses(System.Array.Empty<ActorInfo>(), new[] { weapon }, MiniYaml.FromString(Sequences, ""), Tilesets);

			Assert.That(Of(uses, "one.shp"), Is.EqualTo(new[] { ("shell", false) }));
			Assert.That(Of(uses, "two.shp"), Is.EqualTo(new[] { ("shell", false) }));
			Assert.That(Of(uses, "puffs.shp"), Is.EqualTo(new[] { ("smoke", false) }));
			Assert.That(Of(uses, "puff.shp"), Is.EqualTo(new[] { ("fire", false) }));
		}

		[Test]
		public void ArtThatNoRuleDrawsHasNoPalette()
		{
			Assert.That(Of(Uses(Body(), new MobileInfo()), "puff.shp"), Is.EqualTo(new[] { ((string)null, false) }));
		}

		[Test]
		public void ABridgeMeetsItsNeighbours()
		{
			Assert.That(Uses(Body(), new BridgeInfo()).Where(use => use.Image == "cat").All(use => use.IsJoined));
			Assert.That(Uses(Body(), new WithSpriteBodyInfo()).Any(use => use.IsJoined), Is.False);
		}

		[TestCase("DeathSequence", "DeathSequencePalette")]
		[TestCase("TrailSequences", "TrailPalette")]
		[TestCase("Sequence", "Palette")]
		[TestCase("CrushedSequence", "Palette")]
		public void APaletteFieldGoesWithTheSequencesNamedLikeIt(string sequence, string palette)
		{
			var fields = new[] { "Palette", "TrailPalette", "DeathSequencePalette" };

			Assert.That(ArtPalettes.PaletteFieldOf(sequence, null, fields), Is.EqualTo(palette));
			Assert.That(ArtPalettes.PaletteFieldOf(sequence, "Image", fields), Is.EqualTo(palette));
		}

		[TestCase("CloakEffectSequence", "EffectImage", "EffectPalette")]
		[TestCase("IconSequence", "EffectImage", "IconPalette")]
		[TestCase("Sequence", "Image", "Palette")]
		public void APaletteFieldMayGoWithTheImageInstead(string sequence, string image, string palette)
		{
			Assert.That(
				ArtPalettes.PaletteFieldOf(sequence, image, new[] { "Palette", "EffectPalette", "IconPalette" }), Is.EqualTo(palette));
		}

		[Test]
		public void ASequenceMayHaveNoPaletteField()
		{
			Assert.That(ArtPalettes.PaletteFieldOf("Sequence", "Image", new[] { "TrailPalette", "IsPlayerPaletteToo" }), Is.Null);
		}

		[Test]
		public void AnOverlayWithoutAnImageIsOfTheActorsInAPaletteOfItsOwn()
		{
			var overlay = TraitYaml.Load<WithIdleOverlayInfo>(("Sequence", "die"), ("Palette", "glow"));

			Assert.That(Of(Uses(Body(), new MobileInfo(), overlay), "ash.shp"), Is.EqualTo(new[] { ("glow", false) }));
		}

		[Test]
		public void AnOverlayWithoutAnImageOrAPaletteIsPartOfTheActor()
		{
			var overlay = TraitYaml.Load<WithIdleOverlayInfo>(("Sequence", "die"));

			Assert.That(
				Of(Uses(Body(("Palette", "fur")), new MobileInfo(), overlay), "ash.shp"), Is.EqualTo(new[] { ("fur", true) }));
		}

		[Test]
		public void AnotherImageWithoutAPaletteHasTheActors()
		{
			var overlay = TraitYaml.Load<WithIdleOverlayInfo>(("Image", "puff"), ("Sequence", "small"));

			Assert.That(
				Of(Uses(Body(("Palette", "fur")), new MobileInfo(), overlay), "puff.shp"), Is.EqualTo(new[] { ("fur", false) }));
		}

		// The engine marks the source in one palette while it is chosen, and all footprints in the icon's after that.
		[TestCase("SourceFootprintSequence", "marks", "icons")]
		[TestCase("ValidFootprintSequence", "icons")]
		[TestCase("InvalidFootprintSequence", "icons")]
		public void TheFootprintsOfAChronoshiftHaveTwoPalettes(string sequence, params string[] palettes)
		{
			var power = TraitYaml.Load(
				"OpenRA.Mods.Cnc.Traits.ChronoshiftPowerInfo", typeof(Cnc.Traits.ModelRendererInfo),
				("Dimensions", "1, 1"), ("Footprint", "x"), ("FootprintImage", "puff"), (sequence, "small"),
				("TargetOverlayPalette", "marks"), ("IconPalette", "icons"));

			Assert.That(Of(Uses(power), "puff.shp"), Is.EquivalentTo(palettes.Select(palette => (palette, false))));
		}

		[Test]
		public void ADeathWithoutAnAnimationOfItsOwnHasThePaletteOfDeaths()
		{
			var death = TraitYaml.Load<WithDeathAnimationInfo>(
				("DeathSequence", "none"), ("FallbackSequence", "die"), ("DeathSequencePalette", "smoke"));

			Assert.That(Of(Uses(Body(), new MobileInfo(), death), "ash.shp"), Is.EqualTo(new[] { ("smoke", false) }));
		}

		[Test]
		public void ABeaconsClockHasThePaletteOfItsPoster()
		{
			var power = TraitYaml.Load<NukePowerInfo>(
				("MissileWeapon", "none"), ("BeaconImage", "puff"), ("ArrowSequence", "small"), ("ClockSequence", "smaller"),
				("BeaconPalette", "flag"), ("BeaconPosterPalette", "poster"));
			var uses = Uses(power);

			Assert.That(Of(uses, "puff.shp"), Is.EqualTo(new[] { ("flag", false) }));
			Assert.That(Of(uses, "puffs.shp"), Is.EqualTo(new[] { ("poster", false) }));
		}

		[Test]
		public void EverySequenceOfTheSmudgesImageIsDrawnInTheirPalette()
		{
			var uses = Uses(TraitYaml.Load<SmudgeLayerInfo>(("Sequence", "Puff"), ("Palette", "soil")));

			Assert.That(uses.Where(use => use.Image == "puff").Select(use => use.Palette).Distinct(), Is.EqualTo(new[] { "soil" }));
			Assert.That(uses.Count(use => use.Image == "puff" && use.Tileset == "SNOW"), Is.EqualTo(4));
		}

		// Named and not referred to, as the engine keeps some of them to itself.
		static Dictionary<string, System.Type> Traits()
		{
			return new[] { typeof(BridgeInfo), typeof(Cnc.Traits.ModelRendererInfo), typeof(RA2.Traits.WithExitOverlayInfo), typeof(ArtPalettes) }
				.SelectMany(type => type.Assembly.GetTypes()).Where(type => typeof(TraitInfo).IsAssignableFrom(type))
				.ToDictionary(type => type.Name);
		}

		[Test]
		public void EveryJoinedBodyIsThere()
		{
			Assert.That(ArtPalettes.JoinedBodies.Except(Traits().Keys), Is.Empty);
		}

		[Test]
		public void EveryReaderIsThere()
		{
			Assert.That(ArtPalettes.Readers.Except(Traits().Keys), Is.Empty);
		}

		[Test]
		public void EveryOddPaletteFieldIsThere()
		{
			var traits = Traits();
			foreach (var ((type, sequence), palettes) in ArtPalettes.OddPaletteFields)
				Assert.That(
					palettes.Prepend(sequence).Select(field => traits[type].GetField(field)), Has.None.Null, $"{type}.{sequence}");
		}

		[Test]
		public void AFileForOneTilesetIsReadWithIt()
		{
			var image = new MiniYaml("", MiniYaml.FromString(
				"Defaults:\n\tFilename: den.shp\nidle:\n\tTilesetFilenames:\n\t\tSNOW: igloo.shp\nmake:\n\tFilename: dig.shp\n", ""));
			var files = ArtPalettes.FilesBySequence(image, Tilesets);

			Assert.That(files.Keys, Is.EqualTo(new[] { "idle", "make" }));
			Assert.That(files["idle"].Select(Place), Is.EqualTo(new[] { ("SNOW", "igloo.shp"), ("URBAN", "den.shp") }));
			Assert.That(files["make"].Select(Place), Is.EqualTo(new[] { ("SNOW", "dig.shp"), ("URBAN", "dig.shp") }));
		}

		static (string Tileset, string Filename) Place(ArtFile file)
		{
			return (file.Tileset, file.Filename);
		}

		static int[] FramesOf(string sequence)
		{
			var image = new MiniYaml("", MiniYaml.FromString("Defaults:\n\tFilename: den.shp\nidle:\n" + sequence, ""));
			return ArtPalettes.FilesBySequence(image, Tilesets)["idle"][0].Frames;
		}

		[TestCase("", 0)]
		[TestCase("\tStart: 3\n\tLength: 2\n", 3, 4)]
		[TestCase("\tStart: 1\n\tShadowStart: 5\n", 1, 5)]
		[TestCase("\tLength: 2\n\tFacings: 2\n\tStride: 4\n", 0, 1, 4, 5)]
		[TestCase("\tLength: 2\n\tFacings: -2\n\tTranspose: true\n", 0, 1, 2, 3)]
		[TestCase("\tLength: 3\n\tFrames: 7, 2, 7\n", 2, 7)]
		[TestCase("\tCombine:\n\t\t0:\n\t\t\tFilename: den.shp\n\t\t\tStart: 2\n\t\t\tLength: 2\n", 2, 3)]
		[TestCase("\tCombine:\n\t\t0:\n\t\t\tFilename: den.shp\n\t\t\tFrames: 6, 4\n", 6, 4)]
		public void ASequenceIsDrawnFromSomeFramesOfItsFile(string sequence, params int[] frames)
		{
			Assert.That(FramesOf(sequence), Is.EqualTo(frames));
		}

		[TestCase("\tLength: *\n")]
		[TestCase("\tCombine:\n\t\t0:\n\t\t\tFilename: den.shp\n\t\t\tLength: *\n")]
		public void ASequenceMayBeDrawnFromAllFrames(string sequence)
		{
			Assert.That(FramesOf(sequence), Is.Null);
		}

		static string[] PalettesOf(string sequence, params ActorInfo[] actors)
		{
			return ArtPalettes.Uses(
					actors, Enumerable.Empty<GameRules.WeaponInfo>(), MiniYaml.FromString(Sequences, ""), Tilesets)
				.Where(use => use.Sequence == sequence).Select(use => use.Palette).Distinct().ToArray();
		}

		[Test]
		public void ASequenceForADamagedActorHasThePalettesOfTheOneThatItReplaces()
		{
			var cat = new ActorInfo("cat", Body(("Palette", "fur")), new WithSpriteBodyInfo());
			var twin = new ActorInfo("twin", Body(("Image", "cat"), ("Palette", "fluff")), new WithSpriteBodyInfo());
			var remains = new ActorInfo(
				"remains", Body(("Image", "cat"), ("Palette", "dust")), TraitYaml.Load<WithSpriteBodyInfo>(("Sequence", "die")));

			Assert.That(PalettesOf("damaged-idle", cat, twin, remains), Is.EquivalentTo(new[] { "fur", "fluff" }));
		}

		[Test]
		public void EachDeathHasThePaletteOfTheTraitThatPlaysIt()
		{
			static WithDeathAnimationInfo Death(string palette, string types)
			{
				var death = new WithDeathAnimationInfo();
				FieldLoader.Load(death, new MiniYaml("", MiniYaml.FromString($"DeathSequencePalette: {palette}\nDeathTypes:\n{types}", "")));
				return death;
			}

			var cat = new ActorInfo(
				"cat", Body(), Death("fur", "\tFall: 1\n\tBite: 2, 3\n"), Death("effect", "\tFire: 4\n"),
				TraitYaml.Load<WithDeathAnimationInfo>(("DeathSequence", "die"), ("UseDeathTypeSuffix", "False"), ("DeathSequencePalette", "dust")));

			string[] PalettesOfDeath(string sequence) => ArtPalettes.Uses(
					new[] { cat }, Enumerable.Empty<GameRules.WeaponInfo>(),
					MiniYaml.FromString("cat:\n\tDefaults:\n\t\tFilename: cat.shp\n\tdie:\n\tdie1:\n\tdie3:\n\tdie4:\n", ""), Tilesets)
				.Where(use => use.Sequence == sequence).Select(use => use.Palette).Distinct().ToArray();

			Assert.That(PalettesOfDeath("die"), Is.EqualTo(new[] { "dust" }));
			Assert.That(PalettesOfDeath("die1"), Is.EqualTo(new[] { "fur" }));
			Assert.That(PalettesOfDeath("die3"), Is.EqualTo(new[] { "fur" }));
			Assert.That(PalettesOfDeath("die4"), Is.EqualTo(new[] { "effect" }));
		}

		[TestCase("", "")]
		[TestCase("\t\tStart: 1\n", "player")]
		public void ASequenceThatNoTraitNamesSaysNothingOfFramesThatTheRulesDrawElsewhere(string start, string palettes)
		{
			var sequences = "cat:\n\ticon:\n\t\tFilename: both.shp\nkitten:\n\ticon:\n\t\tFilename: both.shp\n" + start;
			var cat = new ActorInfo(
				"cat", Body(("Palette", "fur")), TraitYaml.Load<WithSpriteBodyInfo>(("Sequence", "icon")));
			var uses = ArtPalettes.Uses(
				new[] { cat, new ActorInfo("kitten", Body()) }, Enumerable.Empty<GameRules.WeaponInfo>(),
				MiniYaml.FromString(sequences, ""), Tilesets);

			Assert.That(
				uses.Where(use => use.Image == "kitten").Select(use => use.Palette).Distinct(),
				Is.EqualTo(palettes.Split(',', StringSplitOptions.RemoveEmptyEntries)));
		}

		[Test]
		public void ATraitThatOnlyReadsASequenceDoesNotDrawIt()
		{
			var cat = new ActorInfo("cat", Body(("Palette", "fur")), new WithSpriteBodyInfo(), new QuantizeFacingsFromSequenceInfo());
			var remains = new ActorInfo(
				"remains", Body(("Image", "cat"), ("Palette", "dust")), TraitYaml.Load<WithSpriteBodyInfo>(("Sequence", "die")),
				new QuantizeFacingsFromSequenceInfo());

			Assert.That(PalettesOf("idle", cat, remains), Is.EqualTo(new[] { "fur" }));
			Assert.That(PalettesOf("damaged-idle", cat, remains), Is.EqualTo(new[] { "fur" }));
			Assert.That(PalettesOf("die", cat, remains), Is.EqualTo(new[] { "dust" }));
		}

		[Test]
		public void ThePartsOfACombinedSequenceHaveNoDefaults()
		{
			var image = new MiniYaml("", MiniYaml.FromString(
				"Defaults:\n\tTilesetFilenames:\n\t\tSNOW: igloo.shp\nidle:\n\tCombine:\n\t\t0:\n\t\t\tFilename: den.shp\n", ""));

			Assert.That(
				ArtPalettes.FilesBySequence(image, Tilesets)["idle"].Select(Place), Is.EqualTo(new[] { ("SNOW", "den.shp"), ("URBAN", "den.shp") }));
		}

		// As TheaterSpriteSequence draws them: the mod has cnden.shp and cgden.shp, of the files below.
		[TestCase("NEWURBAN", UrbanDen, "cnden.shp", TestName = "A theater's own file")]
		[TestCase("DESERT", UrbanDen, "cgden.shp", TestName = "The file for every theater")]
		[TestCase("NEWURBAN", Plain + "\tTilesetFilenames:\n\t\tURBAN: cuhut.shp\n", "cuhut.shp", TestName = "The urban file before Filename")]
		[TestCase("LUNAR", UrbanDen + "\t\tLUNAR: moon.shp\n", "moon.shp", TestName = "A named theater")]
		[TestCase("SNOW", UrbanDen, "plain.shp", TestName = "Upstream's theater")]
		[TestCase("NEWURBAN", SnowOnly, "plain.shp", TestName = "No urban file")]
		[TestCase("NEWURBAN", DefaultUrbanDen + Plain, "cnden.shp", TestName = "Tileset files in the defaults")]
		[TestCase("NEWURBAN", DefaultUrbanDen + SnowOnly, "plain.shp", TestName = "The sequence's own tileset files, whole")]
		[TestCase("NEWURBAN", CombinedUrbanDen, "cnden.shp", TestName = "A part of a combined sequence")]
		public void ATheaterHasTheFileThatTheGameDraws(string tileset, string yaml, string expected)
		{
			var image = new MiniYaml("", MiniYaml.FromString(yaml, ""));
			var files = new[] { "cnden.shp", "cgden.shp" };
			var tilesets = new ArtTilesets(new[] { tileset }, file => files.Contains(file));

			Assert.That(ArtPalettes.FilesBySequence(image, tilesets)["idle"].Single().Filename, Is.EqualTo(expected));
		}

		[Test]
		public void AFilenamePatternIsRefused()
		{
			var image = new MiniYaml("", MiniYaml.FromString("idle:\n\tFilenamePattern: cat{0:D2}.shp\n", ""));

			Assert.That(() => ArtPalettes.FilesBySequence(image, Tilesets), Throws.TypeOf<System.NotSupportedException>());
		}

		[Test]
		public void PalettesAreReadWithTheirTheatresAndCopies()
		{
			const string World = @"
PaletteFromFile@snow:
	Name: own
	Tileset: SNOW
	Filename: s.pal
	ShadowIndex: 3
PaletteFromFile@urban:
	Name: own
	Tileset: URBAN
	Filename: u.pal
PaletteFromFile@fire:
	Name: fire
	Filename: fire.pal
PlayerColorPalette:
	BasePalette: own
	BaseName: own
	RemapIndex: 7, 8
PaletteFromPaletteWithAlpha@ghost:
	BasePalette: own
	Name: ghost
";

			var palettes = ArtPalettes.Palettes(new MiniYaml("", MiniYaml.FromString(World, "")));

			Assert.That(palettes["own"].Select(p => (p.Tileset, p.Filename)), Is.EqualTo(new[] { ("SNOW", "s.pal"), ("URBAN", "u.pal") }));
			Assert.That(palettes["own"].First().PlayerColor, Is.EqualTo(new[] { 7, 8 }));
			Assert.That(palettes["fire"].Select(p => (p.Tileset, p.Filename)), Is.EqualTo(new[] { ((string)null, "fire.pal") }));
			Assert.That(palettes["ghost"].First().PlayerColor, Is.Empty);
			Assert.That(palettes["ghost"].First().Shadow, Is.EqualTo(new[] { 3 }));
		}
	}
}
