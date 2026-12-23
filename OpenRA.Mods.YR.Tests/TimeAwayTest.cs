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

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class TimeAwayTest
	{
		RecordedSteps steps;
		TimeAway timeAway;

		[SetUp]
		public void CreateTimeAway()
		{
			steps = new RecordedSteps();
			timeAway = new TimeAway(steps);
		}

		[Test]
		public void LeavingSavesAndThenPauses()
		{
			var result = timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			Assert.That(result, Is.True);
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause" }));
		}

		[Test]
		public void AGameThatCantBeSavedIsLeftAlone()
		{
			var result = timeAway.Leave(canSave: false, playerPaused: false, WhenSaved);
			Assert.That(result, Is.False);
			Assert.That(steps.Calls, Is.Empty);
		}

		[Test]
		public void AGameThePlayerPausedIsSavedButNotPausedAgain()
		{
			var result = timeAway.Leave(canSave: true, playerPaused: true, WhenSaved);
			Assert.That(result, Is.True);
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save" }));
		}

		[Test]
		public void TheWrittenSaveIsMarkedBeforeItIsReported()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Saved();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause", "mark", "saved" }));
		}

		[Test]
		public void OnlyTheSaveTheAppLeftWithIsMarked()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Saved();
			timeAway.Saved();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause", "mark", "saved" }));
		}

		[Test]
		public void ThePlayersOwnSaveMarksNothing()
		{
			timeAway.Saved();
			Assert.That(steps.Calls, Is.Empty);
		}

		[Test]
		public void ReturningClearsTheMarkAndUnpauses()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Saved();
			timeAway.Return();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause", "mark", "saved", "clear", "unpause" }));
		}

		[Test]
		public void AReturnBeforeTheSaveMarksNothingButStillUnpauses()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Return();
			timeAway.Saved();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause", "clear", "unpause" }));
		}

		[Test]
		public void AReturnWithNothingLeftKeepsTheMark()
		{
			timeAway.Return();
			Assert.That(steps.Calls, Is.Empty);
		}

		[Test]
		public void AReturnKeepsThePlayersOwnPause()
		{
			timeAway.Leave(canSave: true, playerPaused: true, WhenSaved);
			timeAway.Saved();
			timeAway.Return();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "mark", "saved", "clear" }));
		}

		[Test]
		public void AReturnFromAGameThatCouldntBeSavedDoesNothing()
		{
			timeAway.Leave(canSave: false, playerPaused: false, WhenSaved);
			timeAway.Return();
			Assert.That(steps.Calls, Is.Empty);
		}

		[Test]
		public void ASecondReturnDoesNothingMore()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Return();
			timeAway.Return();
			Assert.That(steps.Calls, Is.EqualTo(new[] { "save", "pause", "clear", "unpause" }));
		}

		[Test]
		public void TheAppCanLeaveAgainAfterReturning()
		{
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Saved();
			timeAway.Return();
			timeAway.Leave(canSave: true, playerPaused: false, WhenSaved);
			timeAway.Saved();
			Assert.That(steps.Calls, Is.EqualTo(new[]
			{
				"save", "pause", "mark", "saved", "clear", "unpause",
				"save", "pause", "mark", "saved"
			}));
		}

		void WhenSaved()
		{
			steps.Calls.Add("saved");
		}

		sealed class RecordedSteps : ITimeAwaySteps
		{
			public readonly List<string> Calls = new();

			public void RequestSave() => Calls.Add("save");
			public void Pause() => Calls.Add("pause");
			public void Unpause() => Calls.Add("unpause");
			public void MarkTheSave() => Calls.Add("mark");
			public void ClearTheMark() => Calls.Add("clear");
		}
	}
}
