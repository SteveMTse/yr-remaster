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
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionHouseTest
	{
		[TestCase("true", true)]
		[TestCase("false", false)]
		public void ItBuildsFromTheStartIfItsPlanSaysSo(string produces, bool builds)
		{
			var plan = MissionYaml.Load(
				new MissionHouseInfo("Red"), MissionRules.Node("Red", "", MissionRules.Node("Produces", produces)));

			var house = new MissionHouse(null, plan, null, null);
			Assert.That(house.Produces, Is.EqualTo(builds));
			Assert.That(house.MakesTeams, Is.False);
			Assert.That(house.IsHunting, Is.False);
		}
	}
}
