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
	}
}
