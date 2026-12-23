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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A side has one crew on the player: a second would leave which one a building lets out to the rules' order.
	[TestFixture]
	public class SideCrewInfoTest
	{
		static SideCrewInfo Side(string side)
		{
			return TraitYaml.Load<SideCrewInfo>(
				("Side", side), ("Crew", "e1"), ("Engineer", "engineer"), ("Technician", "ctech"), ("SurvivorDivisor", "100"));
		}

		static void Check(params SideCrewInfo[] sides)
		{
			var player = new ActorInfo("player", sides);
			foreach (IRulesetLoaded<ActorInfo> side in sides)
				side.RulesetLoaded(null, player);
		}

		[Test]
		public void OneCrewForEachSideIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(Side("Allies"), Side("Soviets"), Side("Yuri")));
		}

		[Test]
		public void TwoCrewsForOneSideAreRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Side("Allies"), Side("Soviets"), Side("Allies")));
			Assert.That(error.Message, Does.Contain("player").And.Contain("`Allies`"));
		}
	}
}
