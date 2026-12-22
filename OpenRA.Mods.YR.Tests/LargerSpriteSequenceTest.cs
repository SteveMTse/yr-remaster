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
using System.Runtime.CompilerServices;
using NUnit.Framework;
using OpenRA.FileSystem;
using OpenRA.Graphics;
using OpenRA.Mods.Common.SpriteLoaders;
using OpenRA.Mods.YR.Graphics;
using OpenRA.Primitives;
using FS = OpenRA.FileSystem.FileSystem;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Whether a sprite that is drawn from a larger file takes the same place in the world as the game's own.</summary>
	[TestFixture]
	public class LargerSpriteSequenceTest
	{
		const int SheetSize = 64;
		static readonly string[] Endings = { "@2x" };

		/// <summary>A SHP (TS) file of one frame, whose first pixels have the entries 1, 2, 3 and so on.</summary>
		static byte[] Shp(Size canvas, Rectangle data)
		{
			var stream = new MemoryStream();
			var file = new BinaryWriter(stream);
			foreach (var word in new[] { 0, canvas.Width, canvas.Height, 1, data.X, data.Y, data.Width, data.Height })
				file.Write((ushort)word);

			// Uncompressed, right behind this frame's header.
			file.Write(new byte[12]);
			file.Write(32);
			for (var i = 0; i < data.Width * data.Height; i++)
				file.Write((byte)(i + 1));

			return stream.ToArray();
		}

		static InMemoryFiles Cat(bool isLarger = true)
		{
			var files = new InMemoryFiles
			{
				["cat.shp"] = Shp(new Size(12, 8), new Rectangle(1, 2, 4, 6)),
				["cat depth.shp"] = Shp(new Size(20, 20), new Rectangle(0, 0, 20, 20)),
			};
			if (isLarger)
				files["cat@2x.shp"] = Shp(new Size(24, 16), new Rectangle(2, 4, 8, 12));

			return files;
		}

		static (ISpriteSequence Sequence, Sprite Sprite) Resolve(
			IReadOnlyFileSystem files, bool isLarger, string yaml, string tileset = "SNOW")
		{
			var artwork = isLarger ? new LargerArtwork(2, Endings, files.Exists, _ => { }) : null;
			var cache = new SpriteCache(files, new ISpriteLoader[] { new ShpTSLoader() }, SheetSize, SheetSize);
			var data = new MiniYaml("", MiniYaml.FromString(yaml.Replace("; ", "\n"), ""));
			var defaults = new MiniYaml("");
			var sequence = new LargerSpriteSequence(cache, null, artwork, "cat", "idle", data, defaults);

			// The cache asks it only for a loading screen, which this one lacks; a theater's files are looked for in its files.
			var modData = (ModData)RuntimeHelpers.GetUninitializedObject(typeof(ModData));
			modData.ModFiles = new FS("yr", new Dictionary<string, Manifest>(), Array.Empty<IPackageLoader>());
			if (files is IReadOnlyPackage package)
				modData.ModFiles.Mount(package);

			sequence.ReserveSprites(modData, tileset, cache, data, defaults);
			cache.LoadReservations(modData);
			sequence.ResolveSprites(cache);
			return (sequence, sequence.GetSprite(0));
		}

		[TestCase("Filename: cat.shp")]
		[TestCase("Filename: cat.shp; Offset: 3, 5, 7; ZRamp: 1")]
		[TestCase("Filename: cat.shp; Offset: 3, 5; FlipX: true")]
		[TestCase("Filename: cat.shp; Offset: 3, 5; FlipY: true; ZRamp: 1")]
		[TestCase("Offset: 3, 5; Combine:; \t0:; \t\tFilename: cat.shp; \t\tOffset: 2, 4; \t\tFlipX: true")]
		public void ALargerSpriteTakesTheSamePlace(string yaml)
		{
			var (classicSequence, classic) = Resolve(Cat(), false, yaml);
			var (largerSequence, larger) = Resolve(Cat(), true, yaml);

			Assert.That(larger.Bounds.Size, Is.Not.EqualTo(classic.Bounds.Size));
			Assert.That(larger.Size, Is.EqualTo(classic.Size));
			Assert.That(larger.Offset, Is.EqualTo(classic.Offset));
			Assert.That(largerSequence.Bounds, Is.EqualTo(classicSequence.Bounds));
		}

		[Test]
		public void ALargerSpriteHasTheSameDepths()
		{
			const string Yaml = "Filename: cat.shp; DepthSprite: cat depth.shp; DepthSpriteOffset: 1, 2";
			var classic = (SpriteWithSecondaryData)Resolve(Cat(), false, Yaml).Sprite;
			var larger = (SpriteWithSecondaryData)Resolve(Cat(), true, Yaml).Sprite;

			Assert.That(larger.Size, Is.EqualTo(classic.Size));
			Assert.That(larger.SecondaryBounds.Size, Is.EqualTo(classic.SecondaryBounds.Size));
			Assert.That(DepthPlace(larger), Is.EqualTo(DepthPlace(classic)));
		}

		/// <summary>Where the depths begin on the depth sprite, as that is elsewhere on the sheet beside a larger one.</summary>
		static int2 DepthPlace(SpriteWithSecondaryData sprite)
		{
			var data = sprite.SecondarySheet.GetData();
			var index = sprite.SecondaryBounds.Top * SheetSize + sprite.SecondaryBounds.Left;

			// The entries count on from 1 along the rows of the depth sprite, which is 20 wide.
			var entry = data[4 * index + ChannelOffset(sprite.SecondaryChannel)] - 1;
			return new int2(entry % 20, entry / 20);
		}

		static int ChannelOffset(TextureChannel channel)
		{
			// Sheets are stored as BGRA.
			return channel switch
			{
				TextureChannel.Red => 2,
				TextureChannel.Green => 1,
				TextureChannel.Blue => 0,
				_ => 3,
			};
		}

		[Test]
		public void SecondaryDataIsFoundOnASheetOfAnotherSize()
		{
			var small = new Sheet(SheetType.Indexed, new Size(64, 32));
			var large = new Sheet(SheetType.Indexed, new Size(256, 128));
			var sprite = new Sprite(small, new Rectangle(0, 0, 16, 16), TextureChannel.Red, 0.5f);

			var both = new SpriteWithSecondaryData(sprite, large, new Rectangle(64, 32, 64, 32), TextureChannel.Red);

			Assert.That(
				new[] { both.SecondaryLeft, both.SecondaryTop, both.SecondaryRight, both.SecondaryBottom },
				Is.EqualTo(new[] { 0.25f, 0.25f, 0.5f, 0.5f }));
			Assert.That(both.Size, Is.EqualTo(sprite.Size));
		}

		// As tools/art/enlarge.py writes a frame of an odd size, which the loader pads.
		[Test]
		public void AnOddSizedFrameBeginsAtTheSamePlace()
		{
			var files = new InMemoryFiles
			{
				["cat.shp"] = Shp(new Size(11, 9), new Rectangle(2, 1, 5, 3)),
				["cat@2x.shp"] = Shp(new Size(28, 24), new Rectangle(8, 6, 12, 8)),
			};

			var classic = Resolve(files, false, "Filename: cat.shp").Sprite;
			var larger = Resolve(files, true, "Filename: cat.shp").Sprite;
			Assert.That(TopLeft(larger), Is.EqualTo(TopLeft(classic)));
		}

		static (float X, float Y) TopLeft(Sprite sprite)
		{
			return (sprite.Offset.X - sprite.Size.X / 2, sprite.Offset.Y - sprite.Size.Y / 2);
		}

		[Test]
		public void ASpriteWithoutALargerFileStaysAsItIs()
		{
			var classic = Resolve(Cat(false), false, "Filename: cat.shp").Sprite;
			var larger = Resolve(Cat(false), true, "Filename: cat.shp").Sprite;

			Assert.That(larger.Bounds, Is.EqualTo(classic.Bounds));
			Assert.That(larger.Scale, Is.EqualTo(1));
		}

		[Test]
		public void ATheatersOwnFileIsDrawnLarger()
		{
			const string Yaml = "TilesetFilenames:; \tURBAN: cat.shp";
			var files = Cat();
			files["cnt.shp"] = Shp(new Size(10, 10), new Rectangle(0, 0, 6, 2));
			files["cnt@2x.shp"] = Shp(new Size(20, 20), new Rectangle(0, 0, 12, 4));

			var urban = Resolve(files, false, Yaml, "URBAN").Sprite;
			var classic = Resolve(files, false, Yaml, "NEWURBAN").Sprite;
			var larger = Resolve(files, true, Yaml, "NEWURBAN").Sprite;

			Assert.That(classic.Bounds.Size, Is.Not.EqualTo(urban.Bounds.Size));
			Assert.That(larger.Scale, Is.EqualTo(0.5f));
			Assert.That(larger.Size, Is.EqualTo(classic.Size));
		}

		[Test]
		public void AMapsOwnArtIsDrawnAsTheMapHasIt()
		{
			var map = (Map)RuntimeHelpers.GetUninitializedObject(typeof(Map));
			typeof(Map).GetProperty(nameof(Map.Package)).SetValue(map, Cat());

			Assert.That(Resolve(Cat(), true, "Filename: cat.shp").Sprite.Scale, Is.EqualTo(0.5f));
			Assert.That(Resolve(map, true, "Filename: cat.shp").Sprite.Scale, Is.EqualTo(1));
		}
	}
}
