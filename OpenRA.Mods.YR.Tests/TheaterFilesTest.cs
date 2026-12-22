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
using NUnit.Framework;
using OpenRA.Mods.YR.Graphics;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	sealed class TheaterFilesTest
	{
		static Predicate<string> Only(params string[] files)
		{
			return files.Contains;
		}

		[TestCase("NEWURBAN", "cnbarn.shp")]
		[TestCase("DESERT", "cdbarn.shp")]
		[TestCase("LUNAR", "clbarn.shp")]
		public void ABuildingsOwnFileInItsTheaterComesFirst(string tileset, string expected)
		{
			Assert.That(TheaterFiles.Find("cubarn.shp", tileset, _ => true), Is.EqualTo(expected));
		}

		[Test]
		public void TheFileForEveryTheaterStandsInForAMissingOne()
		{
			Assert.That(TheaterFiles.Find("cubarn.shp", "DESERT", Only("cgbarn.shp", "cnbarn.shp")), Is.EqualTo("cgbarn.shp"));
		}

		[Test]
		public void TheUrbanFileIsTheLastResort()
		{
			Assert.That(TheaterFiles.Find("cubarn.shp", "DESERT", Only()), Is.EqualTo("cubarn.shp"));
		}

		[TestCase("NEWURBAN", "pine.ubn")]
		[TestCase("DESERT", "pine.des")]
		[TestCase("LUNAR", "pine.lun")]
		public void ATreesFileHasItsTheatersExtension(string tileset, string expected)
		{
			Assert.That(TheaterFiles.Find("pine.urb", tileset, _ => true), Is.EqualTo(expected));
			Assert.That(TheaterFiles.Find("pine.urb", tileset, Only()), Is.EqualTo("pine.urb"));
		}

		[TestCase("TEMPERATE")]
		[TestCase("SNOW")]
		[TestCase("URBAN")]
		public void UpstreamsTheatersKeepTheFilesThatTheirSequencesName(string tileset)
		{
			Assert.That(TheaterFiles.Find("cubarn.shp", tileset, _ => true), Is.Null);
		}
	}
}
