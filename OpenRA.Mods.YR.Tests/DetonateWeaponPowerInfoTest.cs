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
	// The genetic mutator's power finds its weapon as the rules load (D-090), so a name the weapons lack fails then,
	// not when the power is first used.
	[TestFixture]
	public class DetonateWeaponPowerInfoTest
	{
		static readonly WeaponInfo Blast = TraitYaml.Weapon(null);

		static DetonateWeaponPowerInfo Load(string weapon)
		{
			return TraitYaml.Load<DetonateWeaponPowerInfo>(("Weapon", weapon));
		}

		// Loads the power of the actor "mutator" with rules whose only weapon is "blast".
		static void Check(DetonateWeaponPowerInfo info)
		{
			var rules = new Ruleset(
				new Dictionary<string, ActorInfo>(),
				new Dictionary<string, WeaponInfo> { { "blast", Blast } },
				null, null, null, null, null);

			info.RulesetLoaded(rules, new ActorInfo("mutator", info));
		}

		[TestCase("blast")]
		[TestCase("BLAST")]
		public void TheWeaponIsTheOneNamedWhateverTheCaseOfItsName(string weapon)
		{
			var info = Load(weapon);
			Check(info);
			Assert.That(info.WeaponInfo, Is.SameAs(Blast));
		}

		[Test]
		public void AWeaponTheRulesLackIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load("Missing")));
			Assert.That(error.Message, Is.EqualTo("mutator: the weapons have no entry 'missing'."));
		}

		[Test]
		public void ThePowerNeedsAWeapon()
		{
			var error = Assert.Throws<FieldLoader.MissingFieldsException>(() => TraitYaml.Load<DetonateWeaponPowerInfo>());
			Assert.That(error.Missing, Is.EqualTo(new[] { "Weapon" }));
		}
	}
}
