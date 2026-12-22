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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckBotPowersTest
	{
		static ActorInfo Silo(string orderName = null)
		{
			var fields = new List<(string Key, string Value)> { ("Condition", "shield"), ("Dimensions", "1, 1"), ("Footprint", "x") };
			if (orderName != null)
				fields.Add(("OrderName", orderName));

			var info = TraitYaml.Load<GrantExternalConditionPowerInfo>(fields.ToArray());
			return new ActorInfo("silo", info);
		}

		static ActorInfo Player(params string[] orders)
		{
			var info = new SupportPowerBotModuleInfo();
			foreach (var order in orders)
				info.Decisions.Add(new SupportPowerDecision(new MiniYaml("", new[] { new MiniYamlNode("OrderName", order) })));

			return new ActorInfo("player", info);
		}

		static List<string> Check(params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckBotPowers.Check(errors.Add, actors);
			return errors;
		}

		[Test]
		public void ADecisionOnAPowersOrderIsLeftAlone()
		{
			Assert.That(Check(Player("Shield"), Silo("Shield")), Is.Empty);
		}

		[Test]
		public void APowerWithoutAnOrderNameHasItsTypes()
		{
			Assert.That(Check(Player("GrantExternalConditionPowerInfoOrder"), Silo()), Is.Empty);
		}

		[Test]
		public void ADecisionOnAnOrderThatNoPowerHasIsReported()
		{
			var errors = Check(Player("Shield", "Sheild"), Silo("Shield"));
			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("player").And.Contain("'Sheild'"));
		}
	}
}
