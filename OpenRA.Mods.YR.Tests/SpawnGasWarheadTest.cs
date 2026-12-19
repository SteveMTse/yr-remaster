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
	// A warhead that would release no gas, or whose puffs would never pulse or name no weapon.
	[TestFixture]
	public class SpawnGasWarheadTest
	{
		static readonly Ruleset Rules = new(
			new Dictionary<string, ActorInfo>(),
			new Dictionary<string, WeaponInfo>
			{
				{ "pulse", TraitYaml.Load<WeaponInfo>() },
				{ "expire", TraitYaml.Load<WeaponInfo>() }
			},
			null, null, null, null, null);

		static SpawnGasWarhead Check(string pulseWeapon, params (string Key, string Value)[] fields)
		{
			var fieldList = new List<(string, string)>
			{
				("Image", "puff"),
				("PulseWeapon", pulseWeapon)
			};
			fieldList.AddRange(fields);
			var warhead = TraitYaml.Load<SpawnGasWarhead>(fieldList.ToArray());
			((IRulesetLoaded<WeaponInfo>)warhead).RulesetLoaded(Rules, TraitYaml.Load<WeaponInfo>());
			return warhead;
		}

		static void AssertRefused(TestDelegate check, params string[] named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("SpawnGasWarhead"));
			foreach (var name in named)
			{
				Assert.That(error.Message, Does.Contain(name));
			}
		}

		[Test]
		public void AWarheadWithItsPulseWeaponIsAccepted()
		{
			var warhead = Check("Pulse");
			Assert.That(warhead.PulseWeaponInfo, Is.SameAs(Rules.Weapons["pulse"]));
			Assert.That(warhead.ExpireWeaponInfo, Is.Null);
		}

		[Test]
		public void AWeaponNamedInCapitalsIsFound()
		{
			var warhead = Check("PULSE");
			Assert.That(warhead.PulseWeaponInfo, Is.SameAs(Rules.Weapons["pulse"]));
		}

		[Test]
		public void AnExpireWeaponIsFound()
		{
			var warhead = Check("Pulse", ("ExpireWeapon", "Expire"));
			Assert.That(warhead.ExpireWeaponInfo, Is.SameAs(Rules.Weapons["expire"]));
		}

		[TestCase("Count", "1")]
		[TestCase("Count", "12")]
		[TestCase("Lifetime", "1")]
		[TestCase("PulseInterval", "1")]
		public void AFieldOfOneOrMoreIsAccepted(string field, string value)
		{
			Assert.DoesNotThrow(() => Check("Pulse", (field, value)));
		}

		[TestCase("Count", "0")]
		[TestCase("Count", "-2")]
		[TestCase("Lifetime", "0")]
		[TestCase("Lifetime", "-1")]
		[TestCase("PulseInterval", "0")]
		[TestCase("PulseInterval", "-4")]
		public void AFieldBelowOneIsRefused(string field, string value)
		{
			AssertRefused(() => Check("Pulse", (field, value)), field);
		}

		[TestCase("0")]
		[TestCase("1")]
		[TestCase("400")]
		public void AMaxLifetimeOfNothingOrMoreIsAccepted(string maxLifetime)
		{
			Assert.DoesNotThrow(() => Check("Pulse", ("MaxLifetime", maxLifetime)));
		}

		[Test]
		public void ANegativeMaxLifetimeIsRefused()
		{
			AssertRefused(() => Check("Pulse", ("MaxLifetime", "-1")), "MaxLifetime");
		}

		[TestCase("0c0")]
		[TestCase("0c20")]
		[TestCase("2c0")]
		public void ADriftOfNothingOrMoreIsAccepted(string drift)
		{
			Assert.DoesNotThrow(() => Check("Pulse", ("Drift", drift)));
		}

		[TestCase("-1")]
		[TestCase("-1c0")]
		public void ANegativeDriftIsRefused(string drift)
		{
			AssertRefused(() => Check("Pulse", ("Drift", drift)), "Drift");
		}

		[Test]
		public void AMissingPulseWeaponIsRefused()
		{
			AssertRefused(() => Check("Gust"), "PulseWeapon", "Gust");
		}

		[Test]
		public void AMissingExpireWeaponIsRefused()
		{
			AssertRefused(() => Check("Pulse", ("ExpireWeapon", "Fade")), "ExpireWeapon", "Fade");
		}

		[TestCase("Image", "puff")]
		[TestCase("PulseWeapon", "Pulse")]
		public void AWarheadWithoutAnImageOrAPulseWeaponIsRefused(string present, string value)
		{
			Assert.Catch<YamlException>(() => TraitYaml.Load<SpawnGasWarhead>((present, value)));
		}

		// The last case is a particle that ends on its last frame before its lifetime is out.
		[TestCase(10, 5, 0, 15)]
		[TestCase(10, 5, 16, 15)]
		[TestCase(10, 5, 15, 15)]
		[TestCase(10, 5, 12, 12)]
		[TestCase(30, 1, 14, 14)]
		public void APuffLivesItsLifetimeAndBonusUpToItsMaxLifetime(int lifetime, int bonus, int maxLifetime, int life)
		{
			Assert.That(SpawnGasWarhead.PuffLife(lifetime, bonus, maxLifetime), Is.EqualTo(life));
		}

		[Test]
		public void APuffThatDoesntDriftStepsWithTheWindAlone()
		{
			var wind = new WVec(32, -16, 0);
			Assert.That(SpawnGasWarhead.PuffStep(wind, 0, 300), Is.EqualTo(wind));
		}

		[Test]
		public void APuffFacingNorthDriftsTowardNegativeY()
		{
			var wind = new WVec(32, -16, 0);
			Assert.That(SpawnGasWarhead.PuffStep(wind, 100, 0), Is.EqualTo(wind + new WVec(0, -100, 0)));
		}

		// Any other yaw turns the drift, and keeps it on the ground. The rotation's integer arithmetic truncates each
		// component, so a turned drift may come out up to two short of its length, never longer.
		[TestCase(128)]
		[TestCase(256)]
		[TestCase(640)]
		[TestCase(1023)]
		public void APuffDriftsItsLengthAlongTheGround(int facing)
		{
			var wind = new WVec(32, -16, 0);
			var drift = SpawnGasWarhead.PuffStep(wind, 100, facing) - wind;
			Assert.Multiple(() =>
			{
				Assert.That(drift.Length, Is.InRange(98, 100));
				Assert.That(drift.Z, Is.Zero);
			});
		}
	}
}
