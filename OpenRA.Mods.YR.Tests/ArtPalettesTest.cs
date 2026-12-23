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
using System.Reflection;
using NUnit.Framework;
using OpenRA.Mods.Common.Projectiles;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Radar;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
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

		const string Overlay = @"
overlay:
	Defaults:
		Filename: place.shp
	build-valid-snow:
	build-valid:
	build-invalid:
		Start: 1
	build-invalid-snow:
		Start: 2
";

		const string Plain = "idle:\n\tFilename: plain.shp\n";
		const string UrbanDen = Plain + "\tTilesetFilenames:\n\t\tURBAN: cuden.shp\n";
		const string SnowOnly = Plain + "\tTilesetFilenames:\n\t\tSNOW: igloo.shp\n";
		const string DefaultUrbanDen = "Defaults:\n\tTilesetFilenames:\n\t\tURBAN: cuden.shp\n";
		const string CombinedUrbanDen =
			"idle:\n\tCombine:\n\t\t0:\n\t\t\tFilename: plain.shp\n\t\t\tTilesetFilenames:\n\t\t\t\tURBAN: cuden.shp\n";

		static readonly ArtTilesets Tilesets = new(new[] { "SNOW", "URBAN" }, _ => false);

		// A garrisoned building of another kind, as a mod may add.
		sealed class TowerInfo : AttackFromGarrisonInfo { }

		static List<ArtUse> Uses(params TraitInfo[] traits)
		{
			return UsesOf(new ActorInfo("cat", traits));
		}

		static List<ArtUse> UsesOf(params ActorInfo[] actors)
		{
			return UsesIn(Sequences, actors);
		}

		static List<ArtUse> UsesIn(string sequences, params ActorInfo[] actors)
		{
			return UsesIn(sequences, null, actors);
		}

		static List<ArtUse> UsesIn(string sequences, IReadOnlyDictionary<string, PixelStep> deckSteps, params ActorInfo[] actors)
		{
			var nodes = MiniYaml.FromString(sequences, "");
			return ArtPalettes.Uses(actors, Enumerable.Empty<GameRules.WeaponInfo>(), nodes, Tilesets, deckSteps).ToList();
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
			var uses = UsesOf(isReversed ? actors.Reverse().ToArray() : actors);

			Assert.That(Of(uses, "ash.shp"), Is.EquivalentTo(new[] { ("fur", false), ("fluff", false) }));
		}

		[Test]
		public void AnActorsImageMayDependOnItsOwnersSide()
		{
			var world = new ActorInfo("world", TraitYaml.Load<FactionInfo>(("InternalName", "lions")));
			var body = new RenderSpritesInfo();
			FieldLoader.Load(body, new MiniYaml("", MiniYaml.FromString("FactionImages:\n\tlions: puff\n", "")));
			var uses = UsesOf(world, new ActorInfo("cat", body));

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

		static bool[] IsJoined(params TraitInfo[] traits)
		{
			return Uses(traits).Where(use => use.Image == "cat").Select(use => use.IsJoined).Distinct().ToArray();
		}

		// A bridge's sprites meet their neighbours edge to edge, whether a plain body draws them, as a low bridge's ramp's
		// does, or no trait names them; those of a plain body without a bridge's trait don't.
		[Test]
		public void ABridgeMeetsItsNeighbours()
		{
			Assert.That(IsJoined(Body(), new BridgeInfo()), Is.EqualTo(new[] { true }));
			Assert.That(IsJoined(Body(), new BridgeInfo(), new WithSpriteBodyInfo()), Is.EqualTo(new[] { true }));
			Assert.That(IsJoined(Body(), new WithSpriteBodyInfo()), Is.EqualTo(new[] { false }));
		}

		static RadarColorFromTerrainInfo Radar(string terrain)
		{
			return TraitYaml.Load<RadarColorFromTerrainInfo>(("Terrain", terrain));
		}

		// A high bridge's pieces have no trait of a bridge, but their radar colour is the bridge's terrain.
		[Test]
		public void AHighBridgesPieceMeetsItsNeighbours()
		{
			Assert.That(IsJoined(Body(), new WithSpriteBodyInfo(), Radar("Bridge")), Is.EqualTo(new[] { true }));
			Assert.That(IsJoined(Body(), new WithSpriteBodyInfo(), Radar("Clear")), Is.EqualTo(new[] { false }));
		}

		static PixelStep[] DeckStepsOf(string filename, IReadOnlyDictionary<string, PixelStep> steps, params TraitInfo[] traits)
		{
			return UsesIn(Sequences, steps, new ActorInfo("cat", traits))
				.Where(use => use.Filename == filename && use.Palette != null).Select(use => use.DeckStep).Distinct().ToArray();
		}

		// A deck repeats a high bridge's piece from cell to cell. What of it meets its neighbours gives where the next piece
		// is drawn: not what another trait draws, of its own image or another, nor a piece that doesn't meet its neighbours.
		// A sequence of its own image that no trait plays is listed as the piece's own, so it gives the step if the piece
		// meets its neighbours.
		[Test]
		public void APieceOfADeckGivesWhereTheNextPieceIsDrawn()
		{
			var steps = new Dictionary<string, PixelStep> { { "cat", new PixelStep(3, -1) } };
			var puff = TraitYaml.Load<WithIdleOverlayInfo>(("Image", "puff"), ("Sequence", "small"));
			var ash = TraitYaml.Load<WithIdleOverlayInfo>(("Sequence", "die"));
			var step = new PixelStep[] { new PixelStep(3, -1) };
			var none = new PixelStep[] { null };

			Assert.That(DeckStepsOf("cat.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Bridge"), puff, ash), Is.EqualTo(step));
			Assert.That(DeckStepsOf("puff.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Bridge"), puff), Is.EqualTo(none));
			Assert.That(DeckStepsOf("ash.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Bridge"), ash), Is.EqualTo(none));
			Assert.That(DeckStepsOf("ash.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Bridge")), Is.EqualTo(step));
			Assert.That(DeckStepsOf("ash.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Clear")), Is.EqualTo(none));
			Assert.That(DeckStepsOf("cat.shp", steps, Body(), new WithSpriteBodyInfo(), Radar("Clear")), Is.EqualTo(none));
			Assert.That(DeckStepsOf("cat.shp", new Dictionary<string, PixelStep>(), Body(), new WithSpriteBodyInfo(), Radar("Bridge")),
				Is.EqualTo(none));
		}

		// As the engine draws cells on an isometric grid: a cell's neighbour along x lies half a tile right and half down.
		[TestCase(1, 0, 24, 12)]
		[TestCase(0, 1, -24, 12)]
		[TestCase(-1, 0, -24, -12)]
		[TestCase(1, 1, 0, 24)]
		public void ACellsNeighbourIsDrawnWhereTheGridLaysItOut(int x, int y, int right, int down)
		{
			Assert.That(ArtPalettes.StepOf(new Primitives.Size(48, 24), new CVec(x, y)), Is.EqualTo(new PixelStep(right, down)));
		}

		// A piece that the table names twice has one step.
		[Test]
		public void EachPieceOfADeckStepsAlongItsWay()
		{
			var pieces = new[]
			{
				new HighBridgePiece("cat", HighBridgeWay.X),
				new HighBridgePiece("dog", HighBridgeWay.Y),
				new HighBridgePiece("cat", HighBridgeWay.X),
			};
			var steps = new Dictionary<string, PixelStep> { { "cat", new PixelStep(24, 12) }, { "dog", new PixelStep(-24, 12) } };

			Assert.That(ArtPalettes.DeckSteps(MapGridType.RectangularIsometric, new Primitives.Size(48, 24), pieces), Is.EquivalentTo(steps));
		}

		// On a rectangular grid, the engine would draw the pieces of a deck along x in no set order.
		[Test]
		public void NoDeckGetsAStepOnARectangularGrid()
		{
			var pieces = new[] { new HighBridgePiece("cat", HighBridgeWay.X), new HighBridgePiece("dog", HighBridgeWay.Y) };

			Assert.That(ArtPalettes.DeckSteps(MapGridType.Rectangular, new Primitives.Size(48, 24), pieces), Is.Empty);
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
		public void TheFootprintOfAPowerThatGrantsAConditionIsDrawnInTheTerrainPalette()
		{
			var power = TraitYaml.Load<GrantExternalConditionPowerInfo>(
				("Condition", "shielded"), ("Dimensions", "1, 1"), ("Footprint", "x"), ("FootprintImage", "puff"),
				("FootprintSequence", "small"), ("IconPalette", "icons"));

			Assert.That(Of(Uses(Body(("Palette", "fur")), power), "puff.shp"), Is.EqualTo(new[] { ("terrain", false) }));
		}

		[Test]
		public void SoldiersMuzzleFlashesAreDrawnInEachPaletteThatABuildingTheyGarrisonNames()
		{
			var soldier = new ActorInfo(
				"cat", Body(("Palette", "fur")), TraitYaml.Load<GarrisonerInfo>(("MuzzleImage", "puff"), ("MuzzleSequence", "small")));
			var bunker = new ActorInfo("bunker", TraitYaml.Load<AttackFromGarrisonInfo>());
			var tower = new ActorInfo("tower", TraitYaml.Load<AttackFromGarrisonInfo>(("MuzzlePalette", "glow")));

			Assert.That(Of(UsesOf(soldier, bunker, tower), "puff.shp"), Is.EquivalentTo(new[] { ("effect", false), ("glow", false) }));
		}

		[Test]
		public void ABuildingWhoseTraitDerivesFromAGarrisonsNamesThePaletteOfTheFlashesToo()
		{
			var soldier = new ActorInfo(
				"cat", Body(("Palette", "fur")), TraitYaml.Load<GarrisonerInfo>(("MuzzleImage", "puff"), ("MuzzleSequence", "small")));
			var tower = new ActorInfo("tower", TraitYaml.Load<TowerInfo>(("MuzzlePalette", "glow")));

			Assert.That(Of(UsesOf(soldier, tower), "puff.shp"), Is.EqualTo(new[] { ("glow", false) }));
		}

		[Test]
		public void NothingDrawsSoldiersMuzzleFlashesWithoutABuildingToGarrison()
		{
			var soldier = new ActorInfo(
				"cat", Body(("Palette", "fur")), TraitYaml.Load<GarrisonerInfo>(("MuzzleImage", "puff"), ("MuzzleSequence", "small")));

			Assert.That(Of(UsesOf(soldier), "puff.shp"), Is.EqualTo(new[] { ((string)null, false) }));
		}

		// As the engine reads a field left empty.
		[Test]
		public void SoldiersMuzzleFlashesHaveNoPaletteWhereTheBuildingNamesNone()
		{
			var soldier = new ActorInfo(
				"cat", Body(("Palette", "fur")), TraitYaml.Load<GarrisonerInfo>(("MuzzleImage", "puff"), ("MuzzleSequence", "small")));
			var bunker = new ActorInfo("bunker", TraitYaml.Load<AttackFromGarrisonInfo>(("MuzzlePalette", null)));

			Assert.That(Of(UsesOf(soldier, bunker), "puff.shp"), Is.EqualTo(new[] { ((string)null, false) }));
		}

		[Test]
		public void ASoldierWithoutAMuzzleImageShowsNoFlash()
		{
			var soldier = new ActorInfo(
				"cat", Body(("Palette", "fur")), new WithSpriteBodyInfo(), TraitYaml.Load<GarrisonerInfo>(("MuzzleSequence", "idle")));
			var bunker = new ActorInfo("bunker", TraitYaml.Load<AttackFromGarrisonInfo>());

			Assert.That(Of(UsesOf(soldier, bunker), "cat.shp"), Is.EqualTo(new[] { ("fur", false) }));
		}

		[Test]
		public void TheFlashOfAnOrderIsDrawnInThePaletteThatItsTraitNames()
		{
			var flash = TraitYaml.Load<OrderEffectsInfo>(
				("TerrainFlashImage", "puff"), ("TerrainFlashSequence", "small"), ("TerrainFlashPalette", "glow"));

			Assert.That(Of(Uses(flash), "puff.shp"), Is.EqualTo(new[] { ("glow", false) }));
		}

		// The engine draws a tileset's own tile where a building may go, as build-valid-snow in SNOW, the bare one in a
		// tileset without its own, and none where the image has neither; and the tile where it may not by the bare name alone.
		[TestCase(typeof(FootprintPlaceBuildingPreviewInfo), true)]
		[TestCase(typeof(SequencePlaceBuildingPreviewInfo), true)]
		[TestCase(typeof(FootprintPlaceBuildingPreviewInfo), false)]
		public void TheTilesThatShowWhereABuildingGoesAreDrawnInThePaletteOfItsPreview(System.Type preview, bool hasBareTile)
		{
			var building = new ActorInfo(
				"cat", Body(("Palette", "fur")), new BuildingInfo(), TraitYaml.Load(preview.FullName, preview, ("Palette", "glass")));
			var overlay = hasBareTile ? Overlay : Overlay.Replace("\tbuild-valid:\n", "", StringComparison.Ordinal);
			var uses = UsesIn(Sequences + overlay, building).Where(use => use.Filename == "place.shp" && use.Palette != null).ToArray();
			string[] TilesIn(string tileset) => uses.Where(use => use.Tileset == tileset).Select(use => use.Sequence).Distinct().ToArray();

			Assert.That(uses.Select(use => (use.Palette, use.IsBody, use.IsJoined)).Distinct(), Is.EqualTo(new[] { ("glass", false, false) }));
			Assert.That(TilesIn("SNOW"), Is.EquivalentTo(new[] { "build-valid-snow", "build-invalid" }));
			Assert.That(TilesIn("URBAN"), Is.EquivalentTo(hasBareTile ? new[] { "build-valid", "build-invalid" } : new[] { "build-invalid" }));
		}

		[Test]
		public void TheSequenceThatPreviewsABuildingIsDrawnInTheBuildingsOwnPalette()
		{
			var preview = TraitYaml.Load<SequencePlaceBuildingPreviewInfo>(("Palette", "glass"));

			Assert.That(Of(Uses(Body(("Palette", "fur")), new BuildingInfo(), preview), "cat.shp"), Is.EqualTo(new[] { ("fur", true) }));
		}

		// Only what a wall's body draws meets its neighbours edge to edge: not its icon, nor what it draws from another image.
		[Test]
		public void OnlyAWallsBodyMeetsItsNeighbours()
		{
			var wall = new ActorInfo(
				"cat", Body(("Palette", "fur")), new BuildingInfo(), new BuildableInfo(),
				TraitYaml.Load("OpenRA.Mods.Common.Traits.Render.WithWallSpriteBodyInfo", typeof(WithSpriteBodyInfo)),
				TraitYaml.Load<FootprintPlaceBuildingPreviewInfo>(), TraitYaml.Load<WithIdleOverlayInfo>(("Image", "puff"), ("Sequence", "small")));
			var uses = UsesIn(Sequences + Overlay, wall).Where(use => use.Palette != null).ToArray();
			bool[] IsFileJoined(string filename) => uses.Where(use => use.Filename == filename).Select(use => use.IsJoined).Distinct().ToArray();

			Assert.That(IsFileJoined("cat.shp"), Is.EqualTo(new[] { true }));
			Assert.That(IsFileJoined("caticon.shp"), Is.EqualTo(new[] { false }));
			Assert.That(IsFileJoined("place.shp"), Is.EqualTo(new[] { false }));
			Assert.That(IsFileJoined("puff.shp"), Is.EqualTo(new[] { false }));
		}

		// The engine draws a tileset's own valid tile where the image has one, as target-valid-snow in SNOW, the field's own
		// elsewhere, and none where the image has neither: never another whose name only starts like the field's.
		[TestCase(true)]
		[TestCase(false)]
		public void TheChronospheresTileWhereAUnitMayGoIsTheTilesetsOwnWhereThereIsOne(bool hasBareTile)
		{
			var marks = "marks:\n\ttarget-valid-snow:\n\t\tFilename: snowy.shp\n"
				+ (hasBareTile ? "\ttarget-valid:\n\t\tFilename: plain.shp\n" : "") + "\ttarget-validity:\n\t\tFilename: other.shp\n";
			var power = TraitYaml.Load(
				"OpenRA.Mods.Cnc.Traits.ChronoshiftPowerInfo", typeof(Cnc.Traits.ModelRendererInfo),
				("Dimensions", "1, 1"), ("Footprint", "x"), ("FootprintImage", "marks"), ("IconPalette", "icons"));
			var uses = UsesIn(marks, new ActorInfo("sphere", power)).Where(use => use.Palette == "icons");
			var expected = hasBareTile ? new[] { ("SNOW", "snowy.shp"), ("URBAN", "plain.shp") } : new[] { ("SNOW", "snowy.shp") };

			Assert.That(uses.Select(use => (use.Tileset, use.Filename)).Distinct(), Is.EquivalentTo(expected));
		}

		// The tables name fields by the class that declares them, where the engine may rename them or move them to another.
		// The fields that name an image or a palette for a field of the tables may be inherited.
		[Test]
		public void EveryFieldThatTheListingsTablesNameIsWhereTheySay()
		{
			var traits = Traits();
			const BindingFlags OfInstances = BindingFlags.Public | BindingFlags.Instance;
			bool IsDeclared((string Class, string Field) field) =>
				traits.TryGetValue(field.Class, out var type) && type.GetField(field.Field, OfInstances | BindingFlags.DeclaredOnly) != null;
			bool IsThere((string Class, string Field) field) =>
				traits.TryGetValue(field.Class, out var type) && type.GetField(field.Field, OfInstances) != null;

			var declared = ArtPalettes.OddPaletteFields.Keys
				.Concat(ArtPalettes.FixedPalettes.Keys)
				.Concat(ArtPalettes.OthersPalettes.Keys)
				.Concat(ArtPalettes.OthersPalettes.Values)
				.Concat(ArtPalettes.UnmarkedFields.Keys)
				.Concat(ArtPalettes.CodedSequences.Keys)
				.Concat(ArtPalettes.TilesetSequences)
				.Concat(ArtPalettes.OwnersPalettes);
			var inherited = ArtPalettes.OddPaletteFields
				.SelectMany(odd => odd.Value.Select(palette => (odd.Key.Class, palette)))
				.Concat(ArtPalettes.UnmarkedFields
					.SelectMany(odd => new[] { (odd.Key.Class, odd.Value.Image), (odd.Key.Class, odd.Value.Palette) }));

			Assert.That(declared.Where(field => !IsDeclared(field)), Is.Empty);
			Assert.That(inherited.Where(field => !IsThere(field)), Is.Empty);
		}

		// The listing asks the tables that tell a field's palette one after another, so a field in two would have one answer.
		[Test]
		public void NoFieldIsInTwoOfTheTablesThatTellItsPalette()
		{
			var fields = ArtPalettes.FixedPalettes.Keys
				.Concat(ArtPalettes.OwnersPalettes)
				.Concat(ArtPalettes.OthersPalettes.Keys)
				.Concat(ArtPalettes.OddPaletteFields.Keys)
				.Concat(ArtPalettes.UnmarkedFields.Keys);

			Assert.That(fields, Is.Unique);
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

		// A trait that only the world or a player may have (TraitLocation) draws no actor's sprites.
		[Test]
		public void NoJoinedBodyIsAWorldOrPlayerTrait()
		{
			var traits = Traits();
			var worldOrPlayerTraits = ArtPalettes.JoinedBodies
				.Where(name => traits.TryGetValue(name, out var type) && type.GetCustomAttribute<TraitLocationAttribute>() != null);

			Assert.That(worldOrPlayerTraits, Is.Empty);
		}

		[Test]
		public void EveryReaderIsThere()
		{
			Assert.That(ArtPalettes.Readers.Except(Traits().Keys), Is.Empty);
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
			return UsesOf(actors).Where(use => use.Sequence == sequence).Select(use => use.Palette).Distinct().ToArray();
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

			string[] PalettesOfDeath(string sequence) => UsesIn("cat:\n\tDefaults:\n\t\tFilename: cat.shp\n\tdie:\n\tdie1:\n\tdie3:\n\tdie4:\n", cat)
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
			var uses = UsesIn(sequences, cat, new ActorInfo("kitten", Body()));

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
