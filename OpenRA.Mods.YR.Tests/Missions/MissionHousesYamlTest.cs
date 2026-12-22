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

using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionHousesYamlTest
	{
		const string Houses = @"
Houses:
	Red Base:
		Cash: 5000
		TechLevel: 9
		Edge: East
		Base:
			0: gapowr
				Cell: 60,44
			1: nahand
				Cell: 62,40
		IsPlayed: true
		GuardsArea: true
		ReplacesMiners: true
		Produces: true
		RepairsBuildings: true
		FiresSuperweapons: true
	Blue:
AITriggers:
	rush:
		Name: Rush
		House: Red Base
		Teams: raiders, scouts
		TechLevel: 3
		Condition: EnemyOwns
		Type: gapowr
		Comparison: AtLeast
		Amount: 2
		Weight: 50
		LeastWeight: 20
		MostWeight: 70
		Side: Soviet
		DefendsBase: true
		Difficulties: medium, hard
	any:
		Teams: raiders
";

		static string Refusal(string old, string changed)
		{
			return Assert.Throws<YamlException>(() => Load<MissionHousesInfo>(Houses.Replace(old, changed))).Message;
		}

		[Test]
		public void EveryFieldOfAHouseIsLoaded()
		{
			var red = Load<MissionHousesInfo>(Houses).Houses[0];
			Assert.That(red.Id, Is.EqualTo("Red Base"));
			Assert.That(red.Cash, Is.EqualTo(5000));
			Assert.That(red.TechLevel, Is.EqualTo(9));
			Assert.That(red.Edge, Is.EqualTo(MapEdge.East));
			Assert.That(red.Base.Select(b => b.Type), Is.EqualTo(new[] { "gapowr", "nahand" }));
			Assert.That(red.Base.Select(b => b.Cell), Is.EqualTo(new[] { new CPos(60, 44), new CPos(62, 40) }));
			Assert.That(red.IsPlayed, Is.True);
			Assert.That(red.GuardsArea, Is.True);
			Assert.That(red.ReplacesMiners, Is.True);
			Assert.That(red.Produces, Is.True);
			Assert.That(red.RepairsBuildings, Is.True);
			Assert.That(red.FiresSuperweapons, Is.True);
		}

		// The importer leaves out what a house has without the field.
		[Test]
		public void AHouseNeedsNothingButItsName()
		{
			var blue = Load<MissionHousesInfo>(Houses).Houses[1];
			Assert.That(blue.Cash, Is.Zero);
			Assert.That(blue.TechLevel, Is.Zero);
			Assert.That(blue.Edge, Is.EqualTo(MapEdge.North));
			Assert.That(blue.Base, Is.Empty);

			var habits = new[]
			{
				blue.IsPlayed, blue.GuardsArea, blue.ReplacesMiners, blue.Produces, blue.RepairsBuildings, blue.FiresSuperweapons
			};
			Assert.That(habits, Is.All.False);
		}

		[Test]
		public void EveryFieldOfAnAITriggerIsLoaded()
		{
			var rush = Load<MissionHousesInfo>(Houses).AITriggers[0];
			Assert.That(rush.Id, Is.EqualTo("rush"));
			Assert.That(rush.Name, Is.EqualTo("Rush"));
			Assert.That(rush.House, Is.EqualTo("Red Base"));
			Assert.That(rush.Teams, Is.EqualTo(new[] { "raiders", "scouts" }));
			Assert.That(rush.TechLevel, Is.EqualTo(3));
			Assert.That(rush.Condition, Is.EqualTo(AICondition.EnemyOwns));
			Assert.That(rush.Type, Is.EqualTo("gapowr"));
			Assert.That(rush.Comparison, Is.EqualTo(AIComparison.AtLeast));
			Assert.That(rush.Amount, Is.EqualTo(2));
			Assert.That(rush.Weight, Is.EqualTo(50));
			Assert.That(rush.LeastWeight, Is.EqualTo(20));
			Assert.That(rush.MostWeight, Is.EqualTo(70));
			Assert.That(rush.Side, Is.EqualTo(AISide.Soviet));
			Assert.That(rush.DefendsBase, Is.True);
			Assert.That(rush.Difficulties, Is.EquivalentTo(new[] { "medium", "hard" }));
		}

		[Test]
		public void AnAITriggerNeedsOnlyItsTeams()
		{
			var any = Load<MissionHousesInfo>(Houses).AITriggers[1];
			Assert.That(any.House, Is.Null);
			Assert.That(any.Condition, Is.EqualTo(AICondition.Always));
			Assert.That(any.Type, Is.Null);
			Assert.That(any.Comparison, Is.EqualTo(AIComparison.Less));
			Assert.That(any.Side, Is.EqualTo(AISide.Any));
			Assert.That(any.DefendsBase, Is.False);
			Assert.That(any.Difficulties, Is.Empty);
			Assert.That(new[] { any.TechLevel, any.Amount, any.Weight, any.LeastWeight, any.MostWeight }, Is.All.Zero);
		}

		[TestCase("1: nahand", "2: nahand", "triggers.yaml:10", "Base has 2 where 1 comes next")]
		[TestCase("Cell: 62,40", "Place: 62,40", "triggers.yaml:11", "PlannedBuilding has no field Place")]
		[TestCase("				Cell: 62,40\n", "", "triggers.yaml:10", "Cell")]
		[TestCase("Teams: raiders, scouts", "Priority: 1", "triggers.yaml:23", "MissionAITriggerInfo has no field Priority")]
		[TestCase("		Teams: raiders, scouts\n", "", "triggers.yaml:20", "Teams")]
		public void WhatIsWrongIsRefusedWithItsLine(string old, string changed, string line, string reason)
		{
			Assert.That(Refusal(old, changed), Does.Contain(line).And.Contain(reason));
		}
	}
}
