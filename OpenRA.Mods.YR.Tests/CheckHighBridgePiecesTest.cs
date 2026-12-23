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
using OpenRA.Mods.Common.Traits.Radar;
using OpenRA.Mods.YR.Lint;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckHighBridgePiecesTest
	{
		static List<string> Check(string[] pieces, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckHighBridgePieces.Check(errors.Add, actors.ToDictionary(actor => actor.Name), pieces);
			return errors;
		}

		static ActorInfo Piece(string name, string terrain)
		{
			return new ActorInfo(name, TraitYaml.Load<RadarColorFromTerrainInfo>(("Terrain", terrain)));
		}

		static string Missing(string piece)
		{
			return $"{piece}: the mission importer places it as a piece of a high bridge, but the rules have no such actor.";
		}

		static string Unjoined(string piece)
		{
			return $"{piece}: the mission importer places it as a piece of a high bridge, but its radar colour isn't "
				+ "the bridge's terrain, so the art listing neither joins it to its neighbours (D-167) nor gives where "
				+ "the next piece of its deck is drawn (D-168).";
		}

		[Test]
		public void APieceWhoseRadarColourIsTheBridgesIsLeftAlone()
		{
			Assert.That(Check(new[] { "deck" }, Piece("deck", "Bridge")), Is.Empty);
		}

		[Test]
		public void APieceWithTheColourOfAnotherTerrainIsReported()
		{
			Assert.That(Check(new[] { "deck" }, Piece("deck", "Water")), Is.EqualTo(new[] { Unjoined("deck") }));
		}

		[Test]
		public void APieceWithNoRadarColourIsReported()
		{
			Assert.That(Check(new[] { "deck" }, new ActorInfo("deck")), Is.EqualTo(new[] { Unjoined("deck") }));
		}

		[Test]
		public void APieceThatTheRulesLackIsReported()
		{
			Assert.That(Check(new[] { "deck" }, Piece("ramp", "Bridge")), Is.EqualTo(new[] { Missing("deck") }));
		}

		[Test]
		public void OnlyThePiecesAreChecked()
		{
			Assert.That(Check(new[] { "deck" }, Piece("deck", "Bridge"), Piece("tree", "Clear")), Is.Empty);
		}

		// Ordinal order puts a capital first, where an order by culture or one that ignores case would not.
		[Test]
		public void EachPieceIsReportedOnceInOrdinalOrder()
		{
			var errors = Check(new[] { "arch", "Deck", "arch" }, Piece("arch", "Clear"));
			Assert.That(errors, Is.EqualTo(new[] { Missing("Deck"), Unjoined("arch") }));
		}
	}
}
