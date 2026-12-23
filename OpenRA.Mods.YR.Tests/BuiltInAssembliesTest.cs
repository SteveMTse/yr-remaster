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
using System.IO;
using System.Reflection;
using System.Text;
using NUnit.Framework;
using OpenRA.Mods.YR.Installer;
using OpenRA.Platforms.Null;

namespace OpenRA.Mods.YR.Tests
{
	// Engine patch 0120: a host that can't run code loaded from files, as on iOS, gives the engine the assemblies it
	// has built in. No file of these names exists next to the tests, so a test passes only if nothing reads one.
	[TestFixture]
	public class BuiltInAssembliesTest
	{
		const string BuiltInRenderer = "BuiltInOnly";
		const string BuiltInRendererFile = "OpenRA.Platforms.BuiltInOnly.dll";
		const string BuiltInModFile = "OpenRA.Mods.BuiltInOnly.dll";

		static readonly Assembly NullRenderer = typeof(NullPlatform).Assembly;
		static readonly Assembly YrMod = typeof(GameFolderSourceResolver).Assembly;

		[TearDown]
		public void LoadFromFilesAgain()
		{
			Platform.BuiltInAssemblies = null;
		}

		static Manifest ManifestNaming(string assembly)
		{
			var files = new InMemoryFiles
			{
				["mod.yaml"] = Encoding.UTF8.GetBytes(
					"Metadata:\n\tTitle: built-in-assemblies-test\n\tVersion: test\n" +
					"FileSystem: DefaultFileSystem\nLoadScreen: BlankLoadScreen\n" +
					$"Assemblies: {assembly}\n")
			};

			return new Manifest("built-in-assemblies-test", files);
		}

		[Test]
		public void TheRendererIsTheAssemblyTheHostBuiltIn()
		{
			Assert.That(File.Exists(Path.Combine(Platform.BinDir, BuiltInRendererFile)), Is.False);
			Platform.BuiltInAssemblies = new Dictionary<string, Assembly> { [BuiltInRendererFile] = NullRenderer };

			var renderer = Game.CreatePlatform(BuiltInRenderer);

			Assert.That(renderer, Is.InstanceOf<NullPlatform>());
			Assert.That(renderer.GetType().Assembly, Is.SameAs(NullRenderer));
		}

		[Test]
		public void AModsAssemblyIsTheOneTheHostBuiltIn()
		{
			Assert.That(File.Exists(Path.Combine(Platform.BinDir, BuiltInModFile)), Is.False);
			Platform.BuiltInAssemblies = new Dictionary<string, Assembly> { [BuiltInModFile] = YrMod };

			using var creator = new ObjectCreator(ManifestNaming(BuiltInModFile), null);

			Assert.That(creator.FindType(nameof(GameFolderSourceResolver)), Is.SameAs(typeof(GameFolderSourceResolver)));
		}

		[Test]
		public void ARendererTheHostLacksIsNamed()
		{
			Platform.BuiltInAssemblies = new Dictionary<string, Assembly> { [BuiltInModFile] = YrMod };

			var error = Assert.Throws<FileNotFoundException>(() => Game.CreatePlatform(BuiltInRenderer));

			Assert.That(error.FileName, Is.EqualTo(BuiltInRendererFile));
		}

		[Test]
		public void AModsAssemblyTheHostLacksIsNamed()
		{
			Platform.BuiltInAssemblies = new Dictionary<string, Assembly> { [BuiltInRendererFile] = NullRenderer };
			var manifest = ManifestNaming(BuiltInModFile);

			var error = Assert.Throws<FileNotFoundException>(() => new ObjectCreator(manifest, null).Dispose());

			Assert.That(error.FileName, Is.EqualTo(BuiltInModFile));
		}

		[Test]
		public void WithoutTheMapTheRendererIsLoadedFromItsFile()
		{
			var renderer = Game.CreatePlatform("Null");

			// Loaded from the file into a load context of its own: a second copy beside the one the tests reference.
			Assert.That(renderer.GetType().FullName, Is.EqualTo(typeof(NullPlatform).FullName));
			Assert.That(renderer.GetType().Assembly, Is.Not.SameAs(NullRenderer));
		}
	}
}
