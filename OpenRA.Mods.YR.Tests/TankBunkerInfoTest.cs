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
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A vehicle inside a bunker stands on the cell under the building's centre and must drive out onto a cell next to
	// it, which a building more than two cells across both ways doesn't have.
	[TestFixture]
	public class TankBunkerInfoTest
	{
		static readonly Ruleset NoRules = new(
			new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(), null, null, null, null, null);

		// A building the size given, all of whose cells are blocked.
		static BuildingInfo Building(int width, int height)
		{
			var footprint = string.Join(" ", Enumerable.Repeat(new string('x', width), height));
			return TraitYaml.Load<BuildingInfo>(("Dimensions", $"{width},{height}"), ("Footprint", footprint));
		}

		// Runs the check on a bunker that is the building given, or no building if it is null.
		static void Check(BuildingInfo building)
		{
			var info = TraitYaml.Load<TankBunkerInfo>();
			var bunker = building != null ? new ActorInfo("bunker", info, building) : new ActorInfo("bunker", info);
			info.RulesetLoaded(NoRules, bunker);
		}

		[TestCase(1, 1)]
		[TestCase(2, 2)]
		[TestCase(2, 5)]
		[TestCase(5, 2)]
		public void ABuildingAtMostTwoCellsAcrossOneWayIsAccepted(int width, int height)
		{
			Assert.DoesNotThrow(() => Check(Building(width, height)));
		}

		[TestCase(3, 3)]
		[TestCase(3, 4)]
		[TestCase(4, 3)]
		public void ABuildingWiderThanTwoCellsBothWaysIsRefused(int width, int height)
		{
			var error = Assert.Throws<YamlException>(() => Check(Building(width, height)));
			Assert.That(error.Message, Does.Contain("bunker").And.Contain($"{width} by {height}"));
		}

		[Test]
		public void AnActorWithoutABuildingIsLeftToTheLint()
		{
			Assert.DoesNotThrow(() => Check(null));
		}
	}
}
