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
using NUnit.Framework;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class MissionInitsTest
	{
		[Test]
		public void WhatTheMapLeavesOutOfAUnitStaysOpen()
		{
			var grouped = Load<MissionUnitInit>("Group: 5");
			Assert.That(grouped.Group, Is.EqualTo(5));
			Assert.That(grouped.Posture, Is.Null);
			Assert.That(grouped.IsRecruited, Is.Null);
			Assert.That(grouped.Rank, Is.Null);

			var asleep = Load<MissionUnitInit>("Posture: Sleep\nIsRecruited: False");
			Assert.That(asleep.Group, Is.Null);
			Assert.That(asleep.Posture, Is.EqualTo(Posture.Sleep));
			Assert.That(asleep.IsRecruited, Is.False);
		}

		[Test]
		public void WhatTheMapLeavesOutOfABuildingStaysOpen()
		{
			var keepsake = Load<MissionBuildingInit>("IsSold: False");
			Assert.That(keepsake.IsSold, Is.False);
			Assert.That(keepsake.IsRepaired, Is.Null);
		}

		[TestCaseSource(nameof(CompositeInits))]
		public void NoInitHasADefaultThatTheEngineWouldNeverRun(Type type)
		{
			var constructed = Activator.CreateInstance(type);
			var made = RuntimeHelpers.GetUninitializedObject(type);
			foreach (var field in type.GetFields(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
				Assert.That(field.GetValue(constructed), Is.EqualTo(field.GetValue(made)), field.Name);
		}

		static IEnumerable<Type> CompositeInits()
		{
			return typeof(MissionUnitInit).Assembly.GetTypes()
				.Where(t => !t.IsAbstract && t.IsSubclassOf(typeof(CompositeActorInit)));
		}

		// As the engine loads what a map says of an actor.
		static T Load<T>(string yaml) where T : CompositeActorInit
		{
			var init = (T)RuntimeHelpers.GetUninitializedObject(typeof(T));
			init.Initialize(new MiniYaml(null, MiniYaml.FromString(yaml, "map.yaml")));
			return init;
		}
	}
}
