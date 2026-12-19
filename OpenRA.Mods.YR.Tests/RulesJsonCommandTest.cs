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
using System.Text.Json;
using NUnit.Framework;
using OpenRA.Mods.YR.UtilityCommands;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class RulesJsonCommandTest
	{
		static List<MiniYamlNode> Merged(string yaml)
		{
			return MiniYaml.Merge(new[] { MiniYaml.FromString(yaml, "test.yaml") });
		}

		static JsonElement Write(List<MiniYamlNode> rules, List<MiniYamlNode> weapons)
		{
			using var stream = new MemoryStream();
			using (var writer = new Utf8JsonWriter(stream))
				RulesJsonCommand.WriteJson(rules, weapons, writer);

			return JsonDocument.Parse(stream.ToArray()).RootElement.Clone();
		}

		// Follows keys down through the nested "nodes" objects, starting at an object of nodes.
		static JsonElement Node(JsonElement nodes, params string[] keys)
		{
			var node = nodes.GetProperty(keys[0]);
			for (var i = 1; i < keys.Length; i++)
				node = node.GetProperty("nodes").GetProperty(keys[i]);

			return node;
		}

		static string Value(JsonElement nodes, params string[] keys)
		{
			return Node(nodes, keys).GetProperty("value").GetString();
		}

		[Test]
		public void ActorsKeepResolvedTraitsAndValues()
		{
			var rules = Merged(
				"^Unit:\n\tHealth:\n\t\tHP: 10\n\tMobile:\n\t\tSpeed: 5\n" +
				"tank:\n\tInherits: ^Unit\n\tHealth:\n\t\tHP: 300\n\tArmament@primary: Gun\n");

			var actors = Write(rules, new List<MiniYamlNode>()).GetProperty("actors");

			Assert.That(Value(actors, "tank", "Health", "HP"), Is.EqualTo("300"));
			Assert.That(Value(actors, "tank", "Mobile", "Speed"), Is.EqualTo("5"));
			Assert.That(Value(actors, "tank", "Armament@primary"), Is.EqualTo("Gun"));
		}

		[Test]
		public void AbstractTemplatesAndRemovedTraitsAreLeftOut()
		{
			var rules = Merged("^Unit:\n\tMobile:\n\t\tSpeed: 5\n\tHealth:\n\t\tHP: 1\nwall:\n\tInherits: ^Unit\n\t-Mobile:\n");

			var actors = Write(rules, new List<MiniYamlNode>()).GetProperty("actors");

			Assert.That(actors.TryGetProperty("^Unit", out _), Is.False);
			var wall = Node(actors, "wall").GetProperty("nodes");
			Assert.That(wall.TryGetProperty("Mobile", out _), Is.False);
			Assert.That(wall.TryGetProperty("-Mobile", out _), Is.False);
			Assert.That(wall.TryGetProperty("Health", out _), Is.True);
		}

		[Test]
		public void EmptyValuesAndChildlessNodesWriteNoProperty()
		{
			var rules = Merged("dog:\n\tHusk:\n\tTooltip:\n\t\tName: x\n");

			var dog = Write(rules, new List<MiniYamlNode>()).GetProperty("actors").GetProperty("dog");

			Assert.That(dog.TryGetProperty("value", out _), Is.False);
			var husk = Node(dog.GetProperty("nodes"), "Husk");
			Assert.That(husk.ValueKind, Is.EqualTo(JsonValueKind.Object));
			Assert.That(husk.TryGetProperty("value", out _), Is.False);
			Assert.That(husk.TryGetProperty("nodes", out _), Is.False);
		}

		[Test]
		public void WeaponsAreWrittenWithTheirWarheads()
		{
			var weapons = Merged(
				"^Bullet:\n\tReloadDelay: 10\n" +
				"TRIFLE:\n\tInherits: ^Bullet\n\tRange: 5c0\n\tWarhead@1Dam: SpreadDamage\n\t\tDamage: 25\n\t\tVersus:\n\t\t\tHeavy: 10\n");

			var root = Write(new List<MiniYamlNode>(), weapons);

			Assert.That(root.GetProperty("actors").EnumerateObject(), Is.Empty);
			var weaponNodes = root.GetProperty("weapons");
			Assert.That(Value(weaponNodes, "TRIFLE", "ReloadDelay"), Is.EqualTo("10"));
			Assert.That(Value(weaponNodes, "TRIFLE", "Warhead@1Dam"), Is.EqualTo("SpreadDamage"));
			Assert.That(Value(weaponNodes, "TRIFLE", "Warhead@1Dam", "Versus", "Heavy"), Is.EqualTo("10"));
		}

		[Test]
		public void OnlyTopLevelKeysAreCheckedForTheAbstractMarker()
		{
			var rules = Merged("tank:\n\tWithDecoration:\n\t\t^Marker: yes\n");

			var actors = Write(rules, new List<MiniYamlNode>()).GetProperty("actors");

			Assert.That(Value(actors, "tank", "WithDecoration", "^Marker"), Is.EqualTo("yes"));
		}

		[Test]
		public void ARepeatedKeyIsAnError()
		{
			// Merge rejects repeated keys, so build the unmerged tree the writer must still refuse.
			var nodes = MiniYaml.FromString("tank:\n\tHealth:\n\t\tHP: 1\n\t\tHP: 2\n", "test.yaml");

			var error = Assert.Throws<InvalidOperationException>(() => Write(nodes, new List<MiniYamlNode>()));
			Assert.That(error.Message, Is.EqualTo("test.yaml:4: duplicate key HP"));
		}

		[TestCase(true, "--rules-json")]
		[TestCase(true, "--rules-json", "--with-imported")]
		[TestCase(false, "--rules-json", "--imported")]
		[TestCase(false, "--rules-json", "--with-imported", "more")]
		public void OnlyItsOneOptionIsTaken(bool isValid, params string[] args)
		{
			Assert.That(((IUtilityCommand)new RulesJsonCommand()).ValidateArguments(args), Is.EqualTo(isValid));
		}

		[Test]
		public void ImportedFilesAreNotHandWritten()
		{
			var files = new[]
			{
				"yr|rules/imported/values.yaml",
				"ra2|rules/infantry.yaml",
				"yr|weapons/Imported/values.yaml",
				"yr|rules/importedness.yaml",
				"imported|values.yaml",
			};

			Assert.That(
				RulesJsonCommand.HandWrittenFiles(files),
				Is.EqualTo(new[] { "ra2|rules/infantry.yaml", "yr|rules/importedness.yaml" }));
		}

		[Test]
		public void KeysAreOrdinal()
		{
			var rules = Merged("a:\n\tHealth:\n\t\tHP: 1\nA:\n\tHealth:\n\t\tHP: 2\n");

			var actors = Write(rules, new List<MiniYamlNode>()).GetProperty("actors");

			Assert.That(Value(actors, "a", "Health", "HP"), Is.EqualTo("1"));
			Assert.That(Value(actors, "A", "Health", "HP"), Is.EqualTo("2"));
		}
	}
}
