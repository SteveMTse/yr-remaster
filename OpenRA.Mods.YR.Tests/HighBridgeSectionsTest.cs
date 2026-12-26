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
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A section lies across its deck, so that the hut finds it from any of the deck's three rows, and the deck's cells
	// that fall with it are its own; and the rules refuse a section whose dead actor doesn't fit it.
	[TestFixture]
	public class HighBridgeSectionsTest
	{
		[Test]
		public void ASectionOfADeckAlongXLiesAcrossY()
		{
			Assert.That(HighBridgeSections.Cells(new CPos(10, 5), HighBridgeWay.X),
				Is.EqualTo(new[] { new CPos(10, 4), new CPos(10, 5), new CPos(10, 6) }));
		}

		[Test]
		public void ASectionOfADeckAlongYLiesAcrossX()
		{
			Assert.That(HighBridgeSections.Cells(new CPos(10, 5), HighBridgeWay.Y),
				Is.EqualTo(new[] { new CPos(9, 5), new CPos(10, 5), new CPos(11, 5) }));
		}

		[TestCase(HighBridgeWay.X, 1, 0)]
		[TestCase(HighBridgeWay.Y, 0, 1)]
		public void ASectionsNeighboursLieBeforeAndAfterItAlongTheDeck(HighBridgeWay way, int x, int y)
		{
			Assert.That(HighBridgeSections.NeighbourOffsets(way), Is.EqualTo(new[] { new CVec(-x, -y), new CVec(x, y) }));
		}

		// A section and its dead actor make one pair: the rules refuse a pair that would lie over other cells, or that
		// the hut would know by another type, as one of them takes the other's place. Each case leaves one side wrong
		// and gives the other a partner that fits it, so that only the wrong side's check can refuse it.
		static ActorInfo Section(string name, string way, string dead, string type = HighBridgeSections.Type)
		{
			return new ActorInfo(name, TraitYaml.Load<HighBridgeSectionInfo>(("Way", way), ("DeadActor", dead), ("Type", type)));
		}

		static ActorInfo Dead(string name, string way, string repaired, string type = HighBridgeSections.Type)
		{
			return new ActorInfo(name, TraitYaml.Load<DeadHighBridgeSectionInfo>(
				("Way", way), ("RepairedActor", repaired), ("Type", type)));
		}

		// The engine's rules check every actor's traits as they are made.
		static void Rules(params ActorInfo[] actors)
		{
			var infos = new Dictionary<string, ActorInfo>();
			foreach (var actor in actors)
				infos.Add(actor.Name, actor);

			_ = new Ruleset(infos, new Dictionary<string, WeaponInfo>(), null, null, null, null, null);
		}

		[Test]
		public void APairOfTheSameWayAndTypeIsAccepted()
		{
			Assert.DoesNotThrow(() => Rules(Section("piece", "X", "piece.dead"), Dead("piece.dead", "X", "piece")));
		}

		[TestCase("Y", HighBridgeSections.Type)]
		[TestCase("X", "Other")]
		public void ASectionWhoseDeadActorLiesOtherwiseIsRefused(string deadWay, string deadType)
		{
			var error = Assert.Throws<YamlException>(() => Rules(
				Section("piece", "X", "piece.dead"),
				Dead("piece.dead", deadWay, "other", deadType),
				Section("other", deadWay, "piece.dead", deadType)));
			Assert.That(error.Message, Does.Contain("piece.dead must be a dead section"));
		}

		[TestCase("Y", HighBridgeSections.Type)]
		[TestCase("X", "Other")]
		public void ADeadSectionWhoseRepairLiesOtherwiseIsRefused(string sectionWay, string sectionType)
		{
			var error = Assert.Throws<YamlException>(() => Rules(
				Dead("piece.dead", "X", "piece"),
				Section("piece", sectionWay, "other.dead", sectionType),
				Dead("other.dead", sectionWay, "piece", sectionType)));
			Assert.That(error.Message, Does.Contain("piece must be a section"));
		}

		[Test]
		public void ADeadActorThatIsNoDeadSectionIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Rules(Section("piece", "X", "rubble"), new ActorInfo("rubble")));
			Assert.That(error.Message, Does.Contain("rubble must be a dead section"));
		}

		[Test]
		public void ARepairThatIsNoSectionIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Rules(Dead("piece.dead", "X", "rubble"), new ActorInfo("rubble")));
			Assert.That(error.Message, Does.Contain("rubble must be a section"));
		}
	}
}
