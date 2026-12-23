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
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A building's crew (D-155): how many, which soldier each is, and the rules that refuse a crew that can't be.
	[TestFixture]
	public class BuildingCrewTest
	{
		// Refund, divisor, captured, and the count, within the default bounds of one to five.
		[TestCase(300, 100, false, ExpectedResult = 3)]
		[TestCase(399, 100, false, ExpectedResult = 3)]
		[TestCase(300, 200, false, ExpectedResult = 1)]
		[TestCase(600, 100, true, ExpectedResult = 3)]
		[TestCase(300, 100, true, ExpectedResult = 1)]
		[TestCase(50, 100, false, ExpectedResult = 1)]
		[TestCase(0, 100, false, ExpectedResult = 1)]
		[TestCase(4000, 100, false, ExpectedResult = 5)]
		[TestCase(4000, 100, true, ExpectedResult = 5)]
		[TestCase(300, 0, false, ExpectedResult = 0)]
		[TestCase(300, -5, true, ExpectedResult = 0)]
		[TestCase(int.MaxValue, int.MaxValue / 2 + 1, true, ExpectedResult = 1)]
		public int CountsTheRefundOverTheDivisor(int refund, int divisor, bool captured)
		{
			return BuildingCrew.Count(refund, divisor, captured, 1, 5);
		}

		[Test]
		public void CountsWithinTheBoundsGiven()
		{
			Assert.That(BuildingCrew.Count(1000, 100, false, 2, 4), Is.EqualTo(4));
			Assert.That(BuildingCrew.Count(10, 100, false, 2, 4), Is.EqualTo(2));
		}

		// Engineer barred, the two chances, the rolls in the order drawn, the member, and how many rolls it drew.
		[TestCase(false, 25, 15, new[] { 24 }, CrewMember.Engineer, 1)]
		[TestCase(false, 25, 15, new[] { 25, 14 }, CrewMember.Technician, 2)]
		[TestCase(false, 25, 15, new[] { 25, 15 }, CrewMember.Crew, 2)]
		[TestCase(false, 25, 0, new[] { 25 }, CrewMember.Crew, 1)]
		[TestCase(false, 0, 15, new[] { 0 }, CrewMember.Technician, 1)]
		[TestCase(false, 0, 0, new int[0], CrewMember.Crew, 0)]
		[TestCase(true, 100, 15, new[] { 14 }, CrewMember.Technician, 1)]
		[TestCase(true, 100, 0, new int[0], CrewMember.Crew, 0)]
		[TestCase(false, 100, 100, new[] { 99 }, CrewMember.Engineer, 1)]
		public void ChoosesEachChanceOnlyWhenItCanPass(
			bool engineerBarred, int engineerChance, int technicianChance, int[] rolls, CrewMember member, int drawn)
		{
			var queue = new Queue<int>(rolls);
			var chosen = BuildingCrew.Choose(engineerBarred, engineerChance, technicianChance, queue.Dequeue);
			Assert.That(chosen, Is.EqualTo(member));
			Assert.That(rolls.Length - queue.Count, Is.EqualTo(drawn));
		}

		static void Check(params (string Key, string Value)[] fields)
		{
			IRulesetLoaded<ActorInfo> info = TraitYaml.Load<BuildingCrewInfo>(fields);
			info.RulesetLoaded(null, new ActorInfo("crewtest", (TraitInfo)info));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[Test]
		public void AWholeRangeIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(("MinimumCount", "3"), ("MaximumCount", "3"), ("RefundPercent", "0"),
				("EngineerChance", "100"), ("ArmedTechnicianChance", "0"), ("SurvivalOdds", "1"), ("CapturedSurvivalOdds", "1")));
		}

		[TestCase("MinimumCount", "0", "at least 1")]
		[TestCase("MaximumCount", "0", "at least its MinimumCount, 1")]
		[TestCase("SurvivalOdds", "0", "at least 1")]
		[TestCase("CapturedSurvivalOdds", "0", "at least 1")]
		[TestCase("RefundPercent", "-1", "from 0 to 100")]
		[TestCase("RefundPercent", "101", "from 0 to 100")]
		[TestCase("EngineerChance", "-1", "from 0 to 100")]
		[TestCase("EngineerChance", "101", "from 0 to 100")]
		[TestCase("ArmedTechnicianChance", "-1", "from 0 to 100")]
		[TestCase("ArmedTechnicianChance", "101", "from 0 to 100")]
		public void AValueOutOfItsRangeIsRefused(string field, string value, string range)
		{
			var error = Assert.Throws<YamlException>(() => Check((field, value)));
			Assert.That(error.Message,
				Does.Contain("crewtest").And.Contain(field).And.Contain(range).And.Contain("was " + value));
		}

		[Test]
		public void AMaximumBelowTheMinimumIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(("MinimumCount", "4"), ("MaximumCount", "3")));
			Assert.That(error.Message, Does.Contain("MaximumCount").And.Contain("MinimumCount, 4").And.Contain("was 3"));
		}
	}
}
