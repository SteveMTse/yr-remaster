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

using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// This rule catches a beam whose hits would hold the vehicle for no time.
	[TestFixture]
	public class TractorBeamWarheadTest
	{
		static void Check(params (string Key, string Value)[] weaponFields)
		{
			var warhead = TraitYaml.Load<TractorBeamWarhead>();
			var weapon = TraitYaml.Load<WeaponInfo>(weaponFields);
			((IRulesetLoaded<WeaponInfo>)warhead).RulesetLoaded(null, weapon);
		}

		[TestCase("1")]
		[TestCase("20")]
		public void ADelayOfAtLeastOneIsAccepted(string reloadDelay)
		{
			Assert.DoesNotThrow(() => Check(("ReloadDelay", reloadDelay)));
		}

		[TestCase("0")]
		[TestCase("-1")]
		public void ADelayBelowOneIsRefused(string reloadDelay)
		{
			var error = Assert.Throws<YamlException>(() => Check(("ReloadDelay", reloadDelay)));
			Assert.That(error.Message, Does.Contain("TractorBeamWarhead").And.Contain("ReloadDelay"));
		}

		[Test]
		public void TheEngineDefaultDelayIsAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}
	}
}
