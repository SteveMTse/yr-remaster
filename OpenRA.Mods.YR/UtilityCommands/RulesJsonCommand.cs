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
using System.Text.Json;

namespace OpenRA.Mods.YR.UtilityCommands
{
	public sealed class RulesJsonCommand : IUtilityCommand
	{
		const string WithImported = "--with-imported";

		string IUtilityCommand.Name => "--rules-json";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 1 || (args.Length == 2 && args[1] == WithImported);
		}

		[Desc("[" + WithImported + "]", "Print the merged rules and weapons as JSON, for tools/import and tools/fidelity: " +
			"the hand-written ones alone, or with the option, the imported values as well.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			var manifest = utility.ModData.Manifest;
			var fileSystem = utility.ModData.DefaultFileSystem;
			var isWithImported = args.Length > 1;

			var rules = MiniYaml.Load(fileSystem, isWithImported ? manifest.Rules : HandWrittenFiles(manifest.Rules), null);
			var weapons = MiniYaml.Load(fileSystem, isWithImported ? manifest.Weapons : HandWrittenFiles(manifest.Weapons), null);

			using (var output = Console.OpenStandardOutput())
			using (var writer = new Utf8JsonWriter(output))
			{
				WriteJson(rules, weapons, writer);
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
			IEnumerable<MiniYamlNode> rules, IEnumerable<MiniYamlNode> weapons, Utf8JsonWriter writer)
		{
			writer.WriteStartObject();

			writer.WritePropertyName("actors");
			WriteNodes(rules, writer, true);

			writer.WritePropertyName("weapons");
			WriteNodes(weapons, writer, true);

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
