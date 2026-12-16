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
using System.Linq;
using System.Text.Json;

namespace OpenRA.Mods.YR.UtilityCommands
{
	public sealed class RulesJsonCommand : IUtilityCommand
	{
		string IUtilityCommand.Name => "--rules-json";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 1;
		}

		[Desc("Print the merged hand-written rules and weapons (not the imported values), and the rules' shapes, " +
			"as JSON, for tools/import/rules_from_ini.py.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			var modData = utility.ModData;
			var fileSystem = modData.DefaultFileSystem;

			var ruleFiles = HandWrittenFiles(modData.Manifest.Rules).ToList();
			var rules = MiniYaml.Load(fileSystem, ruleFiles, null);
			var weapons = MiniYaml.Load(fileSystem, HandWrittenFiles(modData.Manifest.Weapons), null);
			var shapes = ruleFiles.Select(file => MiniYaml.FromStream(fileSystem.Open(file), file));

			using (var output = Console.OpenStandardOutput())
			using (var writer = new Utf8JsonWriter(output))
			{
				WriteJson(rules, weapons, shapes, writer);
				writer.Flush();
			}
		}

		// Manifest entries look like `yr|rules/imported/values.yaml` or `ra2|rules/infantry.yaml`.
		// The rules importer writes into files under a folder named `imported`, so those are skipped:
		// an override from an earlier import would otherwise keep a trait alive that the hand-written
		// rules no longer have.
		public static IEnumerable<string> HandWrittenFiles(IEnumerable<string> files)
		{
			foreach (var entry in files)
			{
				var imported = false;
				foreach (var segment in entry.Split('|', '/'))
				{
					if (segment.Equals("imported", StringComparison.OrdinalIgnoreCase))
					{
						imported = true;
						break;
					}
				}

				if (!imported)
					yield return entry;
			}
		}

		public static void WriteJson(
			IEnumerable<MiniYamlNode> rules,
			IEnumerable<MiniYamlNode> weapons,
			IEnumerable<IReadOnlyCollection<MiniYamlNode>> ruleFiles,
			Utf8JsonWriter writer)
		{
			writer.WriteStartObject();

			writer.WritePropertyName("actors");
			WriteNodes(rules, writer, true);

			writer.WritePropertyName("weapons");
			WriteNodes(weapons, writer, true);

			writer.WritePropertyName("shapes");
			WriteShapes(ruleFiles, writer);

			writer.WriteEndObject();
		}

		// The importer's removals reach the actors that inherit them, so it needs to know where an actor's traits
		// come from: for each top-level block of the rules files, templates too, its children's keys in the
		// order the files give them, as [key, parent] pairs whose parent is the one an Inherits names (D-129).
		static void WriteShapes(IEnumerable<IReadOnlyCollection<MiniYamlNode>> files, Utf8JsonWriter writer)
		{
			var shapes = new Dictionary<string, List<MiniYamlNode>>(StringComparer.Ordinal);
			var order = new List<string>();
			foreach (var file in files)
			{
				foreach (var block in file)
				{
					// A top-level removal takes a block out of the rules, but not out of what others inherit.
					if (block.Key.StartsWith('-'))
						continue;

					if (!shapes.TryGetValue(block.Key, out var children))
					{
						children = new List<MiniYamlNode>();
						shapes.Add(block.Key, children);
						order.Add(block.Key);
					}

					children.AddRange(block.Value.Nodes);
				}
			}

			writer.WriteStartObject();
			foreach (var key in order)
			{
				writer.WritePropertyName(key);
				writer.WriteStartArray();
				foreach (var child in shapes[key])
				{
					var inherits = child.Key == "Inherits" || child.Key.StartsWith("Inherits@", StringComparison.Ordinal);
					writer.WriteStartArray();
					writer.WriteStringValue(child.Key);
					writer.WriteStringValue(inherits ? child.Value.Value : null);
					writer.WriteEndArray();
				}

				writer.WriteEndArray();
			}

			writer.WriteEndObject();
		}

		static void WriteNodes(IEnumerable<MiniYamlNode> nodes, Utf8JsonWriter writer, bool skipAbstract)
		{
			var keys = new HashSet<string>(StringComparer.Ordinal);

			writer.WriteStartObject();
			foreach (var node in nodes)
			{
				if (skipAbstract && node.Key.StartsWith('^'))
					continue;

				if (!keys.Add(node.Key))
					throw new InvalidOperationException($"{node.Location}: duplicate key {node.Key}");

				writer.WritePropertyName(node.Key);
				writer.WriteStartObject();

				var value = node.Value.Value;
				if (!string.IsNullOrEmpty(value))
					writer.WriteString("value", value);

				if (node.Value.Nodes.Length > 0)
				{
					writer.WritePropertyName("nodes");
					WriteNodes(node.Value.Nodes, writer, false);
				}

				writer.WriteEndObject();
			}

			writer.WriteEndObject();
		}
	}
}
