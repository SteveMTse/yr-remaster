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

namespace OpenRA.Mods.YR.Tests
{
	// The rules refuse a crate that could never give its unit, rather than fail when a player takes it.
	[TestFixture]
	public class GiveRandomUnitCrateActionInfoTest
	{
		// A unit that stands in a cell, and a sign that stands nowhere.
		static Ruleset Rules()
		{
			return new Ruleset(
				new Dictionary<string, ActorInfo>
				{
					{ "tank", new ActorInfo("tank", TraitYaml.Load<HuskInfo>()) },
					{ "sign", new ActorInfo("sign") }
				},
				new Dictionary<string, WeaponInfo>(),
				null, null, null, null, null);
		}

		static void Check(string units)
		{
			var info = TraitYaml.Load<GiveRandomUnitCrateActionInfo>(("Units", units));
			info.RulesetLoaded(Rules(), new ActorInfo("crate", info));
		}

		[Test]
		public void UnitsThatStandInACellAreAccepted()
		{
			Assert.DoesNotThrow(() => Check("tank"));
		}

		[Test]
		public void NoUnitsAreRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(""));
			Assert.That(error.Message, Does.Contain("crate").And.Contain("Units"));
		}

		[Test]
		public void AUnitThatIsNoActorIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check("tank, tnak"));
			Assert.That(error.Message, Does.Contain("crate").And.Contain("tnak"));
		}

		[Test]
		public void AUnitWithoutAPlaceIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check("tank, sign"));
			Assert.That(error.Message, Does.Contain("crate").And.Contain("sign"));
		}
	}
}
