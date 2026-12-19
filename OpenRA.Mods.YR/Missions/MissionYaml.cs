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
using System.Reflection;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Loads the parts of a mission that lie deeper in its rules than the engine's lint looks, and refuses a key that
	/// nothing reads or a class that isn't there.
	/// </summary>
	public static class MissionYaml
	{
		/// <summary>The things listed under <paramref name="key"/>, each of them made from its ID and then loaded.</summary>
		public static IReadOnlyList<T> LoadNamed<T>(MiniYaml yaml, string key, Func<string, T> make)
		{
			return Nodes(yaml, key).Select(node => Load(make(node.Key), node)).ToList();
		}

		/// <summary>
		/// The things listed under <paramref name="key"/>, numbered from 0, each of the class that its value names without
		/// <paramref name="suffix"/>.
		/// </summary>
		public static IReadOnlyList<T> LoadList<T>(MiniYaml yaml, string key, string suffix)
		{
			return LoadNumbered(yaml, key, node =>
			{
				var name = typeof(T).Namespace + "." + node.Value.Value + suffix;
				var type = Assembly.GetExecutingAssembly().GetType(name);
				if (type == null || type.IsAbstract || !typeof(T).IsAssignableFrom(type))
					throw new YamlException($"{node.Location}: nothing plays {node.Value.Value}: there is no class {name}.");

				return (T)Activator.CreateInstance(type);
			});
		}

		/// <summary>The things listed under <paramref name="key"/>, numbered from 0, each made from its node and then loaded.</summary>
		public static IReadOnlyList<T> LoadNumbered<T>(MiniYaml yaml, string key, Func<MiniYamlNode, T> make)
		{
			var things = new List<T>();
			foreach (var node in Nodes(yaml, key))
			{
				if (node.Key != things.Count.ToStringInvariant())
					throw new YamlException($"{node.Location}: {key} has {node.Key} where {things.Count} comes next.");

				things.Add(Load(make(node), node));
			}

			return things;
		}

		/// <summary>Loads the fields of <paramref name="thing"/> from a node, which may hold nothing else.</summary>
		public static T Load<T>(T thing, MiniYamlNode node)
		{
			var type = thing.GetType();
			var fields = FieldLoader.GetTypeLoadInfo(type).Select(f => f.YamlName).ToHashSet();
			foreach (var child in node.Value.Nodes)
				if (!fields.Contains(child.Key))
					throw new YamlException($"{child.Location}: {type.Name} has no field {child.Key}.");

			try
			{
				FieldLoader.Load(thing, node.Value);
			}
			catch (FieldLoader.MissingFieldsException e)
			{
				throw new YamlException($"{node.Location}: {type.Name} {node.Key}: {e.Message}");
			}

			return thing;
		}

		static IEnumerable<MiniYamlNode> Nodes(MiniYaml yaml, string key)
		{
			return yaml.NodeWithKeyOrDefault(key)?.Value.Nodes ?? Enumerable.Empty<MiniYamlNode>();
		}
	}
}
