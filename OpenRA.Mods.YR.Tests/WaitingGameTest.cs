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
using System.Collections.Generic;
using System.IO;
using System.Text;
using NUnit.Framework;
using OpenRA.Mods.YR.Traits;
using OpenRA.Network;

namespace OpenRA.Mods.YR.Tests
{
	// The main menu's Continue (D-294) offers only a save it can load: the others are forgotten with their mark, so
	// that the menu doesn't offer them at every start.
	[TestFixture]
	public class WaitingGameTest
	{
		string folder;

		// A save that is forgotten is written to the debug log.
		[OneTimeSetUp]
		public void AddTheLogsChannel() => Log.AddChannel("debug", null);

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

		static MapPreview NoMapToLookUp(string uid)
		{
			Assert.Fail($"The map {uid} was looked up.");
			return null;
		}

		// A save as GameSave writes one, with no orders, empty slots and no trait data: all that the menu reads of it is
		// its map.
		static void WriteSave(string path, string mapUid)
		{
			using (var file = File.Create(path))
			{
				file.Write(GameSave.MetadataMarker);
				file.Write(0);
				file.Write(0);
				file.Write(new byte[Order.SyncHashOrderLength], 0, Order.SyncHashOrderLength);
				var settings = new List<MiniYamlNode> { new Session.Global { Map = mapUid }.Serialize() };
				file.WriteLengthPrefixedString(Encoding.UTF8, settings.WriteToString());
				file.WriteLengthPrefixedString(Encoding.UTF8, "");
				file.WriteLengthPrefixedString(Encoding.UTF8, "");
				var traitDataOffset = (int)file.Length;
				file.Write(GameSave.TraitDataMarker);
				file.WriteLengthPrefixedString(Encoding.UTF8, "");

				// Where the metadata starts, after the orders, of which there are none, and where the trait data starts.
				file.Write(0);
				file.Write(traitDataOffset);
				file.Write(GameSave.EOFMarker);
			}
		}

		[Test]
		public void NothingWaitsWithoutAMark()
		{
			File.WriteAllText(Path.Combine(folder, InterruptedGame.SaveFileName), "save data");

			Assert.That(ResumableGame.FindWaitingGame(new InterruptedGame(folder), NoMapToLookUp), Is.Null);
		}

		[Test]
		public void NothingWaitsBeforeAnySave()
		{
			var files = new InterruptedGame(Path.Combine(folder, "not made yet"));

			Assert.That(ResumableGame.FindWaitingGame(files, NoMapToLookUp), Is.Null);
		}

		[Test]
		public void AMarkWhoseSaveHasGoneIsForgotten()
		{
			var files = new InterruptedGame(folder);
			files.Mark();

			Assert.That(ResumableGame.FindWaitingGame(files, NoMapToLookUp), Is.Null);
			Assert.That(File.Exists(MarkPath), Is.False);
		}

		// Shorter than a save's end, and longer without a save's markers, as the app's end can leave one.
		[TestCase("")]
		[TestCase("cut")]
		[TestCase("not a game save, though longer than its end")]
		public void ASaveThatCantBeReadIsForgottenWithItsMark(string text)
		{
			var files = new InterruptedGame(folder);
			File.WriteAllText(files.SavePath, text);
			files.Mark();

			Assert.That(ResumableGame.FindWaitingGame(files, NoMapToLookUp), Is.Null);
			Assert.That(File.Exists(MarkPath), Is.False);
			Assert.That(files.Peek(), Is.Null);
		}

		[Test]
		public void ASaveWhoseMapHasGoneIsForgottenWithItsMark()
		{
			var files = new InterruptedGame(folder);
			WriteSave(files.SavePath, "a map that has gone");
			files.Mark();
			string asked = null;

			Assert.That(ResumableGame.FindWaitingGame(files, uid =>
			{
				asked = uid;
				return null;
			}), Is.Null);
			Assert.That(asked, Is.EqualTo("a map that has gone"));
			Assert.That(File.Exists(MarkPath), Is.False);
		}

		// The main menu's Load game panel can delete or rename the save while the menu waits behind it, so the menu looks
		// for the game again as it shows again, and Continue as its button is tapped, which forgets a save that has gone
		// with its mark.
		[TestCase(false)]
		[TestCase(true)]
		public void ASaveThatGoesOnceTheMenuFoundItIsForgottenWithItsMark(bool renamed)
		{
			var files = new InterruptedGame(folder);
			WriteSave(files.SavePath, "the saved map");
			files.Mark();
			var map = new MapPreview(null, "the saved map", MapGridType.RectangularIsometric, null);
			Assert.That(ResumableGame.FindWaitingGame(files, uid => uid == map.Uid ? map : null), Is.Not.Null);

			if (renamed)
				File.Move(files.SavePath, Path.Combine(folder, "renamed.orasav"));
			else
				File.Delete(files.SavePath);

			Assert.That(files.Peek(), Is.Null);
			Assert.That(ResumableGame.FindWaitingGame(files, NoMapToLookUp), Is.Null);
			Assert.That(File.Exists(MarkPath), Is.False);
		}

		[Test]
		public void AReadableSaveOfAnAvailableMapWaitsWithItsMarkKept()
		{
			var files = new InterruptedGame(folder);
			WriteSave(files.SavePath, "the saved map");
			files.Mark();
			var map = new MapPreview(null, "the saved map", MapGridType.RectangularIsometric, null);

			var waiting = ResumableGame.FindWaitingGame(files, uid => uid == map.Uid ? map : null);

			Assert.That(waiting, Is.Not.Null);
			Assert.That(waiting.SavePath, Is.EqualTo(files.SavePath));
			Assert.That(waiting.Map, Is.SameAs(map));
			Assert.That(waiting.IsMission, Is.False);
			Assert.That(File.Exists(MarkPath), Is.True);
		}
	}
}
