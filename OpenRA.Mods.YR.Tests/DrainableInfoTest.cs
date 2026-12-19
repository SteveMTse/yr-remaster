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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a building that would pay a negative sum, or pay without a time between payments.
	[TestFixture]
	public class DrainableInfoTest
	{
		// Checks an actor named "refinery" with the fields given, and the rest at their defaults.
		static void Check(params (string Key, string Value)[] fields)
		{
			var info = TraitYaml.Load<DrainableInfo>(fields);
			info.RulesetLoaded(null, new ActorInfo("refinery", info));
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("refinery").And.Contain(named));
		}

		[Test]
		public void ADrainableWithNoFieldsIsAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[TestCase("0", "0")]
		[TestCase("0", "5")]
		[TestCase("100", "1")]
		[TestCase("25", "30")]
		public void AnAmountWithAnIntervalIsAccepted(string amount, string interval)
		{
			Assert.DoesNotThrow(() => Check(("CashAmount", amount), ("CashInterval", interval)));
		}

		[Test]
		public void AnOutageWithoutCashIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(("PowerOutage", "true")));
		}

		[TestCase("-1")]
		[TestCase("-50")]
		public void ANegativeAmountIsRefused(string amount)
		{
			AssertRefused(() => Check(("CashAmount", amount), ("CashInterval", "10")), "CashAmount");
		}

		[TestCase("0", "-1")]
		[TestCase("10", "-3")]
		public void ANegativeIntervalIsRefused(string amount, string interval)
		{
			AssertRefused(() => Check(("CashAmount", amount), ("CashInterval", interval)), "CashInterval");
		}

		[TestCase("1")]
		[TestCase("40")]
		public void AnAmountWithoutAnIntervalIsRefused(string amount)
		{
			AssertRefused(() => Check(("CashAmount", amount), ("CashInterval", "0")), "CashInterval");
		}
	}
}
