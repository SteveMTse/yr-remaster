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
			var files = new MiniYaml("data", names.Select(name => new MiniYamlNode(Target(name), "original-" + name)));
			new CopyWholeSourceAction().RunActionOnSource(files, release, null, extracted, updateMessage);
			return extracted;
		}

		string[] Installed()
		{
			return Directory.GetFileSystemEntries(content).OrderBy(path => path, StringComparer.Ordinal).ToArray();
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
			Install(_ => partial = Directory.GetFiles(content, "*", SearchOption.AllDirectories).Single(), new List<string>(), "game.mix");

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
		public void AFileThatTheReleaseLacksLeavesNothing()
		{
			var extracted = new List<string>();
			Assert.That(() => Install(_ => { }, extracted, "game.mix"), Throws.Exception);
			Assert.That(Installed(), Is.Empty);
			Assert.That(extracted, Is.Empty);
		}
	}
}
