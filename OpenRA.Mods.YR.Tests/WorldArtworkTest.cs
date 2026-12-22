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

using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class WorldArtworkTest
	{
		static readonly string[] Plain = { "@3x" };
		static readonly string[] Sharp = { "@sharp3x", "@3x" };

		static WorldArtwork TwoStyles()
		{
			var yaml = new MiniYaml("", MiniYaml.FromString("Resolution: 4\nStyles:\n\tplain: @3x\n\tsharp: @sharp3x, @3x\n", ""));
			var artwork = new WorldArtwork();
			FieldLoader.Load(artwork, yaml);
			return artwork;
		}

		static LargerArtwork Files(string[] endings, List<string> missing, params string[] files)
		{
			return new LargerArtwork(2, endings, files.Contains, missing.Add);
		}

		[Test]
		public void ReadsTheStylesInTheirOrder()
		{
			var artwork = TwoStyles();

			Assert.That(artwork.Resolution, Is.EqualTo(4));
			Assert.That(artwork.Styles.Keys, Is.EqualTo(new[] { "plain", "sharp" }));
			Assert.That(artwork.Styles["sharp"], Is.EqualTo(Sharp));
		}

		[TestCase("cat@3x.shp", "plain")]
		[TestCase("cat@sharp3x.shp", "sharp")]
		public void OffersOnlyAStyleWithFilesOfItsOwn(string file, string style)
		{
			Assert.That(TwoStyles().OfferedBy(new[] { "cat.shp", file, "dog.tem" }), Is.EqualTo(new[] { style }));
		}

		[Test]
		public void OffersNoStyleWithoutLargerFiles()
		{
			Assert.That(TwoStyles().OfferedBy(new[] { "cat.shp", "cat3x.shp", "cat@4x.shp" }), Is.Empty);
		}

		[TestCase("", "plain")]
		[TestCase(null, "plain")]
		[TestCase("sharp", "sharp")]
		[TestCase("gone", "plain")]
		[TestCase(WorldArtwork.Classic, null)]
		public void ChoosesTheStyleOfTheSettingOrElseTheFirst(string setting, string style)
		{
			Assert.That(WorldArtwork.Choose(setting, new[] { "plain", "sharp" }), Is.EqualTo(style));
		}

		[TestCase("")]
		[TestCase("sharp")]
		[TestCase(WorldArtwork.Classic)]
		public void ChoosesTheGamesOwnWhereNothingElseIsOffered(string setting)
		{
			Assert.That(WorldArtwork.Choose(setting, System.Array.Empty<string>()), Is.Null);
		}

		[TestCase("cat.shp", "cat@3x.shp")]
		[TestCase("cat.tem", "cat@3x.tem")]
		[TestCase("zoo|cat.shp", "cat@3x.shp")]
		[TestCase("cat.old.shp", "cat.old@3x.shp")]
		public void FindsTheLargerFile(string file, string larger)
		{
			var missing = new List<string>();

			Assert.That(Files(Plain, missing, file, larger).Find(file), Is.EqualTo(larger));
			Assert.That(missing, Is.Empty);
		}

		[Test]
		public void PrefersTheStylesOwnFile()
		{
			var missing = new List<string>();
			var files = Files(Sharp, missing, "cat@3x.shp", "cat@sharp3x.shp", "dog@3x.shp");

			Assert.That(files.Find("cat.shp"), Is.EqualTo("cat@sharp3x.shp"));
			Assert.That(files.Find("dog.shp"), Is.EqualTo("dog@3x.shp"));
			Assert.That(missing, Is.Empty);
		}

		[Test]
		public void ReportsAFileThatStaysAsItIs()
		{
			var missing = new List<string>();

			Assert.That(Files(Plain, missing, "cat.shp", "cat@sharp3x.shp").Find("zoo|cat.shp"), Is.Null);
			Assert.That(missing, Is.EqualTo(new[] { "zoo|cat.shp" }));
		}

		[TestCase("cat.shp", null)]
		[TestCase("cat@3x.shp", "@3x")]
		[TestCase("c@t@3x.shp", "@3x")]
		[TestCase("cat", null)]
		public void ReadsTheEndingOfAName(string file, string ending)
		{
			Assert.That(LargerArtwork.EndingOf(file), Is.EqualTo(ending));
		}
	}
}
