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
using System.Text;
using NUnit.Framework;
using OpenRA.Mods.YR.Terrain;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class LargerTerrainTest
	{
		const string Tileset = @"
General:
	Id: MOON
Terrain:
	TerrainType@Clear:
		Type: Clear
Templates:
	Template@0:
		Id: 0
		Images: dust.tem, dusta.tem
		Size: 1, 1
		Tiles:
			0: Clear
	Template@1:
		Id: 1
		Images: crater.tem
		Size: 1, 1
		Tiles:
			0: Clear
";

		[OneTimeSetUp]
		public void OpenTheLog()
		{
			Log.AddChannel("debug", null);
		}

		static Common.Terrain.TileArtwork Artwork(params string[] larger)
		{
			var files = new InMemoryFiles { ["moon.yaml"] = Encoding.UTF8.GetBytes(Tileset) };
			var artwork = new LargerArtwork(2, new[] { "@2x" }, larger.Contains, new List<string>().Add);
			return new LargerTerrain(null, files, "moon.yaml").ArtworkFrom(artwork);
		}

		[Test]
		public void ATilesetWithEveryLargerFileIsDrawnFromThem()
		{
			var artwork = Artwork("dust@2x.tem", "dusta@2x.tem", "crater@2x.tem");

			Assert.That(artwork.Resolution, Is.EqualTo(2));
			Assert.That(artwork.Filename("dusta.tem"), Is.EqualTo("dusta@2x.tem"));
		}

		[Test]
		public void ATilesetThatLacksOneStaysAsItIs()
		{
			var artwork = Artwork("dust@2x.tem", "crater@2x.tem");

			Assert.That(artwork.Resolution, Is.EqualTo(1));
			Assert.That(artwork.Filename("dust.tem"), Is.EqualTo("dust.tem"));
		}
	}
}
