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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// The psychic sensor's lines are refused as the rules load if they couldn't be drawn (D-094): a dash of no length
	// would fail every frame the sensor draws.
	[TestFixture]
	public class RevealsAttackOrdersInfoTest
	{
		// Loads the trait of the actor "sensor" with the fields given.
		static void Check(params (string Key, string Value)[] fields)
		{
			var info = TraitYaml.Load<RevealsAttackOrdersInfo>(fields);
			var rules = new Ruleset(
				new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(), null, null, null, null, null);

			info.RulesetLoaded(rules, new ActorInfo("sensor", info));
		}

		static void AssertRefused(string message, params (string Key, string Value)[] fields)
		{
			var error = Assert.Throws<YamlException>(() => Check(fields));
			Assert.That(error.Message, Is.EqualTo(message));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[Test]
		public void TheLeastOfEachIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(("Range", "0c0"), ("LineWidth", "1"), ("MarkerWidth", "0"), ("DashLength", "1")));
		}

		[Test]
		public void ANegativeRangeIsRefused()
		{
			AssertRefused("sensor: RevealsAttackOrders' Range is less than none.", ("Range", "-1c0"));
		}

		[Test]
		public void ALineNarrowerThanAPixelIsRefused()
		{
			AssertRefused("sensor: RevealsAttackOrders' LineWidth is less than a pixel.", ("LineWidth", "0"));
		}

		[Test]
		public void ANegativeMarkerWidthIsRefused()
		{
			AssertRefused("sensor: RevealsAttackOrders' MarkerWidth is less than none.", ("MarkerWidth", "-1"));
		}

		[Test]
		public void ADashShorterThanAPixelIsRefused()
		{
			AssertRefused("sensor: RevealsAttackOrders' DashLength is less than a pixel.", ("DashLength", "0"));
		}
	}
}
