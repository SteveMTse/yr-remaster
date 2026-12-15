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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// The power's rules are checked as they load: a share of the effect past either end, or a blast the weapons lack,
	// would otherwise fail only once the power fires.
	[TestFixture]
	public class PsychicDominatorPowerInfoTest
	{
		static readonly WeaponInfo Blast = TraitYaml.Weapon(null);

		// A power whose blast is the weapon named, with the fields given, and placeholders for its other required ones.
		static PsychicDominatorPowerInfo Load(string weapon, params (string Key, string Value)[] fields)
		{
			var required = new[]
			{
				("Weapon", weapon), ("CaptureRange", "3c0"), ("EffectImage", "effect"),
				("FirstEffectSequence", "first"), ("SecondEffectSequence", "second"),
			};

			return TraitYaml.Load<PsychicDominatorPowerInfo>(required.Concat(fields).ToArray());
		}

		// Loads the power of the actor "dominator" with rules whose only weapon is "blast".
		static void Check(PsychicDominatorPowerInfo info)
		{
			var rules = new Ruleset(
				new Dictionary<string, ActorInfo>(),
				new Dictionary<string, WeaponInfo> { { "blast", Blast } },
				null, null, null, null, null);

			info.RulesetLoaded(rules, new ActorInfo("dominator", info));
		}

		[TestCase("0")]
		[TestCase("50")]
		[TestCase("100")]
		public void AFirePercentageFromNoneToAHundredIsAccepted(string firePercentage)
		{
			Assert.DoesNotThrow(() => Check(Load("Blast", ("FirePercentage", firePercentage))));
		}

		[Test]
		public void TheDefaultFirePercentageIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(Load("Blast")));
		}

		[TestCase("-1")]
		[TestCase("101")]
		public void AFirePercentagePastEitherEndIsRefused(string firePercentage)
		{
			var error = Assert.Throws<YamlException>(() => Check(Load("Blast", ("FirePercentage", firePercentage))));
			Assert.That(error.Message, Does.StartWith("dominator: FirePercentage"));
		}

		[TestCase("blast")]
		[TestCase("BLAST")]
		public void AWeaponTheRulesHaveIsAcceptedWhateverTheCaseOfItsName(string weapon)
		{
			Assert.DoesNotThrow(() => Check(Load(weapon)));
		}

		[Test]
		public void AWeaponTheRulesLackIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load("Missing")));
			Assert.That(error.Message, Does.StartWith("dominator:").And.Contain("'missing'"));
		}

		[Test]
		public void TheFirePercentageIsCheckedBeforeTheWeapon()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load("Missing", ("FirePercentage", "101"))));
			Assert.That(error.Message, Does.StartWith("dominator: FirePercentage"));
		}

		[Test]
		public void TheBlastIsTheWeaponNamed()
		{
			var info = Load("Blast");
			Check(info);
			Assert.That(info.WeaponInfo, Is.SameAs(Blast));
		}
	}
}
