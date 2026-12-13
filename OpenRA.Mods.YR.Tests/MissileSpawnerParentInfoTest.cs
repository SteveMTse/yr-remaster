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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a launcher that would load missiles it can never launch, or hit its target twice.
	[TestFixture]
	public class MissileSpawnerParentInfoTest
	{
		static T Load<T>(params (string Key, string Value)[] fields) where T : new()
		{
			var nodes = new List<MiniYamlNode>();
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			return FieldLoader.Load<T>(new MiniYaml("", nodes));
		}

		// Checks a launcher named "launcher" whose one armament, named armamentName, fires the weapon "Launch". The rules
		// hold that weapon and one actor, "missile", with the traits given: by default, a ballistic missile and spawner child.
		static void Check((string Key, string Value)[] launcherFields, string armamentName = "primary",
			TraitInfo[] missileTraits = null, IProjectileInfo projectile = null)
		{
			var weapon = new WeaponInfo();

			// Loading a projectile needs a running mod, so the field is set the way the weapon loader sets it.
			if (projectile != null)
				typeof(WeaponInfo).GetField(nameof(WeaponInfo.Projectile)).SetValue(weapon, projectile);

			missileTraits ??= new TraitInfo[] { Load<BallisticMissileInfo>(), Load<BaseSpawnerChildInfo>() };
			var rules = new Ruleset(
				new Dictionary<string, ActorInfo> { { "missile", new ActorInfo("missile", missileTraits) } },
				new Dictionary<string, WeaponInfo> { { "launch", weapon } },
				null, null, null, null, null);

			var launcher = Load<MissileSpawnerParentInfo>(launcherFields);
			var armament = Load<ArmamentInfo>(("Name", armamentName), ("Weapon", "Launch"));
			launcher.RulesetLoaded(rules, new ActorInfo("launcher", launcher, armament));
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("launcher").And.Contain(named));
		}

		[Test]
		public void AValidLauncherIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("Actors", "missile") }));
		}

		[Test]
		public void AMissileNamedInCapitalsIsFound()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("Actors", "Missile") }));
		}

		[Test]
		public void NoMissilesAreRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "") }), "Actors");
		}

		// Each launch takes its place's offset, counted round the list. The field loader refuses an empty list before
		// the rules check sees it, so every launch has a place.
		[Test]
		public void NoLaunchOffsetsAreRefused()
		{
			var error = Assert.Throws<YamlException>(() => Load<MissileSpawnerParentInfo>(("LaunchOffsets", "")));
			Assert.That(error.Message, Does.Contain("LaunchOffsets"));
		}

		[Test]
		public void AnUnknownMissileIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "rocket") }), "rocket");
		}

		[TestCase("SpawnAllAtOnce", "true", "SpawnAllAtOnce")]
		[TestCase("ArmamentNames", "secondary", "secondary")]
		public void ARuleBrokenByTheLauncherIsRefused(string key, string value, string named)
		{
			AssertRefused(() => Check(new[] { ("Actors", "missile"), (key, value) }), named);
		}

		[Test]
		public void ALaunchingWeaponWithAProjectileIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "missile") }, projectile: new InstantHitInfo()), "projectile");
		}

		[Test]
		public void AMissileThatIsNoBallisticMissileIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "missile") },
				missileTraits: new TraitInfo[] { Load<BaseSpawnerChildInfo>() }), "BallisticMissile");
		}

		[Test]
		public void AMissileThatIsNoSpawnerChildIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "missile") },
				missileTraits: new TraitInfo[] { Load<BallisticMissileInfo>() }), "BaseSpawnerChild");
		}
	}
}
