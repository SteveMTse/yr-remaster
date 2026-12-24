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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Installer;
using OpenRA.Mods.YR.Installer;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GameFolderSourceResolverTest
	{
		const string Home = "/home/tester";

		string root;

		[SetUp]
		public void CreateRoot()
		{
			root = Path.Combine(Path.GetTempPath(), Path.GetRandomFileName());
			Directory.CreateDirectory(root);
		}

		[TearDown]
		public void DeleteRoot()
		{
			Directory.Delete(root, recursive: true);
		}

		[OneTimeSetUp]
		public void StandInForTheGame()
		{
			// The installer's log, where the resolver says why it took no folder that the player chose.
			Log.AddChannel("install", null);
		}

		static ModContent.ModSource Source(string type, params (string File, string Content)[] idFiles)
		{
			var yaml = new StringBuilder("origin: Test Collection\n\tType: GameFolder\n" + type);
			if (idFiles.Length > 0)
				yaml.Append("\tIDFiles:\n");

			foreach (var (file, content) in idFiles)
				yaml.Append($"\t\t{file}: {CryptoUtil.SHA1Hash(Encoding.UTF8.GetBytes(content))}\n");

			return new ModContent.ModSource(MiniYaml.FromString(yaml.ToString(), "test")[0].Value);
		}

		static IEnumerable<string> Candidates(string type, Func<string, string> environment)
		{
			return GameFolderSourceResolver.Candidates(Source(type).Type, Home, environment);
		}

		static string NotAsked(string variable)
		{
			throw new AssertionException($"Asked for the environment variable {variable}.");
		}

		string Folder(string name, params (string File, string Content)[] files)
		{
			var folder = Path.Combine(root, name);
			Directory.CreateDirectory(folder);
			foreach (var (file, content) in files)
				File.WriteAllText(Path.Combine(folder, file), content);

			return folder;
		}

		static string Find(ModContent.ModSource source)
		{
			return new GameFolderSourceResolver().FindSourcePath(source);
		}

		static string Find(ModContent.ModSource source, IFolderAccess player)
		{
			return new GameFolderSourceResolver(player).FindSourcePath(source);
		}

		// A host whose native library lacks the picker, as an older build's would. NUnit records a failure that the
		// resolver's catch swallows.
		sealed class HostWithoutAPicker : IFolderAccess
		{
			public string AskForFolder()
			{
				throw new EntryPointNotFoundException("Unable to find an entry point named 'yrs_pick_folder'.");
			}

			public void Download(string path)
			{
				Assert.Fail("Downloaded with no folder chosen.");
			}
		}

		[Test]
		public void TheVariablesFolderComesBeforeTheOthers()
		{
			var candidates = Candidates("\t\tVariable: GAME_DIR\n\t\tFolders: /a, /b\n", v => "/value/of/" + v);
			Assert.That(candidates, Is.EqualTo(new[] { "/value/of/GAME_DIR", "/a", "/b" }));
		}

		[TestCase(null)]
		[TestCase("")]
		public void AVariableThatIsNotSetAddsNoFolder(string value)
		{
			Assert.That(Candidates("\t\tVariable: GAME_DIR\n\t\tFolders: /a\n", _ => value), Is.EqualTo(new[] { "/a" }));
		}

		[Test]
		public void FoldersAndVariableMayBothBeLeftOut()
		{
			Assert.That(Candidates("\t\tVariable: GAME_DIR\n", _ => "/a"), Is.EqualTo(new[] { "/a" }));
			Assert.That(Candidates("\t\tFolders: /a\n", NotAsked), Is.EqualTo(new[] { "/a" }));
			Assert.That(Candidates("", NotAsked), Is.Empty);
		}

		[TestCase("~", Home)]
		[TestCase("~/Games/Test", Home + "/Games/Test")]
		[TestCase("/a/~/b", "/a/~/b")]
		[TestCase("/a b/c", "/a b/c")]
		[TestCase("/a//b/../c", "/a/c")]
		public void EveryFolderIsNormalized(string written, string expected)
		{
			Assert.That(Candidates("\t\tVariable: GAME_DIR\n", _ => written), Is.EqualTo(new[] { expected }));
			Assert.That(Candidates($"\t\tFolders: {written}\n", NotAsked), Is.EqualTo(new[] { expected }));
		}

		[TestCase("Games/Test")]
		[TestCase("./Test")]
		[TestCase("~someone/Test")]
		[TestCase(" ")]
		public void AFolderThatDependsOnWhereTheGameStartedIsLeftOut(string written)
		{
			Assert.That(Candidates("\t\tVariable: GAME_DIR\n", _ => written), Is.Empty);
			Assert.That(Candidates($"\t\tFolders: /a, {written}, /b\n", NotAsked), Is.EqualTo(new[] { "/a", "/b" }));
		}

		[Test]
		public void TheFirstFolderThatHoldsTheGameIsTheSource()
		{
			var missing = Path.Combine(root, "missing");
			var empty = Folder("empty");
			var other = Folder("other", ("game.dat", "another release"));
			var game = Folder("game", ("GAME.DAT", "the game"));
			var copy = Folder("copy", ("game.dat", "the game"));

			var source = Source($"\t\tFolders: {missing}, {empty}, {other}, {game}, {copy}\n", ("game.dat", "the game"));
			Assert.That(Find(source), Is.EqualTo(game));
		}

		[Test]
		public void AFolderMustHoldEveryIdFile()
		{
			var game = Folder("game", ("a.dat", "first"), ("b.dat", "second"));
			var type = $"\t\tFolders: {game}\n";

			Assert.That(Find(Source(type, ("a.dat", "first"), ("b.dat", "second"))), Is.EqualTo(game));
			Assert.That(Find(Source(type, ("a.dat", "first"), ("b.dat", "another release"))), Is.Null);
			Assert.That(Find(Source(type, ("a.dat", "first"), ("c.dat", "third"))), Is.Null);
		}

		[Test]
		public void AFolderThatDoesNotExistIsNoSourceWithoutIdFilesEither()
		{
			var missing = Path.Combine(root, "missing");
			Assert.That(Find(Source($"\t\tFolders: {missing}\n")), Is.Null);
			Assert.That(Find(Source($"\t\tFolders: {missing}, {root}\n")), Is.EqualTo(root));
		}

		[Test]
		public void TheGamesOwnEnvironmentIsAsked()
		{
			var variable = "YR_TEST_" + Path.GetRandomFileName().Replace('.', '_');
			Environment.SetEnvironmentVariable(variable, root);
			try
			{
				Assert.That(Find(Source($"\t\tVariable: {variable}\n")), Is.EqualTo(root));
			}
			finally
			{
				Environment.SetEnvironmentVariable(variable, null);
			}
		}

		[Test]
		public void TheHomeFolderIsThePlayersOwn()
		{
			Assert.That(Find(Source("\t\tFolders: ~\n")), Is.EqualTo(Environment.GetEnvironmentVariable("HOME")));
		}

		[Test]
		public void TheInstallerListsItAmongTheDigitalInstalls()
		{
			Assert.That(new GameFolderSourceResolver().GetAvailability(), Is.EqualTo(Availability.DigitalInstall));
		}

		[Test]
		public void ThePlayerIsAskedOnlyWhenNoFolderHoldsTheGame()
		{
			var game = Folder("game", ("game.dat", "the game"));
			var player = new FolderAccessStandIn(game);

			Assert.That(Find(Source($"\t\tFolders: {game}\n", ("game.dat", "the game")), player), Is.EqualTo(game));
			Assert.That(player.Asked, Is.Zero);

			Assert.That(Find(Source($"\t\tFolders: {Folder("empty")}\n", ("game.dat", "the game")), player), Is.EqualTo(game));
			Assert.That(player.Asked, Is.EqualTo(1));
		}

		[Test]
		public void TheFolderThatThePlayerChoosesMustHoldTheGame()
		{
			var source = Source("", ("game.dat", "the game"));
			Assert.That(Find(source, new FolderAccessStandIn(Folder("other", ("game.dat", "another release")))), Is.Null);
			Assert.That(Find(source, new FolderAccessStandIn(Folder("empty"))), Is.Null);
			Assert.That(Find(source, new FolderAccessStandIn(Path.Combine(root, "missing"))), Is.Null);
		}

		[Test]
		public void APlayerWhoCancelsGivesNoFolder()
		{
			Assert.That(Find(Source("", ("game.dat", "the game")), new FolderAccessStandIn(new string[] { null })), Is.Null);
		}

		[Test]
		public void TheIdFilesAreDownloadedBeforeTheyAreChecked()
		{
			// A file that is only in the cloud is on the device by its name, without its contents.
			var game = Folder("game", ("GAME.DAT", ""), ("other.dat", ""));
			var player = new FolderAccessStandIn(game) { Downloading = path => File.WriteAllText(path, "the game") };

			Assert.That(Find(Source("", ("game.dat", "the game")), player), Is.EqualTo(game));
			Assert.That(player.Downloaded, Is.EqualTo(new[] { Path.Combine(game, "GAME.DAT") }).IgnoreCase);
		}

		[Test]
		public void AnIdFileThatTheFolderShowsAsAStandInIsDownloadedByItsOwnName()
		{
			// iCloud Drive may show a file that is only in the cloud as a hidden stand-in until it is downloaded, and knows
			// the file by its own name only, in its own case.
			var game = Folder("game", (".GAME.DAT.icloud", ""));
			var player = new FolderAccessStandIn(game)
			{
				Downloading = path =>
				{
					if (Path.GetFileName(path) == "GAME.DAT")
						File.WriteAllText(path, "the game");
				}
			};

			Assert.That(Find(Source("", ("game.dat", "the game")), player), Is.EqualTo(game));
			Assert.That(player.Downloaded, Is.EqualTo(new[] { Path.Combine(game, "GAME.DAT") }));
		}

		[Test]
		public void AFolderWhoseIdFilesCannotBeDownloadedIsNoSource()
		{
			var game = Folder("game", ("game.dat", "the game"));
			var player = new FolderAccessStandIn(game) { Downloading = _ => throw new IOException("The network is down.") };
			Assert.That(Find(Source("", ("game.dat", "the game")), player), Is.Null);
		}

		[Test]
		public void AnyFailureOfTheHostsGivesNoFolder()
		{
			// The installer's task, which nobody watches, would leave its progress bar running for good.
			var source = Source("", ("game.dat", "the game"));
			Assert.That(Find(source, new HostWithoutAPicker()), Is.Null);

			var player = new FolderAccessStandIn(Folder("game", ("game.dat", "the game")))
			{
				Downloading = _ => throw new InvalidOperationException("The provider is gone.")
			};

			Assert.That(Find(source, player), Is.Null);
		}

		[Test]
		public void AFolderInsideOneThatCannotBeListedIsFound()
		{
			var hidden = Folder("hidden");
			var game = Path.Combine(hidden, "game");
			Directory.CreateDirectory(game);
			File.WriteAllText(Path.Combine(game, "GAME.DAT"), "the game");

			using (new UnlistableFolder(hidden))
				Assert.That(Find(Source("", ("game.dat", "the game")), new FolderAccessStandIn(game)), Is.EqualTo(game));
		}

		[Test]
		public void TheGameAsksThroughTheHostsWayToFolders()
		{
			var game = Folder("game", ("game.dat", "the game"));
			FolderAccess.Current = new FolderAccessStandIn(game);
			try
			{
				Assert.That(Find(Source("", ("game.dat", "the game"))), Is.EqualTo(game));
			}
			finally
			{
				FolderAccess.Current = null;
			}
		}
	}
}
