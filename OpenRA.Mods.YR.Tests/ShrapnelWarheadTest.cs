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
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A warhead that could throw nothing. What it throws, and at whom, is the test map blasts'.
	[TestFixture]
	public class ShrapnelWarheadTest
	{
		static readonly Ruleset Rules = new(
			new Dictionary<string, ActorInfo>(),
			new Dictionary<string, WeaponInfo>
			{
				{ "dud", TraitYaml.Load<WeaponInfo>() }
			},
			null, null, null, null, null);

		// The names of the weapon differ in case from the rules': one that is found has its other faults named.
		[TestCase("Shard", "3", "2", "there is no weapon Shard")]
		[TestCase("Dud", "0", "2", "Count must be at least 1")]
		[TestCase("Dud", "3", "-1", "Scatter must not be negative")]
		[TestCase("DUD", "1", "0", "DUD has no projectile")]
		public void AWarheadThatCouldThrowNothingIsRefused(string weapon, string count, string scatter, string message)
		{
			var warhead = TraitYaml.Load<ShrapnelWarhead>(("Weapon", weapon), ("Count", count), ("Scatter", scatter));
			var error = Assert.Throws<YamlException>(
				() => ((IRulesetLoaded<WeaponInfo>)warhead).RulesetLoaded(Rules, TraitYaml.Load<WeaponInfo>()));
			Assert.That(error.Message, Does.Contain("ShrapnelWarhead: ").And.Contain(message));
		}
	}
}
