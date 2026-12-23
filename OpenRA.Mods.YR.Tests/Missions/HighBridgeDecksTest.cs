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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	sealed class HighBridgeDecksTest
	{
		static Dictionary<CPos, HighBridgeWay> Steps(HighBridgeWay way, params (int X, int Y)[] cells)
		{
			return cells.ToDictionary(c => new CPos(c.X, c.Y), _ => way);
		}

		/// <summary>The decks over low ground: every cell without a step is as high as a deck.</summary>
		static List<HighBridgeDeck> Find(Dictionary<CPos, HighBridgeWay> steps)
		{
			return HighBridgeDecks.Find(steps, cell => (byte)(steps.ContainsKey(cell) ? 0 : 4));
		}

		[Test]
		public void ADeckAlongXBeginsBeforeItsFirstStepAndEndsAfterItsLast()
		{
			Assert.That(Find(Steps(HighBridgeWay.X, (5, 9), (6, 9), (7, 9))),
				Is.EqualTo(new[] { new HighBridgeDeck(new CPos(4, 8), HighBridgeWay.X, 4, 4) }));
		}

		[Test]
		public void ADeckAlongYBeginsBeforeItsFirstStepAndEndsAfterItsLast()
		{
			Assert.That(Find(Steps(HighBridgeWay.Y, (5, 9), (5, 10), (5, 11), (5, 12))),
				Is.EqualTo(new[] { new HighBridgeDeck(new CPos(4, 8), HighBridgeWay.Y, 5, 4) }));
		}

		[Test]
		public void AGapMakesTwoDecks()
		{
			var decks = Find(Steps(HighBridgeWay.X, (5, 9), (6, 9), (8, 9)));
			Assert.That(decks.Select(d => (d.Location, d.Length)), Is.EqualTo(new[] { (new CPos(4, 8), 3), (new CPos(7, 8), 2) }));
		}

		[Test]
		public void EachDeckKeepsItsOwnWay()
		{
			var steps = Steps(HighBridgeWay.X, (5, 9), (6, 9));
			steps.Add(new CPos(20, 9), HighBridgeWay.Y);
			Assert.That(Find(steps).Select(d => (d.Way, d.Length)),
				Is.EqualTo(new[] { (HighBridgeWay.X, 3), (HighBridgeWay.Y, 2) }));
		}

		[Test]
		public void TheOrderOfTheStepsDoesntMatter()
		{
			var forwards = Find(Steps(HighBridgeWay.X, (5, 9), (6, 9), (5, 20), (6, 20)));
			Assert.That(Find(Steps(HighBridgeWay.X, (6, 20), (6, 9), (5, 20), (5, 9))), Is.EqualTo(forwards));
		}

		[TestCase(new byte[] { 6, 0, 2, 6 }, 6, TestName = "ADeckIsAsHighAsItsBridgeheads")]
		[TestCase(new byte[] { 4, 0, 0, 0 }, null, TestName = "ADeckThatBreaksOffLeadsNowhere")]
		[TestCase(new byte[] { 0, 0, 0, 4 }, null, TestName = "ADeckThatBeginsInTheAirLeadsNowhere")]
		[TestCase(new byte[] { 0, 0, 0, 0 }, null, TestName = "ADeckWithoutBridgeheadsLeadsNowhere")]
		public void ADeckNeedsABridgeheadAtEachEnd(byte[] ground, int? expected)
		{
			var decks = HighBridgeDecks.Find(Steps(HighBridgeWay.X, (1, 9), (2, 9)), c => ground[c.X]);
			Assert.That(decks.Select(d => (int?)d.Height), Is.EqualTo(expected == null ? Array.Empty<int?>() : new[] { expected }));
		}

		[Test]
		public void BridgeheadsAtTwoHeightsAreRefused()
		{
			var ground = new byte[] { 4, 0, 0, 6 };
			Assert.That(() => HighBridgeDecks.Find(Steps(HighBridgeWay.X, (1, 9), (2, 9)), c => ground[c.X]),
				Throws.TypeOf<InvalidDataException>());
		}

		[Test]
		public void AMapWithoutStepsHasNoDeck()
		{
			Assert.That(Find(new Dictionary<CPos, HighBridgeWay>()), Is.Empty);
		}

		[TestCase(HighBridgeWay.X, 1, 0)]
		[TestCase(HighBridgeWay.Y, 0, 1)]
		public void EachWayLeadsAlongItsAxis(HighBridgeWay way, int x, int y)
		{
			Assert.That(HighBridgeDecks.Along(way), Is.EqualTo(new CVec(x, y)));
		}

		// By upstream's names, as the art of each piece is drawn for its deck's way.
		[Test]
		public void APieceWhoseNameEndsIn1LiesOnADeckAlongX()
		{
			foreach (var piece in HighBridgeDecks.Pieces.Values)
				Assert.That(piece.Way, Is.EqualTo(piece.Actor.EndsWith('1') ? HighBridgeWay.X : HighBridgeWay.Y), piece.Actor);
		}
	}
}
