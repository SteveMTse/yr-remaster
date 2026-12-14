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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a team that could never be called, or planes that would never leave.
	[TestFixture]
	public class AirstrikeOnAttackInfoTest
	{
		static T Load<T>(params (string Key, string Value)[] fields) where T : new()
		{
			var nodes = new List<MiniYamlNode>();
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			return FieldLoader.Load<T>(new MiniYaml("", nodes));
		}

		// Checks a unit named "boris" that has an armament named "secondary" and calls the plane "plane", whose traits
		// are given: by default an attack, an ammunition pool and a Rearmable that names no building.
		static void Check((string Key, string Value)[] fields, TraitInfo[] planeTraits = null)
		{
			planeTraits ??= new TraitInfo[]
			{
				Load<AttackAircraftInfo>(), Load<AmmoPoolInfo>(), Load<RearmableInfo>(("RearmActors", ""))
			};

			var rules = new Ruleset(
				new Dictionary<string, ActorInfo> { { "plane", new ActorInfo("plane", planeTraits) } },
				new Dictionary<string, WeaponInfo>(),
				null, null, null, null, null);

			var info = Load<AirstrikeOnAttackInfo>(fields);
			info.RulesetLoaded(rules, new ActorInfo("boris", info,
				Load<ArmamentInfo>(("Name", "secondary"), ("Weapon", "Flare"))));
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("boris").And.Contain(named));
		}

		[Test]
		public void AValidTeamIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("UnitType", "plane") }));
		}

		[Test]
		public void APlaneNamedInCapitalsIsFound()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("UnitType", "Plane") }));
		}

		[TestCase("SquadSize", "1")]
		[TestCase("RechargeTicks", "0")]
		[TestCase("QuantizedFacings", "1")]
		public void ALimitValueIsAccepted(string key, string value)
		{
			Assert.DoesNotThrow(() => Check(new[] { ("UnitType", "plane"), (key, value) }));
		}

		[TestCase("SquadSize", "0")]
		[TestCase("RechargeTicks", "-1")]
		[TestCase("QuantizedFacings", "0")]
		public void AValueOutOfRangeIsRefusedByName(string key, string value)
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane"), (key, value) }), key);
		}

		[Test]
		public void ANameThatIsNoArmamentIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane"), ("ArmamentNames", "primary") }), "primary");
		}

		[Test]
		public void AnUnknownPlaneIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "jet") }), "jet");
		}

		[Test]
		public void APlaneThatCantAttackIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane") },
				new TraitInfo[] { Load<AmmoPoolInfo>(), Load<RearmableInfo>(("RearmActors", "")) }), "AttackAircraft");
		}

		[Test]
		public void APlaneWithoutAmmunitionIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane") },
				new TraitInfo[] { Load<AttackAircraftInfo>(), Load<RearmableInfo>(("RearmActors", "")) }), "AmmoPool");
		}

		[Test]
		public void APlaneWithoutRearmableIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane") },
				new TraitInfo[] { Load<AttackAircraftInfo>(), Load<AmmoPoolInfo>() }), "Rearmable");
		}

		[Test]
		public void APlaneThatRearmsAtABuildingIsRefused()
		{
			AssertRefused(() => Check(new[] { ("UnitType", "plane") },
				new TraitInfo[]
				{
					Load<AttackAircraftInfo>(), Load<AmmoPoolInfo>(), Load<RearmableInfo>(("RearmActors", "afld"))
				}), "Rearmable");
		}
	}
}
