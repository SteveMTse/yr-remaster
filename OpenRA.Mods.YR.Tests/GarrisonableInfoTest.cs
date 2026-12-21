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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GarrisonableInfoTest
	{
		static readonly Ruleset NoRules = new(
			new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(), null, null, null, null, null);

		static GarrisonableInfo Load(params (string Key, string Value)[] fields)
		{
			return TraitYaml.Load<GarrisonableInfo>(fields.Append(("Types", "Soldier")).ToArray());
		}

		[Test]
		public void ACargoThatTakesNoPassengersByItselfIsAccepted()
		{
			var info = Load();
			var building = new ActorInfo("hut", info, TraitYaml.Load<CargoInfo>(("MaxWeight", "3")));
			Assert.DoesNotThrow(() => info.RulesetLoaded(NoRules, building));
		}

		// A passenger's own order would put an ally's soldier into such a building.
		[Test]
		public void ACargoThatTakesPassengersByItselfIsRefused()
		{
			var info = Load();
			var building = new ActorInfo("hut", info, TraitYaml.Load<CargoInfo>(("Types", "Soldier")));
			var error = Assert.Throws<YamlException>(() => info.RulesetLoaded(NoRules, building));
			Assert.That(error.Message, Does.Contain("hut"));
		}

		[Test]
		public void TypesAreRequired()
		{
			Assert.Throws<FieldLoader.MissingFieldsException>(() => TraitYaml.Load<GarrisonableInfo>());
		}

		[Test]
		public void ABuildingClosesInTheRedAndTurnsItsGarrisonOutUnlessItsRulesSayOtherwise()
		{
			Assert.That((Load().ClosesAt, Load().EvictsWhenClosed), Is.EqualTo((DamageState.Critical, true)));
		}
	}
}
