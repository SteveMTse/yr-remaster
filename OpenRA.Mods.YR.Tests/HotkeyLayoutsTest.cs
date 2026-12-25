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
using System.Linq;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>
	/// The mod's own hotkey files, read as the engine reads them: the original's layout, which they make the default,
	/// and the engine's, which hotkey-layouts.yaml gives back (docs/design/original-commands.md).
	/// </summary>
	[TestFixture]
	public class HotkeyLayoutsTest
	{
		static string root;

		[OneTimeSetUp]
		public static void FindTheRepository()
		{
			var directory = new DirectoryInfo(TestContext.CurrentContext.TestDirectory);
			while (directory != null && !File.Exists(Path.Combine(directory.FullName, "mods", "yr", "mod.yaml")))
				directory = directory.Parent;

			Assert.That(directory, Is.Not.Null, "the tests run inside the repository");
			root = directory.FullName;
			if (!Directory.Exists(Path.Combine(root, "engine", "mods", "common")))
				Assert.Ignore("needs the engine, which the build fetches");
		}

		static string PathOf(string file)
		{
			var package = file[..file.IndexOf('|')];
			var rest = file[(file.IndexOf('|') + 1)..];
			return package == "common" ? Path.Combine(root, "engine", "mods", "common", rest) : Path.Combine(root, "mods", package, rest);
		}

		static List<string> HotkeyFiles()
		{
			var manifest = MiniYaml.FromFile(Path.Combine(root, "mods", "yr", "mod.yaml"));
			return manifest.Single(n => n.Key == "Hotkeys").Value.Nodes.Select(n => n.Key).ToList();
		}

		static Dictionary<string, HotkeyDefinition> Definitions(IEnumerable<string> files)
		{
			var merged = MiniYaml.Merge(files.Select(f => MiniYaml.FromFile(PathOf(f))));
			return merged.ToDictionary(n => n.Key, n => new HotkeyDefinition(n.Key, n.Value));
		}

		static Dictionary<string, Hotkey> Layout(string name)
		{
			var file = MiniYaml.FromFile(Path.Combine(root, "mods", "yr", "hotkey-layouts.yaml"));
			return file.Single(n => n.Key == name).Value.Nodes
				.ToDictionary(n => n.Key, n => FieldLoader.GetValue<Hotkey>(n.Key, n.Value.Value));
		}

		// As the engine's HotkeyManager finds them: two commands with one key that share a context.
		static List<string> Duplicates(Dictionary<string, HotkeyDefinition> definitions, Dictionary<string, Hotkey> keys)
		{
			var duplicates = new List<string>();
			var names = keys.Keys.OrderBy(n => n, System.StringComparer.Ordinal).ToList();
			for (var i = 0; i < names.Count; i++)
				for (var j = i + 1; j < names.Count; j++)
					if (keys[names[i]] != Hotkey.Invalid && keys[names[i]] == keys[names[j]]
						&& definitions[names[i]].Contexts.Overlaps(definitions[names[j]].Contexts))
						duplicates.Add($"{names[i]} and {names[j]} on {keys[names[i]].DisplayString()}");

			return duplicates;
		}

		[Test]
		public void TheOriginalsLayoutBindsNoKeyTwice()
		{
			var definitions = Definitions(HotkeyFiles());
			var keys = definitions.ToDictionary(kv => kv.Key, kv => kv.Value.Default);
			Assert.That(Duplicates(definitions, keys), Is.Empty);
		}

		[Test]
		public void TheOpenRALayoutBindsNoKeyTwice()
		{
			var definitions = Definitions(HotkeyFiles());
			var keys = definitions.ToDictionary(kv => kv.Key, kv => kv.Value.Default);
			foreach (var kv in Layout("OpenRA"))
				keys[kv.Key] = kv.Value;

			Assert.That(Duplicates(definitions, keys), Is.Empty);
		}

		[Test]
		public void TheOpenRALayoutGivesBackTheEnginesKeys()
		{
			var files = HotkeyFiles();
			var withoutOurs = Definitions(files.Where(f => !f.StartsWith("yr|", System.StringComparison.Ordinal)));
			var ours = Definitions(files);
			var layout = Layout("OpenRA");

			// Every command of the engine's whose key the original's layout changes is in the layout, with the engine's key.
			// One the engine lacks may keep its key where no other command has it, as TheOpenRALayoutBindsNoKeyTwice checks.
			// Keys compare by name: the engine's never equal one with no key, not even another.
			foreach (var kv in withoutOurs)
			{
				if (ours[kv.Key].Default.ToString() == kv.Value.Default.ToString())
					continue;

				Assert.That(layout.ContainsKey(kv.Key), Is.True, $"{kv.Key} has the original's key but isn't in the OpenRA layout");
				Assert.That(layout[kv.Key].ToString(), Is.EqualTo(kv.Value.Default.ToString()), $"{kv.Key}'s key in the OpenRA layout is the engine's");
			}

			foreach (var name in layout.Keys)
				Assert.That(ours.ContainsKey(name), Is.True, $"the OpenRA layout names {name}, which is no hotkey");
		}
	}
}
