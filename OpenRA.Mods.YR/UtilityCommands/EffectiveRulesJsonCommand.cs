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
using System.Collections;
using System.Collections.Generic;
using System.Text.Json;
using OpenRA.GameRules;
using OpenRA.Mods.Common.HitShapes;
using OpenRA.Mods.Common.Traits;
using OpenRA.Primitives;
using OpenRA.Support;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.UtilityCommands
{
	/// <summary>
	/// Prints the rules as the game loads them, imported values included, for the faithfulness harness
	/// (tools/fidelity, docs/design/fidelity-harness.md): every actor's traits with every field the engine loaded,
	/// defaults included, and whether each trait with a condition is on while nothing grants one; and every weapon
	/// with its warheads under the keys its YAML gave them.
	/// </summary>
	public sealed class EffectiveRulesJsonCommand : IUtilityCommand
	{
		string IUtilityCommand.Name => "--effective-rules-json";

		bool IUtilityCommand.ValidateArguments(string[] args)
		{
			return args.Length == 1;
		}

		[Desc("Print the rules as the game loads them, imported values and defaults included, as JSON, for tools/fidelity.")]
		void IUtilityCommand.Run(Utility utility, string[] args)
		{
			// Loading the rules creates the traits' nested objects (hit shapes) through Game.ModData, as --check-yaml does.
			var modData = Game.ModData = utility.ModData;
			var ruleset = modData.DefaultRules;

			// The warhead keys each weapon's YAML gives it, looked up by the lowercased weapon name.
			var warheadKeys = new Dictionary<string, IReadOnlyList<string>>(StringComparer.Ordinal);
			foreach (var node in MiniYaml.Load(modData.DefaultFileSystem, modData.Manifest.Weapons, null))
				warheadKeys[node.Key.ToLowerInvariant()] = WarheadKeys(node.Value);

			// Sorted so the output is stable.
			var actors = new List<string>(ruleset.Actors.Keys);
			actors.Sort(StringComparer.Ordinal);

			var weapons = new List<string>(ruleset.Weapons.Keys);
			weapons.Sort(StringComparer.Ordinal);

			using (var output = Console.OpenStandardOutput())
			using (var writer = new Utf8JsonWriter(output))
			{
				writer.WriteStartObject();

				writer.WritePropertyName("actors");
				writer.WriteStartObject();
				foreach (var name in actors)
					WriteNamed("actor", name, writer, () => WriteActor(ruleset.Actors[name].TraitsInConstructOrder(), writer));

				writer.WriteEndObject();

				writer.WritePropertyName("weapons");
				writer.WriteStartObject();
				foreach (var name in weapons)
				{
					if (!warheadKeys.TryGetValue(name, out var keys))
						keys = Array.Empty<string>();

					WriteNamed("weapon", name, writer, () => WriteWeapon(ruleset.Weapons[name], keys, writer));
				}

				writer.WriteEndObject();

				writer.WriteEndObject();
				writer.Flush();
			}
		}

		/// <summary>Writes one actor or weapon under its name, which the error gives when the rules of it are refused.</summary>
		public static void WriteNamed(string kind, string name, Utf8JsonWriter writer, Action write)
		{
			writer.WritePropertyName(name);
			try
			{
				write();
			}
			catch (InvalidOperationException e)
			{
				throw new InvalidOperationException($"{kind} {name}: {e.Message}", e);
			}
		}

		/// <summary>The key a trait's info has in YAML: its trait's name and, for a named instance, `@` and the name.</summary>
		public static string TraitKey(TraitInfo info)
		{
			var name = info.GetType().Name;
			if (name.EndsWith("Info", StringComparison.Ordinal))
				name = name[..^"Info".Length];

			return string.IsNullOrEmpty(info.InstanceName) ? name : name + "@" + info.InstanceName;
		}

		/// <summary>The keys of a weapon's warheads, in the order the engine loads them.</summary>
		public static IReadOnlyList<string> WarheadKeys(MiniYaml weapon)
		{
			// The engine resolves a weapon's own inheritance this way before it reads its warheads.
			var merged = MiniYaml.Merge(new IReadOnlyCollection<MiniYamlNode>[] { weapon.Nodes });

			var keys = new List<string>();
			foreach (var node in merged)
			{
				if (node.Key.StartsWith("Warhead", StringComparison.Ordinal))
					keys.Add(node.Key);
			}

			return keys;
		}

		/// <summary>Writes one actor as an object of its traits, each an object of its loaded fields.</summary>
		public static void WriteActor(IEnumerable<TraitInfo> traits, Utf8JsonWriter writer)
		{
			var seen = new HashSet<string>(StringComparer.Ordinal);

			writer.WriteStartObject();
			foreach (var trait in traits)
			{
				var key = TraitKey(trait);
				if (!seen.Add(key))
					throw new InvalidOperationException($"two traits have the key {key}");

				writer.WritePropertyName(key);
				WriteFields(trait, writer);
			}

			writer.WriteEndObject();
		}

		/// <summary>Writes one weapon as an object with its loaded fields and its warheads under their keys.</summary>
		public static void WriteWeapon(WeaponInfo weapon, IReadOnlyList<string> warheadKeys, Utf8JsonWriter writer)
		{
			if (warheadKeys.Count != weapon.Warheads.Count)
				throw new InvalidOperationException($"{warheadKeys.Count} warhead keys for {weapon.Warheads.Count} warheads");

			writer.WriteStartObject();

			writer.WritePropertyName("fields");
			WriteFields(weapon, writer);

			writer.WritePropertyName("warheads");
			writer.WriteStartObject();
			for (var i = 0; i < weapon.Warheads.Count; i++)
			{
				writer.WritePropertyName(warheadKeys[i]);
				WriteLoaded(weapon.Warheads[i], "Warhead", writer);
			}

			writer.WriteEndObject();
			writer.WriteEndObject();
		}

		/// <summary>
		/// Writes an object the engine loaded from a node of its own, a warhead, hit shape or projectile, with the type
		/// its node names (its class's name without <paramref name="suffix"/>) under `$type` and its fields under
		/// `$fields`. The `$` keeps it apart from a dictionary, whose keys are names of the rules.
		/// </summary>
		static void WriteLoaded(object loaded, string suffix, Utf8JsonWriter writer)
		{
			var type = loaded.GetType().Name;
			if (type.EndsWith(suffix, StringComparison.Ordinal))
				type = type[..^suffix.Length];

			writer.WriteStartObject();
			writer.WriteString("$type", type);
			writer.WritePropertyName("$fields");
			WriteFields(loaded, writer);
			writer.WriteEndObject();
		}

		/// <summary>Writes a dictionary's entries as a JSON object, sorted by key so that the output is stable.</summary>
		static void WriteDictionary(IDictionary dictionary, Utf8JsonWriter writer)
		{
			var entries = new SortedDictionary<string, string>(StringComparer.Ordinal);
			foreach (DictionaryEntry entry in dictionary)
			{
				// The engine keeps a terrain's speed with the cost it works out from it, and FieldSaver has no form for the pair.
				var value = entry.Value is LocomotorInfo.TerrainInfo terrain ? terrain.Speed : entry.Value;
				entries.Add(FieldSaver.FormatValue(entry.Key), FieldSaver.FormatValue(value));
			}

			writer.WriteStartObject();
			foreach (var entry in entries)
				writer.WriteString(entry.Key, entry.Value);

			writer.WriteEndObject();
		}

		/// <summary>
		/// Writes a building's footprint back in its YAML form, one row of cell characters for each line from
		/// the top, the rows apart by spaces: the loaded cells, unlike the text, can be compared with the import's.
		/// </summary>
		public static string FootprintText(IReadOnlyDictionary<CVec, FootprintCellType> footprint)
		{
			var width = 0;
			var height = 0;
			foreach (var cell in footprint.Keys)
			{
				width = Math.Max(width, cell.X + 1);
				height = Math.Max(height, cell.Y + 1);
			}

			var rows = new string[height];
			for (var y = 0; y < height; y++)
			{
				var row = new char[width];
				for (var x = 0; x < width; x++)
					row[x] = (char)footprint[new CVec(x, y)];

				rows[y] = new string(row);
			}

			return string.Join(" ", rows);
		}

		/// <summary>
		/// A set's members, as an array sorted ordinally: the engine prints a bit set in the order its
		/// members were first allocated anywhere in the rules, which says nothing about this field.
		/// </summary>
		static void WriteUnordered(IEnumerable members, Utf8JsonWriter writer)
		{
			var texts = new List<string>();
			foreach (var member in members)
				texts.Add(FieldSaver.FormatValue(member));

			texts.Sort(StringComparer.Ordinal);
			writer.WriteStartArray();
			foreach (var text in texts)
				writer.WriteStringValue(text);

			writer.WriteEndArray();
		}

		static bool IsUnordered(Type type)
		{
			if (!type.IsGenericType)
				return false;

			var definition = type.GetGenericTypeDefinition();
			return definition == typeof(BitSet<>) || definition == typeof(HashSet<>);
		}

		/// <summary>Writes an object's loaded fields as a JSON object, each named as in YAML.</summary>
		public static void WriteFields(object loaded, Utf8JsonWriter writer)
		{
			var isWeapon = loaded is WeaponInfo;

			writer.WriteStartObject();

			// The `$` keeps the answer apart from the fields, and giving one spares every reader a parser of conditions.
			// The engine's own, EnabledByDefault, stays false in a trait that hides the engine's check of its rules.
			if (loaded is ConditionalTraitInfo conditional)
			{
				var isEnabled = conditional.RequiresCondition?.Evaluate(VariableExpression.NoVariables) ?? true;
				writer.WriteString("$enabled", isEnabled ? "True" : "False");
			}

			foreach (var info in FieldLoader.GetTypeLoadInfo(loaded.GetType()))
			{
				// A weapon's warheads are written by WriteWeapon, under the keys their YAML gave them.
				if (isWeapon && info.YamlName == "Warheads")
					continue;

				var value = info.Field.GetValue(loaded);
				writer.WritePropertyName(info.YamlName);

				// FieldSaver has no form for a condition, and would write its type's name.
				if (value is VariableExpression expression)
					writer.WriteStringValue(expression.Expression);
				else if (value is Dictionary<CVec, FootprintCellType> footprint)
					writer.WriteStringValue(FootprintText(footprint));
				else if (value is IDictionary dictionary)
					WriteDictionary(dictionary, writer);
				else if (value is IHitShape)
					WriteLoaded(value, "Shape", writer);
				else if (value is IProjectileInfo)
					WriteLoaded(value, "Info", writer);
				else if (value is IEnumerable members && IsUnordered(info.Field.FieldType))
					WriteUnordered(members, writer);
				else
					writer.WriteStringValue(FieldSaver.FormatValue(value));
			}

			writer.WriteEndObject();
		}
	}
}
