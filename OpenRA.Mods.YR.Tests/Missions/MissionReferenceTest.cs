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
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionReferenceTest
	{
		static readonly Dictionary<string, MissionPart[]> PartsOf = new()
		{
			{ "Animation", new[] { MissionPart.Animation } },
			{ "Crate", new[] { MissionPart.Crate } },
			{ "Difficulties", new[] { MissionPart.Difficulty } },
			{ "GivenBy", new[] { MissionPart.Trigger } },
			{ "House", new[] { MissionPart.House } },
			{ "Members", new[] { MissionPart.Unit } },
			{ "Power", new[] { MissionPart.Superweapon } },
			{ "ReachedBy", new[] { MissionPart.Trigger } },
			{ "Script", new[] { MissionPart.Script } },
			{ "Sound", new[] { MissionPart.Sound } },
			{ "Speech", new[] { MissionPart.Speech } },
			{ "Tag", new[] { MissionPart.Tag } },
			{ "Team", new[] { MissionPart.Team } },
			{ "Teams", new[] { MissionPart.Team } },
			{ "Text", new[] { MissionPart.Text } },
			{ "TransportWaypoint", new[] { MissionPart.Waypoint } },
			{ "Trigger", new[] { MissionPart.Trigger } },
			{ "Type", new[] { MissionPart.Actor, MissionPart.Building, MissionPart.Unit, MissionPart.TechLevel } },
			{ "Waypoint", new[] { MissionPart.Waypoint } }
		};

		static readonly Type[] TypesOfNames =
		{
			typeof(string), typeof(string[]), typeof(HashSet<string>), typeof(int), typeof(int?)
		};

		/// <summary>The fields that a mission's rules fill and that go by the name of one of its parts.</summary>
		static IEnumerable<FieldInfo> FieldsThatNameAPart()
		{
			var loaded = new[] { typeof(MissionEvent), typeof(MissionAction), typeof(MissionStep) };
			return typeof(MissionEvent).Assembly.GetTypes()
				.Where(t => t.Namespace == typeof(MissionEvent).Namespace
					&& (loaded.Any(l => l.IsAssignableFrom(t)) || t.Name.EndsWith("Info", StringComparison.Ordinal)))
				.SelectMany(t => t.GetFields(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
				.Where(f => PartsOf.ContainsKey(f.Name) && TypesOfNames.Contains(f.FieldType));
		}

		[TestCaseSource(nameof(FieldsThatNameAPart))]
		public void AFieldThatNamesAPartIsMarkedForTheLint(FieldInfo field)
		{
			var mark = field.GetCustomAttribute<MissionReferenceAttribute>();
			Assert.That(mark, Is.Not.Null);
			Assert.That(PartsOf[field.Name], Does.Contain(mark.To));
		}

		[Test]
		public void EveryPartHasAFieldThatNamesIt()
		{
			Assert.That(FieldsThatNameAPart().Select(f => f.Name).Distinct(), Is.EquivalentTo(PartsOf.Keys));
		}
	}
}
