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
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Support;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class AITriggerBookTest
	{
		/// <summary>AI triggers, in the order in which they are given, each with its weight and the bounds of that.</summary>
		static IReadOnlyList<MissionAITriggerInfo> Triggers(params (string Id, int Weight, int Least, int Most)[] triggers)
		{
			var text = triggers.Select(t =>
				$"\t{t.Id}:\n\t\tTeams: G\n\t\tWeight: {t.Weight}\n\t\tLeastWeight: {t.Least}\n\t\tMostWeight: {t.Most}");

			return Load<MissionHousesInfo>("AITriggers:\n" + string.Join("\n", text)).AITriggers;
		}

		static AITriggerBook Book(
			IReadOnlyList<MissionAITriggerInfo> triggers, int successDelta = 0, int failureDelta = 0, int recordPercent = 100)
		{
			return new AITriggerBook(triggers, successDelta, failureDelta, recordPercent);
		}

		/// <summary>The weight of a trigger after each of so many teams that end in the same way.</summary>
		static int[] WeightsAfter(AITriggerBook book, MissionAITriggerInfo trigger, int teams, bool hasSucceeded)
		{
			return Enumerable.Range(0, teams).Select(_ =>
			{
				book.Report(trigger, hasSucceeded);
				return book.WeightOf(trigger);
			}).ToArray();
		}

		/// <summary>The IDs of what a book gives in so many draws.</summary>
		static string[] Draws(AITriggerBook book, int draws, int seed, string except = null)
		{
			var random = new MersenneTwister(seed);
			return Enumerable.Range(0, draws).Select(_ => book.Draw(t => t.Id != except, random)?.Id).ToArray();
		}

		[Test]
		public void AMissionBeginsWithTheRulesWeightsEvenOutsideTheirBounds()
		{
			var triggers = Triggers(("a", 100, 10, 200), ("b", 300, 10, 200));
			var book = Book(triggers);
			Assert.That(triggers.Select(book.WeightOf), Is.EqualTo(new[] { 100, 300 }));
		}

		[Test]
		public void EverySuccessAddsMoreUntilTheMost()
		{
			var triggers = Triggers(("a", 100, 10, 200));
			var weights = WeightsAfter(Book(triggers, 20, -50), triggers[0], 5, true);
			Assert.That(weights, Is.EqualTo(new[] { 120, 141, 162, 184, 200 }));
		}

		[Test]
		public void AFailureTakesAwayUntilTheLeast()
		{
			var triggers = Triggers(("a", 100, 10, 200));
			Assert.That(WeightsAfter(Book(triggers, 20, -50), triggers[0], 2, false), Is.EqualTo(new[] { 50, 10 }));
		}

		[TestCase(100, 119)]
		[TestCase(300, 99)]
		public void ABadRecordMakesAFailureWorseByItsPercentage(int recordPercent, int expected)
		{
			var triggers = Triggers(("a", 100, 0, 1000));
			var book = Book(triggers, recordPercent: recordPercent);
			Assert.That(WeightsAfter(book, triggers[0], 10, true).Last(), Is.EqualTo(125));
			Assert.That(WeightsAfter(book, triggers[0], 20, false).Last(), Is.EqualTo(expected));
		}

		[Test]
		public void ATeamsEndChangesItsOwnTriggerAlone()
		{
			var triggers = Triggers(("a", 100, 0, 1000), ("b", 40, 0, 1000));
			var book = Book(triggers, 20, -50);
			book.Report(triggers[0], true);
			Assert.That(triggers.Select(book.WeightOf), Is.EqualTo(new[] { 120, 40 }));
		}

		[Test]
		public void NothingIsDrawnWhereNothingHolds()
		{
			Assert.That(Draws(Book(Triggers()), 1, 1), Is.EqualTo(new string[] { null }));
			Assert.That(Draws(Book(Triggers(("a", 10, 0, 100))), 1, 1, except: "a"), Is.EqualTo(new string[] { null }));
		}

		[Test]
		public void ATriggerWithoutWeightIsNeverDrawnNorLookedAt()
		{
			var book = Book(Triggers(("a", 10, 0, 100), ("b", 0, 0, 100), ("c", -5, 0, 100), ("d", 10, 0, 100)));
			var asked = new List<string>();
			book.Draw(t => { asked.Add(t.Id); return true; }, new MersenneTwister(1));
			Assert.That(asked, Is.EqualTo(new[] { "a", "d" }));
			Assert.That(Draws(book, 50, 1), Has.None.EqualTo("b").And.None.EqualTo("c"));
		}

		[Test]
		public void OnlyWhatHoldsIsDrawn()
		{
			var book = Book(Triggers(("a", 10, 0, 100), ("b", 10, 0, 100), ("c", 10, 0, 100)));
			Assert.That(Draws(book, 50, 1, except: "b").Distinct(), Is.EquivalentTo(new[] { "a", "c" }));
		}

		[Test]
		public void TheWeightsSayHowOftenEachIsDrawn()
		{
			var book = Book(Triggers(("a", 10, 0, 100), ("b", 30, 0, 100)));
			Assert.That(Draws(book, 4000, 1).Count(id => id == "b"), Is.InRange(2850, 3150));
		}

		[Test]
		public void TheFirstUrgentTriggerGoesBeforeAllOthers()
		{
			var book = Book(Triggers(("a", 4999, 0, 9000), ("b", 5000, 0, 9000), ("c", 6000, 0, 9000)));
			Assert.That(Draws(book, 50, 1), Is.All.EqualTo("b"));
			Assert.That(Draws(book, 50, 1, except: "b"), Is.All.EqualTo("c"));
		}

		[Test]
		public void TheSameRandomNumbersDrawTheSame()
		{
			var book = Book(Triggers(("a", 10, 0, 100), ("b", 20, 0, 100), ("c", 30, 0, 100)));
			Assert.That(Draws(book, 50, 7), Is.EqualTo(Draws(book, 50, 7)));
			Assert.That(Draws(book, 50, 7), Is.Not.EqualTo(Draws(book, 50, 8)));
		}
	}
}
