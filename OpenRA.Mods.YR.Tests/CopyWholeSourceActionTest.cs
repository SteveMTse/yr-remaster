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
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using NUnit.Framework;
using OpenRA.Mods.Common.Widgets.Logic;
using OpenRA.Mods.YR.Installer;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CopyWholeSourceActionTest
	{
		const string Texts = @"
label-copying-filename = Copying { $filename }
label-copying-filename-progress = Copying { $filename }, { $progress } %
";

		string root;
		string release;
		string content;

		// The engine's copying names each file with a text of the mod's, which only a game that has started has loaded.
		static void SetTexts(FluentBundle bundle)
		{
			typeof(FluentProvider).GetField("modFluentBundle", BindingFlags.NonPublic | BindingFlags.Static).SetValue(null, bundle);
		}

		[OneTimeSetUp]
		public void StandInForTheGame()
		{
			SetTexts(new FluentBundle("en", Texts, e => throw new InvalidDataException(e.Message)));
			Log.AddChannel("install", null);
		}

		[OneTimeTearDown]
		public void ForgetTheTexts()
		{
			SetTexts(null);
		}

		[SetUp]
		public void CreateFolders()
		{
			root = Path.Combine(Path.GetTempPath(), Path.GetRandomFileName());
			release = Path.Combine(root, "release");
			content = Path.Combine(root, "Content", "yr");
			Directory.CreateDirectory(Path.Combine(release, "Data"));
		}

		[TearDown]
		public void DeleteFolders()
		{
			Directory.Delete(root, recursive: true);
		}

		// A release may have a file in another folder than the content, by another name and in another case.
		string Source(string name)
		{
			return Path.Combine(release, "Data", "ORIGINAL-" + name.ToUpperInvariant());
		}

		string Target(string name)
		{
			return Path.Combine(content, name);
		}

		List<string> Install(Action<string> updateMessage, List<string> extracted, params string[] names)
		{
			return Install(new CopyWholeSourceAction(), updateMessage, extracted, names);
		}

		List<string> Install(CopyWholeSourceAction action, Action<string> updateMessage, List<string> extracted, params string[] names)
		{
			var files = new MiniYaml("data", names.Select(name => new MiniYamlNode(Target(name), "original-" + name)));
			action.RunActionOnSource(files, release, null, extracted, updateMessage);
			return extracted;
		}

		string[] Installed()
		{
			return Directory.GetFileSystemEntries(content).OrderBy(path => path, StringComparer.Ordinal).ToArray();
		}

		// The one file under the content folder, wherever it lies there.
		string CopyInProgress()
		{
			return Directory.GetFiles(content, "*", SearchOption.AllDirectories).Single();
		}

		[Test]
		public void AFileGetsItsNameOnceItIsWhole()
		{
			File.WriteAllText(Source("game.mix"), "the game");

			var messages = new List<string>();
			var extracted = Install(
				message =>
				{
					messages.Add(message);
					Assert.That(File.Exists(Target("game.mix")), Is.False);
				},
				new List<string>(),
				"game.mix");

			Assert.That(messages, Is.EqualTo(new[] { "Copying game.mix" }));
			Assert.That(File.ReadAllText(Target("game.mix")), Is.EqualTo("the game"));
			Assert.That(Installed(), Is.EqualTo(new[] { Target("game.mix") }));
			Assert.That(extracted, Is.EqualTo(new[] { Target("game.mix") }));
		}

		[Test]
		public void TheCopiedFileItselfGetsTheName()
		{
			// A second copy would have its name before it is whole. A hard link stays with the file and not with a copy of it.
			File.WriteAllText(Source("game.mix"), "the game");
			var link = Path.Combine(root, "link");
			void LinkToTheCopy(string message)
			{
				using (var ln = Process.Start("ln", new[] { CopyInProgress(), link }))
					ln.WaitForExit();
			}

			Install(LinkToTheCopy, new List<string>(), "game.mix");
			File.AppendAllText(link, ", and what was written to the link");
			Assert.That(File.ReadAllText(Target("game.mix")), Is.EqualTo("the game, and what was written to the link"));
		}

		[Test]
		public void AnInstalledFileIsLeftAlone()
		{
			File.WriteAllText(Source("game.mix"), "the game");
			File.WriteAllText(Source("music.mix"), "the music");
			Directory.CreateDirectory(content);
			File.WriteAllText(Target("game.mix"), "installed before");

			var messages = new List<string>();
			var extracted = Install(messages.Add, new List<string>(), "game.mix", "music.mix");

			Assert.That(messages, Is.EqualTo(new[] { "Copying music.mix" }));
			Assert.That(File.ReadAllText(Target("game.mix")), Is.EqualTo("installed before"));
			Assert.That(File.ReadAllText(Target("music.mix")), Is.EqualTo("the music"));
			Assert.That(extracted, Is.EqualTo(new[] { Target("music.mix") }));
		}

		[Test]
		public void AnAttemptThatWasCutOffIsStartedOver()
		{
			File.WriteAllText(Source("game.mix"), "the game");
			string partial = null;
			Install(_ => partial = CopyInProgress(), new List<string>(), "game.mix");

			// What a power cut leaves behind, and more of it than the file has.
			File.Delete(Target("game.mix"));
			Directory.CreateDirectory(Path.GetDirectoryName(partial));
			File.WriteAllText(partial, "the start of another release's file");

			Install(_ => { }, new List<string>(), "game.mix");
			Assert.That(File.ReadAllText(Target("game.mix")), Is.EqualTo("the game"));
			Assert.That(Installed(), Is.EqualTo(new[] { Target("game.mix") }));
		}

		[Test]
		public void AFailureInTheMiddleOfAFileLeavesNothingOfIt()
		{
			File.WriteAllText(Source("first.mix"), "a small file");
			using (var source = File.Create(Source("second.mix")))
				source.SetLength(InstallFromSourceLogic.ShowPercentageThreshold);

			var extracted = new List<string>();
			static void FailHalfway(string message)
			{
				if (message == "Copying second.mix, 50 %")
					throw new IOException("The disk is full.");
			}

			Assert.That(
				() => Install(FailHalfway, extracted, "first.mix", "second.mix"),
				Throws.TypeOf<IOException>().With.Message.EqualTo("The disk is full."));

			// The installer deletes what the list names, so it must name the whole file and nothing that isn't there.
			Assert.That(Installed(), Is.EqualTo(new[] { Target("first.mix") }));
			Assert.That(extracted, Is.EqualTo(new[] { Target("first.mix") }));
		}

		[Test]
		public void AFileThatCannotBeFlushedGetsNoName()
		{
			// The copy is opened once more to put it on the disk. That fails when it has become read-only.
			File.WriteAllText(Source("game.mix"), "the game");

			var extracted = new List<string>();
			Assert.That(
				() => Install(_ => File.SetAttributes(CopyInProgress(), FileAttributes.ReadOnly), extracted, "game.mix"),
				Throws.InstanceOf<UnauthorizedAccessException>());

			Assert.That(Installed(), Is.Empty);
			Assert.That(extracted, Is.Empty);
		}

		[Test]
		public void AFileThatCannotGetItsNameIsNotListed()
		{
			// The installer deletes what the list names, and deleting a folder as a file would stop it for good.
			File.WriteAllText(Source("game.mix"), "the game");
			Directory.CreateDirectory(Target("game.mix"));

			var extracted = new List<string>();
			Assert.That(() => Install(_ => { }, extracted, "game.mix"), Throws.InstanceOf<IOException>());
			Assert.That(Installed(), Is.EqualTo(new[] { Target("game.mix") }));
			Assert.That(extracted, Is.Empty);
		}

		[Test]
		public void AFileThatTheReleaseLacksIsNamedAndLeavesNothing()
		{
			// The engine's copy would fail with no word of which file it missed.
			var extracted = new List<string>();
			Assert.That(
				() => Install(_ => { }, extracted, "game.mix"),
				Throws.TypeOf<FileNotFoundException>()
					.With.Property(nameof(FileNotFoundException.FileName)).EqualTo(Path.Combine(release, "data", "original-game.mix")));
			Assert.That(Directory.Exists(content), Is.False);
			Assert.That(extracted, Is.Empty);
		}

		[Test]
		public void EachFileIsDownloadedBeforeItIsCopied()
		{
			// A file that is only in the cloud is on the device by its name, without its contents.
			File.WriteAllText(Source("first.dat"), "");
			File.WriteAllText(Source("second.dat"), "");
			var filesApp = new FolderAccessStandIn { Downloading = path => File.WriteAllText(path, "downloaded") };

			Install(new CopyWholeSourceAction(filesApp), _ => { }, new List<string>(), "first.dat", "second.dat");
			Assert.That(filesApp.Downloaded, Is.EqualTo(new[] { Source("first.dat"), Source("second.dat") }).IgnoreCase);
			Assert.That(File.ReadAllText(Target("first.dat")), Is.EqualTo("downloaded"));
			Assert.That(File.ReadAllText(Target("second.dat")), Is.EqualTo("downloaded"));
		}

		[Test]
		public void AFileThatTheFolderShowsAsAStandInIsDownloadedByItsOwnName()
		{
			// iCloud Drive may show a file that is only in the cloud as a hidden stand-in until it is downloaded, and knows
			// the file by its own name only, in its own case.
			File.WriteAllText(Path.Combine(release, "Data", ".ORIGINAL-FIRST.DAT.icloud"), "");
			var filesApp = new FolderAccessStandIn
			{
				Downloading = path =>
				{
					if (Path.GetFileName(path) == "ORIGINAL-FIRST.DAT")
						File.WriteAllText(path, "downloaded");
				}
			};

			Install(new CopyWholeSourceAction(filesApp), _ => { }, new List<string>(), "first.dat");
			Assert.That(filesApp.Downloaded.Select(Path.GetFileName), Is.EqualTo(new[] { "ORIGINAL-FIRST.DAT" }));
			Assert.That(File.ReadAllText(Target("first.dat")), Is.EqualTo("downloaded"));
		}

		[Test]
		public void TheHostGetsThePathWithoutTheDefinitionsDot()
		{
			// The game's definitions copy from ".", the folder itself.
			File.WriteAllText(Source("first.dat"), "the game");
			var filesApp = new FolderAccessStandIn();
			var files = new MiniYaml(".", new[] { new MiniYamlNode(Target("first.dat"), "data/original-first.dat") });

			new CopyWholeSourceAction(filesApp).RunActionOnSource(files, release, null, new List<string>(), _ => { });
			Assert.That(filesApp.Downloaded, Is.EqualTo(new[] { Path.Combine(release, "data", "original-first.dat") }).IgnoreCase);
		}

		[Test]
		public void AFileThatTheReleaseLacksIsNamedAfterTheHostLookedForIt()
		{
			var written = Path.Combine(release, "data", "original-first.dat");
			var filesApp = new FolderAccessStandIn();
			Assert.That(
				() => Install(new CopyWholeSourceAction(filesApp), _ => { }, new List<string>(), "first.dat"),
				Throws.TypeOf<FileNotFoundException>().With.Property(nameof(FileNotFoundException.FileName)).EqualTo(written));
			Assert.That(filesApp.Downloaded, Is.EqualTo(new[] { written }));
			Assert.That(Directory.Exists(content), Is.False);
		}

		[Test]
		public void AFileIsNamedWhileItDownloads()
		{
			// A file that is only in the cloud may take long to arrive, while the last file's message would look stuck.
			File.WriteAllText(Source("first.dat"), "the game");
			var messages = new List<string>();
			var filesApp = new FolderAccessStandIn
			{
				Downloading = _ => Assert.That(messages, Is.EqualTo(new[] { "Copying first.dat" }))
			};

			Install(new CopyWholeSourceAction(filesApp), messages.Add, new List<string>(), "first.dat");
			Assert.That(messages, Is.EqualTo(new[] { "Copying first.dat", "Copying first.dat" }));
		}

		[Test]
		public void AnInstalledFileIsNotDownloaded()
		{
			File.WriteAllText(Source("first.dat"), "the game");
			Directory.CreateDirectory(content);
			File.WriteAllText(Target("first.dat"), "installed before");

			var filesApp = new FolderAccessStandIn();
			Install(new CopyWholeSourceAction(filesApp), _ => { }, new List<string>(), "first.dat");
			Assert.That(filesApp.Downloaded, Is.Empty);
		}

		[Test]
		public void AFileThatCannotBeDownloadedStopsTheRunBeforeItIsWritten()
		{
			File.WriteAllText(Source("first.dat"), "the game");
			File.WriteAllText(Source("second.dat"), "");
			var filesApp = new FolderAccessStandIn
			{
				Downloading = path =>
				{
					if (path.EndsWith("second.dat", StringComparison.OrdinalIgnoreCase))
						throw new IOException("The network is down.");
				}
			};

			var extracted = new List<string>();
			Assert.That(
				() => Install(new CopyWholeSourceAction(filesApp), _ => { }, extracted, "first.dat", "second.dat"),
				Throws.TypeOf<IOException>().With.Message.EqualTo("The network is down."));

			Assert.That(Installed(), Is.EqualTo(new[] { Target("first.dat") }));
			Assert.That(extracted, Is.EqualTo(new[] { Target("first.dat") }));
		}

		[Test]
		public void AReleaseInsideAFolderThatCannotBeListedIsCopied()
		{
			File.WriteAllText(Source("first.dat"), "the game");
			Directory.CreateDirectory(content);

			using (new UnlistableFolder(root))
				Install(_ => { }, new List<string>(), "first.dat");

			Assert.That(File.ReadAllText(Target("first.dat")), Is.EqualTo("the game"));
		}

		[Test]
		public void TheGameDownloadsThroughTheHostsWayToFolders()
		{
			File.WriteAllText(Source("first.dat"), "the game");
			var filesApp = new FolderAccessStandIn();
			FolderAccess.Current = filesApp;
			try
			{
				Install(_ => { }, new List<string>(), "first.dat");
			}
			finally
			{
				FolderAccess.Current = null;
			}

			Assert.That(filesApp.Downloaded, Is.EqualTo(new[] { Source("first.dat") }).IgnoreCase);
		}

		[Test]
		public void ACopyThatDiffersFromTheGamesFileGetsNoName()
		{
			// A read that went wrong, as a cloud's might: the game's file changes under the copy.
			using (var source = File.Create(Source("first.dat")))
				source.SetLength(InstallFromSourceLogic.ShowPercentageThreshold);

			void ChangeTheGamesFile(string message)
			{
				if (!message.EndsWith(", 100 %", StringComparison.Ordinal))
					return;

				// The copy still reads the file, which a writer that shares it with no one would have to wait for.
				var path = Source("first.dat");
				using (var source = new FileStream(path, FileMode.Open, FileAccess.Write, FileShare.ReadWrite))
					source.WriteByte(1);
			}

			var extracted = new List<string>();
			Assert.That(() => Install(ChangeTheGamesFile, extracted, "first.dat"), Throws.TypeOf<InvalidDataException>());
			Assert.That(Installed(), Is.Empty);
			Assert.That(extracted, Is.Empty);
		}
	}
}
