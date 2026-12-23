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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// The engine draws the tiles that show where a building, a chronoshift or a minefield may go by names that its own
	// sequence check doesn't read in full: in a tileset with neither its own tile nor the bare one, the game throws.
	[TestFixture]
	public class CheckFootprintSequencesTest
	{
		const string Preview = "FootprintPlaceBuildingPreview";
		static readonly string[] Tilesets = { "TEMPERATE", "DESERT" };

		// What a building's preview looks up for the cells where the building may go.
		static readonly TileLookup Valid = Tile("build-valid", true);

		static TileLookup Tile(string sequence, bool byTileset, string trait = Preview, string image = "overlay")
		{
			return new TileLookup(image, sequence, byTileset, trait);
		}

		// Checks lookups in the tilesets TEMPERATE and DESERT against sequences written as image/sequence, which define the
		// images that they name and no others, and which throw, as the engine's do, when asked about another.
		static List<string> Check(string[] sequences, params TileLookup[] lookups)
		{
			var errors = new List<string>();
			var images = sequences.Select(s => s.Split('/')[0]).ToHashSet();
			CheckFootprintSequences.Check(errors.Add, lookups, Tilesets, images.Contains,
				(image, sequence) => images.Contains(image) ? sequences.Contains($"{image}/{sequence}") : throw Undefined(image));
			return errors;
		}

		static InvalidOperationException Undefined(string image)
		{
			return new InvalidOperationException($"Image `{image}` does not have any sequences defined.");
		}

		static string LacksOwn(string sequence, string example, string tilesets, string drawers = "trait `" + Preview + "`")
		{
			return $"Image `overlay` has neither the sequence `{sequence}` nor a tileset's own, as `{example}`, for {tilesets}; "
				+ $"it is drawn by {drawers}.";
		}

		static string LacksBare(string sequence, string image = "overlay")
		{
			return $"Image `{image}` lacks the sequence `{sequence}`, which is drawn in every tileset by trait `{Preview}`.";
		}

		static T Load<T>(T info, string yaml) where T : TraitInfo
		{
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		static IEnumerable<TileLookup> Lookups(params TraitInfo[] traits)
		{
			return CheckFootprintSequences.Lookups(new[] { new ActorInfo("actor", traits) });
		}

		[Test]
		public void ATileUnderEachTilesetsOwnNamePasses()
		{
			Assert.That(Check(new[] { "overlay/build-valid-temperate", "overlay/build-valid-desert" }, Valid), Is.Empty);
		}

		[Test]
		public void ATileUnderItsBareNamePassesInEveryTileset()
		{
			Assert.That(Check(new[] { "overlay/build-valid" }, Valid), Is.Empty);
		}

		[Test]
		public void ATileLookedUpByItsBareNameAlonePassesWhereTheImageHasIt()
		{
			Assert.That(Check(new[] { "overlay/build-invalid" }, Tile("build-invalid", false)), Is.Empty);
		}

		[Test]
		public void TheTilesetsWithNeitherTheirOwnTileNorTheBareOneAreNamed()
		{
			Assert.That(Check(new[] { "overlay/build-valid-temperate" }, Valid),
				Is.EqualTo(new[] { LacksOwn("build-valid", "build-valid-desert", "DESERT") }));
		}

		[Test]
		public void ATilesetsOwnTileIsNamedByItsIdInLowerCase()
		{
			Assert.That(Check(new[] { "overlay/build-valid-temperate", "overlay/build-valid-DESERT" }, Valid),
				Is.EqualTo(new[] { LacksOwn("build-valid", "build-valid-desert", "DESERT") }));
		}

		[Test]
		public void ATileLookedUpByItsBareNameIsNotFoundUnderTheTilesetsOwn()
		{
			var errors = Check(new[] { "overlay/build-invalid-temperate", "overlay/build-invalid-desert" }, Tile("build-invalid", false));
			Assert.That(errors, Is.EqualTo(new[] { LacksBare("build-invalid") }));
		}

		[Test]
		public void ATileThatOneTraitLooksUpByItsBareNameNeedsItWhateverTheOthersDo()
		{
			var sequences = new[] { "overlay/build-invalid-temperate", "overlay/build-invalid-desert" };
			var errors = Check(sequences, Tile("build-invalid", true), Tile("build-invalid", false));
			Assert.That(errors, Is.EqualTo(new[] { LacksBare("build-invalid") }));
		}

		[Test]
		public void EachTileIsReportedOnceWithTheTilesetsInOrder()
		{
			var errors = Check(new[] { "overlay/build-invalid" }, Valid, Valid);
			Assert.That(errors, Is.EqualTo(new[] { LacksOwn("build-valid", "build-valid-desert", "DESERT, TEMPERATE") }));
		}

		[Test]
		public void TheTraitsThatDrawATileAreNamedOnceEachInOrder()
		{
			var errors = Check(new[] { "overlay/idle" }, Tile("mine", true, "Minelayer"), Tile("mine", true), Tile("mine", true, "Minelayer"));
			var drawers = $"traits `{Preview}`, `Minelayer`";
			Assert.That(errors, Is.EqualTo(new[] { LacksOwn("mine", "mine-desert", "DESERT, TEMPERATE", drawers) }));
		}

		[Test]
		public void TilesAreReportedByImageThenBySequence()
		{
			var errors = Check(new[] { "plain/idle", "overlay/idle" },
				Tile("b", false, image: "plain"), Tile("b", false), Tile("a", false, image: "plain"), Tile("a", false));
			Assert.That(errors, Is.EqualTo(new[] { LacksBare("a"), LacksBare("b"), LacksBare("a", "plain"), LacksBare("b", "plain") }));
		}

		[Test]
		public void EachTileOfAnImageThatTheSequencesDontDefineIsReported()
		{
			var errors = Check(new[] { "other/idle" }, Valid, Tile("build-invalid", false));
			Assert.That(errors, Is.EqualTo(new[]
			{
				$"Image `overlay` isn't defined, but its sequence `build-invalid` is drawn by trait `{Preview}`.",
				$"Image `overlay` isn't defined, but its sequence `build-valid` is drawn by trait `{Preview}`.",
			}));
		}

		[TestCase(typeof(FootprintPlaceBuildingPreviewInfo), "FootprintPlaceBuildingPreview")]
		[TestCase(typeof(ActorPreviewPlaceBuildingPreviewInfo), "ActorPreviewPlaceBuildingPreview")]
		[TestCase(typeof(SequencePlaceBuildingPreviewInfo), "SequencePlaceBuildingPreview")]
		public void ABuildingsPreviewLooksUpTheTileWhereItMayGoByTilesetAndTheOtherByName(Type preview, string trait)
		{
			Assert.That(Lookups((TraitInfo)Activator.CreateInstance(preview)),
				Is.EqualTo(new[] { Tile("build-valid", true, trait), Tile("build-invalid", false, trait) }));
		}

		[Test]
		public void AMinelayerLooksUpEachOfItsTilesByTileset()
		{
			var minelayer = Load(new MinelayerInfo(), "TileValidName: mine-valid\nTileUnknownName: mine-unknown\nTileInvalidName: mine-invalid");
			Assert.That(Lookups(minelayer), Is.EqualTo(new[]
			{
				Tile("mine-valid", true, "Minelayer"), Tile("mine-unknown", true, "Minelayer"), Tile("mine-invalid", true, "Minelayer"),
			}));
		}

		[Test]
		public void TheChronospheresPowerLooksUpTheTileWhereItMayGoByTileset()
		{
			var type = typeof(ChronoshiftableInfo).Assembly.GetType(CheckFootprintSequences.ChronoshiftPowerInfo, throwOnError: true);
			const string Yaml = "Dimensions: 1, 1\nFootprint: x\nFootprintImage: chrono\nValidFootprintSequence: aim";
			Assert.That(Lookups(Load((TraitInfo)Activator.CreateInstance(type), Yaml)),
				Is.EqualTo(new[] { Tile("aim", true, "ChronoshiftPower", "chrono") }));
		}

		[Test]
		public void OtherTraitsLookUpNoTiles()
		{
			Assert.That(Lookups(new BuildingInfo(), new GrantExternalConditionPowerInfo()), Is.Empty);
		}
	}
}
