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

using System.IO;
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.Common;
using OpenRA.Mods.YR.Installer;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class ContentModSourceTest
	{
		static string ContentModFile(string name, string mod = "yr-content")
		{
			return Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", mod, name);
		}

		static FluentBundle Texts(string mod)
		{
			return new FluentBundle("en", File.ReadAllText(ContentModFile("chrome.ftl", mod)), error => Assert.Fail(error.Message));
		}

		static ModContent.ModSource Source()
		{
			return new ModContent.ModSource(MiniYaml.FromFile(ContentModFile("origin.yaml")).Single().Value);
		}

		[Test]
		public void TheInstallerFindsOurClassesByTheSourcesKeys()
		{
			Assert.That(Source().Type.Value + "SourceResolver", Is.EqualTo(nameof(GameFolderSourceResolver)));

			var actions = Source().Install.SelectMany(package => package.Value.NodeWithKey("Actions").Value.Nodes);
			Assert.That(
				actions.Select(action => action.Key + "SourceAction"),
				Is.Not.Empty.And.All.EqualTo(nameof(CopyWholeSourceAction)));

			var assemblies = MiniYaml.FromFile(ContentModFile("mod.yaml")).Single(n => n.Key == "Assemblies").Value.Value;
			var assembly = typeof(GameFolderSourceResolver).Assembly.GetName().Name + ".dll";
			Assert.That(FieldLoader.GetValue<string[]>("Assemblies", assemblies), Does.Contain(assembly));
		}

		[Test]
		public void TheInstallerLooksWhereItsPromptSays()
		{
			var expected = new[] { "/value/of/YR_ORIGINAL_DIR", "/home/Games/RA2", "/Users/Shared/Games/RA2" };
			Assert.That(GameFolderSourceResolver.Candidates(Source().Type, "/home", v => "/value/of/" + v), Is.EqualTo(expected));

			var prompt = File.ReadAllText(ContentModFile("chrome.ftl"));
			Assert.That(prompt, Does.Contain(" Games/RA2 in your home folder").And.Contain(" /Users/Shared/Games/RA2"));
		}

		[TestCase("button-content-prompt-panel-advanced")]
		[TestCase("button-content-panel-check-source")]
		public void ThePromptNamesTheButtonsOfTheEnginesInstaller(string button)
		{
			Assert.That(
				Texts("yr-content").GetMessage("modcontent-installprompt"),
				Does.Contain($" {Texts("common-content").GetMessage(button)}"));
		}

		[Test]
		public void ThePromptNamesThePackagesThatTheInstallerDoesNotTick()
		{
			var texts = Texts("yr-content");
			var content = MiniYaml.FromFile(ContentModFile("mod.yaml")).Single(n => n.Key == nameof(ModContent)).Value;
			foreach (var package in FieldLoader.Load<ModContent>(content).Packages.Values.Where(p => !p.Required))
				Assert.That(texts.GetMessage("modcontent-installprompt"), Does.Contain($" Tick {texts.GetMessage(package.Title)} "));
		}
	}
}
