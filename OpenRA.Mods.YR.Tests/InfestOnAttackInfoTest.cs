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
using OpenRA.Mods.Common.Projectiles;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a drone that would wait to infest with an armament it lacks, or hit its target twice: once
	// with a projectile, and again from inside.
	[TestFixture]
	public class InfestOnAttackInfoTest
	{
		// Checks a drone whose armaments "primary" and "secondary" fire the weapons "Infest" and "Other", which have the
		// projectiles given, by default none.
		static void Check(string armamentNames, IProjectileInfo infestProjectile = null, IProjectileInfo otherProjectile = null)
		{
			var rules = new Ruleset(
				new Dictionary<string, ActorInfo>(),
				new Dictionary<string, WeaponInfo>
				{
					{ "infest", TraitYaml.Weapon(infestProjectile) },
					{ "other", TraitYaml.Weapon(otherProjectile) },
				},
				null, null, null, null, null);

			var info = TraitYaml.Load<InfestOnAttackInfo>(("ArmamentNames", armamentNames));
			var drone = new ActorInfo("drone", info,
				TraitYaml.Load<ArmamentInfo>(("Name", "primary"), ("Weapon", "Infest")),
				TraitYaml.Load<ArmamentInfo>(("Name", "secondary"), ("Weapon", "Other")));

			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(rules, drone);
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("drone").And.Contain(named));
		}

		[TestCase("primary")]
		[TestCase("primary, secondary")]
		public void ArmamentsTheDroneHasAreAccepted(string armamentNames)
		{
			Assert.DoesNotThrow(() => Check(armamentNames));
		}

		[Test]
		public void AProjectileOnAWeaponNoNamedArmamentFiresIsAccepted()
		{
			Assert.DoesNotThrow(() => Check("primary", otherProjectile: new InstantHitInfo()));
		}

		[Test]
		public void AnArmamentTheDroneLacksIsRefused()
		{
			AssertRefused(() => Check("tertiary"), "tertiary");
		}

		[Test]
		public void AProjectileOnTheWeaponOfANamedArmamentIsRefused()
		{
			AssertRefused(() => Check("primary", infestProjectile: new InstantHitInfo()), "projectile");
			AssertRefused(() => Check("primary, secondary", otherProjectile: new InstantHitInfo()), "projectile");
		}
	}
}
