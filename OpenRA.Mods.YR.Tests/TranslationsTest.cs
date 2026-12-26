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
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	// The interface in other languages (engine patch 0144, D-423): which files a language loads, and that each Chinese
	// file parses as the game parses it. The engine only logs a message it can't parse and shows the English instead.
	[TestFixture]
	public class TranslationsTest
	{
		static readonly string[] OwnFiles = { "common|fluent/common.ftl", "yr|fluent/chrome.ftl" };

		static FluentLanguages Chinese()
		{
			var yaml = MiniYaml.FromString(
				"FluentLanguages:\n\tzh:\n\t\tName: 简体中文\n\t\tFiles: yr|fluent/zh/common.ftl, yr|fluent/zh/chrome.ftl\n",
				"test");
			return FieldLoader.Load<FluentLanguages>(yaml[0].Value);
		}

		[Test]
		public void AChosenLanguageLoadsItsFilesAfterTheModsOwn()
		{
			var (culture, files) = Chinese().Interface("zh", "en", OwnFiles);
			Assert.That(culture, Is.EqualTo("zh"));
			Assert.That(files, Is.EqualTo(new[]
			{
				"common|fluent/common.ftl", "yr|fluent/chrome.ftl", "yr|fluent/zh/common.ftl", "yr|fluent/zh/chrome.ftl"
			}));
		}

		[TestCase(null)]
		[TestCase("")]
		[TestCase("fr")]
		public void NoLanguageOrOneTheModLacksIsTheModsOwn(string language)
		{
			Assert.That(Chinese().Interface(language, "en", OwnFiles), Is.EqualTo(("en", OwnFiles)));
		}

		[Test]
		public void AModWithoutLanguagesIsItsOwnInAnyLanguage()
		{
			// A content installer has no FluentLanguages module; the engine creates it with its defaults.
			Assert.That(new FluentLanguages().Interface("zh", "en", OwnFiles), Is.EqualTo(("en", OwnFiles)));
		}

		[TestCaseSource(nameof(ChineseFiles))]
		public void EveryChineseFileParses(string name)
		{
			var errors = new List<string>();
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "zh", name);
			_ = new FluentBundle("zh", File.ReadAllText(path), e => errors.Add(e.Message));
			Assert.That(errors, Is.Empty);
		}

		static IEnumerable<string> ChineseFiles => Directory
			.GetFiles(Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "zh"), "*.ftl")
			.Select(Path.GetFileName)
			.OrderBy(name => name, StringComparer.Ordinal);
	}
}
