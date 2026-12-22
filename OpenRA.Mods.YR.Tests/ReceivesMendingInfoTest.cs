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
	[TestFixture]
	public class ReceivesMendingInfoTest
	{
		static readonly Ruleset NoRules = new(
			new Dictionary<string, ActorInfo>(), new Dictionary<string, WeaponInfo>(), null, null, null, null, null);

		static void Load(params (string Key, string Value)[] fields)
		{
			var info = TraitYaml.Load<ReceivesMendingInfo>(fields.Append(("Type", "soldier")).ToArray());
			info.RulesetLoaded(NoRules, new ActorInfo("patient", info));
		}

		[Test]
		public void PositiveNumbersAreAccepted()
		{
			Assert.DoesNotThrow(() => Load(("Amount", "1"), ("Interval", "1")));
		}

		[TestCase("Amount", "0")]
		[TestCase("Amount", "-3")]
		[TestCase("Interval", "0")]
		public void ANumberBelowOneIsRefused(string field, string value)
		{
			var error = Assert.Throws<YamlException>(() => Load((field, value)));
			Assert.That(error.Message, Does.Contain("patient").And.Contain(field));
		}

		[Test]
		public void ATypeIsRequired()
		{
			Assert.Throws<FieldLoader.MissingFieldsException>(() => TraitYaml.Load<ReceivesMendingInfo>());
		}
	}
}
