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
		const string WithImported = "--with-imported";

		string IUtilityCommand.Name => "--rules-json";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 1 || args[1] == WithImported;
		}

		[Desc("[" + WithImported + " [ENTRY...]]", "Print the merged rules and weapons, and each rules node's own keys in merge " +
			"order, as JSON, for tools/import and tools/fidelity: the hand-written ones alone, or with the option, the " +
			"imported values as well, less those of the manifest's entries named after it.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			var manifest = utility.ModData.Manifest;
			var fileSystem = utility.ModData.DefaultFileSystem;
			var isWithImported = args.Length > 1;
			var leftOut = args.Skip(2).ToArray();
			foreach (var entry in leftOut)
				if (!manifest.Rules.Contains(entry) && !manifest.Weapons.Contains(entry))
					throw new InvalidOperationException($"{entry}: the manifest lists no such rules or weapons, so none are left out");

			IEnumerable<string> Chosen(IEnumerable<string> files) =>
				isWithImported ? files.Except(leftOut) : HandWrittenFiles(files);

			var ruleFiles = Chosen(manifest.Rules).ToList();
			var rules = MiniYaml.Load(fileSystem, ruleFiles, null);
			var weapons = MiniYaml.Load(fileSystem, Chosen(manifest.Weapons), null);

			var sources = new List<IReadOnlyCollection<MiniYamlNode>>();
			foreach (var file in ruleFiles)
			{
				using (var stream = fileSystem.Open(file))
					sources.Add(MiniYaml.FromStream(stream, file));
			}

			var own = OwnKeys(sources);

			using (var output = Console.OpenStandardOutput())
			using (var writer = new Utf8JsonWriter(output))
			{
				WriteJson(rules, weapons, own, writer);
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

		// Each node's own keys in the order the engine merges the files, each with the parent its value names if it is
		// an Inherits key, else null. The importer's index is resolved and so has lost them (D-103).
		public static IReadOnlyList<KeyValuePair<string, KeyValuePair<string, string>[]>> OwnKeys(
			IEnumerable<IReadOnlyCollection<MiniYamlNode>> sources)
		{
			var nodes = new List<KeyValuePair<string, List<KeyValuePair<string, string>>>>();
			foreach (var source in sources)
				nodes = MergeKeys(nodes, SourceNodes(source),
					(existing, overrides) => MergeKeys(existing, overrides, (e, o) => o ?? e));

			var result = new List<KeyValuePair<string, KeyValuePair<string, string>[]>>(nodes.Count);
			foreach (var node in nodes)
			{
				// A top-level removal isn't a node: the node it removes stays in the tree, and others still inherit it.
				if (node.Key.StartsWith('-'))
					continue;

				result.Add(new KeyValuePair<string, KeyValuePair<string, string>[]>(node.Key, node.Value.ToArray()));
			}

			return result;
		}

		public static void WriteJson(
			IEnumerable<MiniYamlNode> rules, IEnumerable<MiniYamlNode> weapons,
			IReadOnlyList<KeyValuePair<string, KeyValuePair<string, string>[]>> own, Utf8JsonWriter writer)
		{
			writer.WriteStartObject();

			writer.WritePropertyName("actors");
			WriteNodes(rules, writer, true);

			writer.WritePropertyName("weapons");
			WriteNodes(weapons, writer, true);

			var names = new HashSet<string>(StringComparer.Ordinal);

			writer.WritePropertyName("own");
			writer.WriteStartObject();
			foreach (var entry in own)
			{
				if (!names.Add(entry.Key))
					throw new InvalidOperationException($"duplicate node {entry.Key}");

				writer.WritePropertyName(entry.Key);
				writer.WriteStartArray();
				foreach (var key in entry.Value)
				{
					writer.WriteStartArray();
					writer.WriteStringValue(key.Key);
					if (key.Value == null)
						writer.WriteNullValue();
					else
						writer.WriteStringValue(key.Value);

					writer.WriteEndArray();
				}

				writer.WriteEndArray();
			}

			writer.WriteEndObject();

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

		// MiniYaml.MergeSelfPartial on the top-level nodes of one file, which is private too: a later node with a key
		// already seen in that file merges its children into the first one, in place.
		static List<KeyValuePair<string, List<KeyValuePair<string, string>>>> SourceNodes(
			IReadOnlyCollection<MiniYamlNode> source)
		{
			var ret = new List<KeyValuePair<string, List<KeyValuePair<string, string>>>>();
			foreach (var node in source)
			{
				var children = ChildKeys(node);

				var index = ret.FindIndex(n => n.Key == node.Key);
				if (index < 0)
					ret.Add(new KeyValuePair<string, List<KeyValuePair<string, string>>>(node.Key, children));
				else
					ret[index] = new KeyValuePair<string, List<KeyValuePair<string, string>>>(
						node.Key, MergeKeys(ret[index].Value, children, (e, o) => o ?? e));
			}

			return ret;
		}

		static List<KeyValuePair<string, string>> ChildKeys(MiniYamlNode node)
		{
			var ret = new List<KeyValuePair<string, string>>(node.Value.Nodes.Length);
			foreach (var child in node.Value.Nodes)
			{
				var parent = IsInheritsKey(child.Key) ? child.Value.Value : null;
				ret.Add(new KeyValuePair<string, string>(child.Key, parent));
			}

			return ret;
		}

		static bool IsInheritsKey(string key)
		{
			return key == "Inherits" || key.StartsWith("Inherits@", StringComparison.Ordinal);
		}

		// One level of the engine's MiniYaml.MergePartial, which is private, on keys and the values the importer needs.
		static List<KeyValuePair<string, T>> MergeKeys<T>(
			List<KeyValuePair<string, T>> existing, List<KeyValuePair<string, T>> overrides, Func<T, T, T> mergeValues)
		{
			if (existing.Count == 0)
				return overrides;

			if (overrides.Count == 0)
				return existing;

			var ret = new List<KeyValuePair<string, T>>(existing.Count + overrides.Count);
			foreach (var node in existing)
				MergeKey(node);

			foreach (var node in overrides)
				MergeKey(node);

			return ret;

			void MergeKey(KeyValuePair<string, T> node)
			{
				// A removal is appended, and so is a key seen for the first time.
				var previous = node.Key.StartsWith('-') ? -1 : ret.FindLastIndex(n => n.Key == node.Key);
				if (previous < 0)
				{
					ret.Add(node);
					return;
				}

				// A key removed since it was last seen is appended too, so that it comes back after its removal.
				if (ret.FindLastIndex(n => n.Key == "-" + node.Key) > previous)
				{
					ret.Add(node);
					return;
				}

				ret[previous] = new KeyValuePair<string, T>(node.Key, mergeValues(ret[previous].Value, node.Value));
			}
		}
	}
}
