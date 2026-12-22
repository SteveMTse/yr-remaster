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
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using static OpenRA.Mods.YR.Tests.MissionRules;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionGoalBookTest
	{
		readonly List<string> log = new();

		[SetUp]
		public void ForgetWhatWasTold()
		{
			log.Clear();
		}

		/// <summary>A goal's data, with the fields given as their name and value, such as "GivenBy=a".</summary>
		static string Goal(string id, params string[] fields)
		{
			var lines = new List<string> { $"\t{id}:", $"\t\tText: {id}" };
			foreach (var field in fields)
				lines.Add("\t\t" + field.Replace("=", ": "));

			return string.Join("\n", lines);
		}

		/// <summary>The book of a mission with these goals, which logs what it tells.</summary>
		MissionGoalBook Book(params string[] goals)
		{
			var info = Load<MissionGoalsInfo>("Goals:\n" + string.Join("\n", goals) + "\n");
			return new MissionGoalBook(info.Goals, g => log.Add("+" + g.Id), g => log.Add("!" + g.Id));
		}

		[Test]
		public void OnlyAGoalThatNoTriggerGivesIsThereFromTheStart()
		{
			Book(Goal("win"), Goal("later", "GivenBy=a"), Goal("help", "IsRequired=false"));
			Assert.That(log, Is.EqualTo(new[] { "+win", "+help" }));
		}

		[Test]
		public void AGoalIsGivenOnceByTheFirstOfItsTriggers()
		{
			var book = Book(Goal("win"), Goal("later", "GivenBy=a, b"));
			book.Note("x");
			Assert.That(log, Is.EqualTo(new[] { "+win" }));

			book.Note("b");
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+win", "+later" }));
		}

		[Test]
		public void AGoalIsReachedOnceByTheFirstOfItsTriggers()
		{
			var book = Book(Goal("win"), Goal("base", "ReachedBy=a, b"));
			book.Note("b");
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+win", "+base", "!base" }));
		}

		[Test]
		public void TheLastOpenRequiredGoalWaitsForTheWin()
		{
			var book = Book(Goal("win", "ReachedBy=a"), Goal("help", "IsRequired=false"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+win", "+help" }), "the engine would end the game with it");

			book.Win();
			Assert.That(log, Is.EqualTo(new[] { "+win", "+help", "!win", "!help" }));
		}

		[Test]
		public void AGoalThatWaitedIsClosedOnceThereIsAnotherToReach()
		{
			var book = Book(Goal("first", "ReachedBy=a"), Goal("second", "GivenBy=b"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+first" }));

			book.Note("b");
			Assert.That(log, Is.EqualTo(new[] { "+first", "+second", "!first" }));
		}

		[Test]
		public void OneTriggerReachesAGoalAndGivesTheNext()
		{
			var book = Book(Goal("first", "ReachedBy=a"), Goal("second", "GivenBy=a"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+first", "+second", "!first" }));
		}

		[Test]
		public void OfTwoThatAreReachedTogetherOneStaysOpen()
		{
			var book = Book(Goal("first", "ReachedBy=a"), Goal("second", "ReachedBy=a"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+first", "+second", "!first" }));
			Assert.That(book.FirstOpen.Id, Is.EqualTo("second"));
		}

		[Test]
		public void AnOptionalGoalIsClosedAtAnyTime()
		{
			var book = Book(Goal("win"), Goal("help", "IsRequired=false", "ReachedBy=a"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+win", "+help", "!help" }));
		}

		[Test]
		public void AGoalReachedBeforeItIsGivenIsClosedAsItComes()
		{
			var book = Book(Goal("win"), Goal("later", "GivenBy=b", "ReachedBy=a"));
			book.Note("a");
			Assert.That(log, Is.EqualTo(new[] { "+win" }));

			book.Note("b");
			Assert.That(log, Is.EqualTo(new[] { "+win", "+later", "!later" }));
		}

		[Test]
		public void TheWinLeavesWhatThePlayerDidNotDo()
		{
			var book = Book(
				Goal("win"), Goal("never", "GivenBy=a"), Goal("rescue", "IsRequired=false", "ReachedBy=b"),
				Goal("survive", "IsRequired=false"));
			book.Win();
			Assert.That(log, Is.EqualTo(new[] { "+win", "+rescue", "+survive", "!win", "!survive" }));
		}

		[Test]
		public void ADefeatFailsTheFirstRequiredGoalThatIsOpen()
		{
			var book = Book(
				Goal("help", "IsRequired=false"), Goal("base", "ReachedBy=a"), Goal("later", "GivenBy=b"), Goal("win"));
			Assert.That(book.FirstOpen.Id, Is.EqualTo("base"));

			book.Note("a");
			Assert.That(book.FirstOpen.Id, Is.EqualTo("win"));

			book.Note("b");
			Assert.That(book.FirstOpen.Id, Is.EqualTo("later"));
		}
	}
}
