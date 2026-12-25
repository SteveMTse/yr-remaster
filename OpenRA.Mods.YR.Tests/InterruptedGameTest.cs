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

using System;
using System.IO;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class InterruptedGameTest
	{
		string folder;

		[SetUp]
		public void CreateFolder()
		{
			folder = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString());
			Directory.CreateDirectory(folder);
		}

		[TearDown]
		public void DeleteFolder()
		{
			if (Directory.Exists(folder))
				Directory.Delete(folder, recursive: true);
		}

		string MarkPath => Path.Combine(folder, "autosave.resume");

		void WriteSave(string text)
		{
			File.WriteAllText(Path.Combine(folder, InterruptedGame.SaveFileName), text);
		}

		[Test]
		public void TheSaveIsTheAutosaveInTheFolder()
		{
			var game = new InterruptedGame(folder);
			Assert.That(game.SavePath, Is.EqualTo(Path.Combine(folder, "autosave.orasav")));
			Assert.That(InterruptedGame.SaveFileName, Is.EqualTo("autosave.orasav"));
		}

		[Test]
		public void AnEmptyFolderHasNothingWaiting()
		{
			var game = new InterruptedGame(folder);
			Assert.That(game.Peek(), Is.Null);
			Assert.That(Directory.GetFiles(folder), Is.Empty);
		}

		[Test]
		public void AnUnmarkedSaveDoesntWait()
		{
			WriteSave("save data");
			var game = new InterruptedGame(folder);
			Assert.That(game.Peek(), Is.Null);
			Assert.That(File.Exists(game.SavePath), Is.True);
		}

		[Test]
		public void AMarkedSaveWaitsWithItsMarkKept()
		{
			WriteSave("save data");
			var game = new InterruptedGame(folder);
			game.Mark();
			Assert.That(game.Peek(), Is.EqualTo(game.SavePath));
			Assert.That(File.Exists(MarkPath), Is.True);
			Assert.That(File.Exists(game.SavePath), Is.True);
		}

		[Test]
		public void AMarkedSaveWaitsAtEveryLookUntilItsMarkIsCleared()
		{
			// The menu looks at each start, and a game started another way leaves the mark.
			WriteSave("save data");
			var game = new InterruptedGame(folder);
			game.Mark();
			Assert.That(game.Peek(), Is.EqualTo(game.SavePath));
			Assert.That(game.Peek(), Is.EqualTo(game.SavePath));
			game.Clear();
			Assert.That(game.Peek(), Is.Null);
		}

		[Test]
		public void AMarkWithoutASaveHasNothingWaiting()
		{
			var game = new InterruptedGame(folder);
			game.Mark();
			Assert.That(game.Peek(), Is.Null);
		}

		[Test]
		public void AClearedMarkLeavesTheSave()
		{
			WriteSave("save data");
			var game = new InterruptedGame(folder);
			game.Mark();
			game.Clear();
			Assert.That(File.Exists(MarkPath), Is.False);
			Assert.That(File.Exists(game.SavePath), Is.True);
		}

		[Test]
		public void ClearingWithoutAMarkIsHarmless()
		{
			var game = new InterruptedGame(folder);
			Assert.DoesNotThrow(() => game.Clear());
		}

		[Test]
		public void ClearingBeforeAnySaveIsHarmless()
		{
			// The server makes the folder with its first save, which may still be on its way as the app returns.
			var game = new InterruptedGame(Path.Combine(folder, "not made yet"));
			Assert.DoesNotThrow(() => game.Clear());
		}

		[Test]
		public void NothingWaitsBeforeAnySave()
		{
			var game = new InterruptedGame(Path.Combine(folder, "not made yet"));
			Assert.That(game.Peek(), Is.Null);
		}

		[Test]
		public void MarkingTwiceIsOneMark()
		{
			WriteSave("save data");
			var game = new InterruptedGame(folder);
			game.Mark();
			game.Mark();
			Assert.That(game.Peek(), Is.EqualTo(game.SavePath));
			game.Clear();
			Assert.That(game.Peek(), Is.Null);
		}

		[Test]
		public void MarkingMakesTheFolder()
		{
			var subfolder = Path.Combine(folder, "subfolder");
			var game = new InterruptedGame(subfolder);
			game.Mark();
			Assert.That(Directory.Exists(subfolder), Is.True);
			Assert.That(File.Exists(Path.Combine(subfolder, "autosave.resume")), Is.True);
		}

		[Test]
		public void MarkingLeavesTheSaveAsItIs()
		{
			const string Text = "save data";
			WriteSave(Text);
			var game = new InterruptedGame(folder);
			game.Mark();
			Assert.That(File.ReadAllText(game.SavePath), Is.EqualTo(Text));
		}

		[Test]
		public void TheMarkIsNoSaveForTheLoadMenu()
		{
			new InterruptedGame(folder).Mark();
			Assert.That(Directory.GetFiles(folder), Has.Length.EqualTo(1));
			Assert.That(Directory.GetFiles(folder, "*.orasav", SearchOption.AllDirectories), Is.Empty);
		}
	}
}
