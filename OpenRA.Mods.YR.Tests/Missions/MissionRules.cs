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
using System.Runtime.CompilerServices;
using OpenRA.Mods.YR.Missions;
using OpenRA.Mods.YR.Traits;
using OpenRA.Support;

namespace OpenRA.Mods.YR.Tests
{
	/// <summary>Writes a mission's data as its rules hold it, with a line for each trigger, and plays it without a world.</summary>
	static class MissionRules
	{
		/// <summary>A tag with its triggers.</summary>
		public static MiniYamlNode Tag(string id, string repeat, params MiniYamlNode[] triggers)
		{
			return Node(id, "", Node("Repeat", repeat), Node("Triggers", "", triggers));
		}

		/// <summary>
		/// A trigger whose events and actions are each given as their name and then their fields, such as
		/// "TimeElapsed Seconds=3, Destroyed", or as nothing at all.
		/// </summary>
		public static MiniYamlNode Trigger(string id, string events, string actions, params MiniYamlNode[] more)
		{
			var nodes = new[] { Node("House", "Blue"), Parts("Events", events), Parts("Actions", actions) };
			return Node(id, "", nodes.Concat(more).ToArray());
		}

		public static MiniYamlNode Node(string key, string value, params MiniYamlNode[] nodes)
		{
			return new MiniYamlNode(key, new MiniYaml(value, nodes));
		}

		/// <summary>The same node with one field more.</summary>
		public static MiniYamlNode With(this MiniYamlNode node, string key, string value)
		{
			return Node(node.Key, node.Value.Value, node.Value.Nodes.Append(Node(key, value)).ToArray());
		}

		/// <summary>The mission's data with these tags.</summary>
		public static MissionTriggersInfo Info(params MiniYamlNode[] tags)
		{
			var info = new MissionTriggersInfo();
			FieldLoader.Load(info, new MiniYaml("", new[] { Node("Tags", "", tags) }));
			return info;
		}

		/// <summary>One of the mission's traits with the data that a map's rules hold for it.</summary>
		public static T Load<T>(string text)
			where T : new()
		{
			var info = new T();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(text, "triggers.yaml")));
			return info;
		}

		/// <summary>The mission with these tags, at its start.</summary>
		public static MissionState Play(params MiniYamlNode[] tags)
		{
			return Play(Info(tags));
		}

		public static MissionState Play(MissionTriggersInfo info, string difficulty = "medium", int seed = 1)
		{
			return new MissionState(info, difficulty, new MersenneTwister(seed), null);
		}

		/// <summary>A script whose steps are each given as their name and then their fields, such as "Guard Tenths=1".</summary>
		public static MissionScriptInfo Script(string steps)
		{
			return MissionYaml.Load(new MissionScriptInfo("script"), Node("script", "", Parts("Steps", steps)));
		}

		/// <summary>A script with steps that no rules can name.</summary>
		public static MissionScriptInfo Script(params MissionStep[] steps)
		{
			var script = new MissionScriptInfo("script");
			typeof(MissionScriptInfo).GetField(nameof(MissionScriptInfo.Steps)).SetValue(script, steps);
			return script;
		}

		/// <summary>Has a trigger wait for events that no rules can name.</summary>
		public static void SetEvents(MissionTriggerInfo trigger, params MissionEvent[] events)
		{
			typeof(MissionTriggerInfo).GetField(nameof(MissionTriggerInfo.Events)).SetValue(trigger, events);
		}

		/// <summary>A type of team with these members, and one field more if <paramref name="field"/> names one.</summary>
		public static MissionTeamInfo TeamType(string members, string field = null, string value = "true")
		{
			var nodes = new List<MiniYamlNode> { Node("House", "Blue"), Node("Script", "script"), Node("Members", members) };
			if (field != null)
				nodes.Add(Node(field, value));

			return MissionYaml.Load(new MissionTeamInfo("type"), Node("type", "", nodes.ToArray()));
		}

		public static void Tick(this MissionState mission, int ticks)
		{
			for (var i = 0; i < ticks; i++)
				mission.Tick();
		}

		/// <summary>Raises something with the mission's first tag.</summary>
		public static void Raise(this MissionState mission, Occurrence occurrence, Actor carrier = null)
		{
			mission.Raise(mission.Tags[0], new MissionMoment(occurrence, carrier));
		}

		/// <summary>An actor that has no world, and can only be told from others.</summary>
		public static Actor Carrier(uint id)
		{
			var actor = (Actor)RuntimeHelpers.GetUninitializedObject(typeof(Actor));
			typeof(Actor).GetField(nameof(Actor.ActorID), BindingFlags.Public | BindingFlags.Instance).SetValue(actor, id);
			return actor;
		}

		static MiniYamlNode Parts(string key, string parts)
		{
			var nodes = parts.Split(", ", StringSplitOptions.RemoveEmptyEntries).Select((part, i) =>
			{
				var words = part.Split(' ');
				var fields = words.Skip(1).Select(w => w.Split('=')).Select(f => Node(f[0], f[1])).ToArray();
				return Node(i.ToStringInvariant(), words[0], fields);
			});

			return Node(key, "", nodes.ToArray());
		}
	}
}
