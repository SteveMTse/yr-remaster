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

		static JsonElement Write(List<MiniYamlNode> rules, List<MiniYamlNode> weapons, params string[] ruleFiles)
		{
			var shapes = new List<IReadOnlyCollection<MiniYamlNode>>();
			for (var i = 0; i < ruleFiles.Length; i++)
				shapes.Add(MiniYaml.FromString(ruleFiles[i], $"file{i}.yaml"));

			using var stream = new MemoryStream();
			using (var writer = new Utf8JsonWriter(stream))
				RulesJsonCommand.WriteJson(rules, weapons, shapes, writer);

			return JsonDocument.Parse(stream.ToArray()).RootElement.Clone();
		}

		// A shape as text: each [key, parent] pair as key=parent, or the key alone when the parent is null.
		static string[] Shape(JsonElement shapes, string name)
		{
			var pairs = new List<string>();
			foreach (var pair in shapes.GetProperty(name).EnumerateArray())
			{
				Assert.That(pair.GetArrayLength(), Is.EqualTo(2));
				var key = pair[0].GetString();
				pairs.Add(pair[1].ValueKind == JsonValueKind.Null ? key : $"{key}={pair[1].GetString()}");
			}

			return pairs.ToArray();
		}

		static string[] Names(JsonElement shapes)
		{
			var names = new List<string>();
			foreach (var property in shapes.EnumerateObject())
				names.Add(property.Name);

			return names.ToArray();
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

		[Test]
		public void ShapesGiveEachBlocksChildrenInFileOrderWithTheParentsTheyInherit()
		{
			var shapes = Write(
				new List<MiniYamlNode>(),
				new List<MiniYamlNode>(),
				"^Unit:\n\tHealth:\n\t\tHP: 1\ntank:\n\tInherits: ^Unit\n\t-Health:\n",
				"tank:\n\tArmor:\n\tInherits@b: ^Other\n^Other:\n\tMobile:\n").GetProperty("shapes");

			Assert.That(Names(shapes), Is.EqualTo(new[] { "^Unit", "tank", "^Other" }));
			Assert.That(Shape(shapes, "^Unit"), Is.EqualTo(new[] { "Health" }));
			Assert.That(Shape(shapes, "tank"), Is.EqualTo(new[] { "Inherits=^Unit", "-Health", "Armor", "Inherits@b=^Other" }));
			Assert.That(Shape(shapes, "^Other"), Is.EqualTo(new[] { "Mobile" }));
		}

		[Test]
		public void ABlockRepeatedInOneFileKeepsBothPartsInOrder()
		{
			var shapes = Write(
				new List<MiniYamlNode>(), new List<MiniYamlNode>(), "dog:\n\tHealth:\ncat:\n\tMobile:\ndog:\n\tInherits: ^Pet\n")
				.GetProperty("shapes");

			Assert.That(Shape(shapes, "dog"), Is.EqualTo(new[] { "Health", "Inherits=^Pet" }));
		}

		[Test]
		public void ATopLevelRemovalHasNoShapeOfItsOwn()
		{
			var shapes = Write(new List<MiniYamlNode>(), new List<MiniYamlNode>(), "tank:\n\tHealth:\n", "-tank:\n")
				.GetProperty("shapes");

			Assert.That(Names(shapes), Is.EqualTo(new[] { "tank" }));
			Assert.That(Shape(shapes, "tank"), Is.EqualTo(new[] { "Health" }));
		}

		[Test]
		public void AnInheritsWithNoParentIsWrittenAsNull()
		{
			var shapes = Write(new List<MiniYamlNode>(), new List<MiniYamlNode>(), "tank:\n\tInherits:\n").GetProperty("shapes");

			var pair = shapes.GetProperty("tank")[0];
			Assert.That(pair[0].GetString(), Is.EqualTo("Inherits"));
			Assert.That(pair[1].ValueKind, Is.EqualTo(JsonValueKind.Null));
		}

		[Test]
		public void WithoutRuleFilesTheShapesAreEmpty()
		{
			var root = Write(new List<MiniYamlNode>(), new List<MiniYamlNode>());

			Assert.That(root.GetProperty("shapes").EnumerateObject(), Is.Empty);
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
