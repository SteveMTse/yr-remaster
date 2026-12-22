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
	public class MissionCensusTest
	{
		const MissionForces Factory = MissionForces.Buildings | MissionForces.Factories;

		[Test]
		public void AHouseThatNeverHadAnythingHasNothing()
		{
			var census = new MissionCensus<string>();
			Assert.That(census.Count("Blue", MissionForces.Infantry | Factory), Is.Zero);
			Assert.That(census.CountLost("Blue", MissionForces.Infantry), Is.Zero);
			Assert.That(census.CountType("Blue", "tank"), Is.Zero);
			Assert.That(census.CountType("tank"), Is.Zero);
		}

		[Test]
		public void ForcesAreCountedByKindForEachHouse()
		{
			var census = new MissionCensus<string>();
			census.Add("Blue", MissionForces.Infantry, "soldier");
			census.Add("Blue", MissionForces.Vehicles, "tank");
			census.Add("Blue", MissionForces.Vehicles, "truck");
			census.Add("Red", MissionForces.Vehicles, "tank");
			Assert.That(census.Count("Blue", MissionForces.Infantry), Is.EqualTo(1));
			Assert.That(census.Count("Blue", MissionForces.Vehicles), Is.EqualTo(2));
			Assert.That(census.Count("Blue", MissionForces.Infantry | MissionForces.Vehicles), Is.EqualTo(3));
			Assert.That(census.Count("Red", MissionForces.Infantry | MissionForces.Vehicles), Is.EqualTo(1));
		}

		[Test]
		public void AFactoryIsABuildingAsWell()
		{
			var census = new MissionCensus<string>();
			census.Add("Blue", Factory, "barracks");
			census.Add("Blue", MissionForces.Buildings, "wall");
			Assert.That(census.Count("Blue", MissionForces.Buildings), Is.EqualTo(2));
			Assert.That(census.Count("Blue", MissionForces.Factories), Is.EqualTo(1));
		}

		[Test]
		public void TypesAreCountedForAHouseAndForAll()
		{
			var census = new MissionCensus<string>();
			census.Add("Blue", MissionForces.Vehicles, "tank");
			census.Add("Red", MissionForces.Vehicles, "tank");
			census.Add("Red", MissionForces.Vehicles, "tank");
			census.Remove("Red", MissionForces.Vehicles, "tank");
			Assert.That(census.CountType("Blue", "tank"), Is.EqualTo(1));
			Assert.That(census.CountType("Red", "tank"), Is.EqualTo(1));
			Assert.That(census.CountType("tank"), Is.EqualTo(2));
			Assert.That(census.CountType("truck"), Is.Zero);
		}

		[Test]
		public void WhatIsLostStaysCounted()
		{
			var census = new MissionCensus<string>();
			census.Add("Blue", Factory, "barracks");
			census.Remove("Blue", Factory, "barracks");
			census.Lose("Blue", Factory);
			census.Lose("Blue", MissionForces.Infantry);
			Assert.That(census.Count("Blue", MissionForces.Buildings), Is.Zero);
			Assert.That(census.CountLost("Blue", MissionForces.Buildings), Is.EqualTo(1));
			Assert.That(census.CountLost("Blue", MissionForces.Buildings | MissionForces.Infantry), Is.EqualTo(2));
			Assert.That(census.CountLost("Red", MissionForces.Buildings), Is.Zero);
		}
	}
}
