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
using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Primitives;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class TargetableByArmorTest
	{
		static readonly BitSet<TargetableType> ArmorType = new("Armor.TestPlate");

		sealed class FakeTargetable : ITargetable, IDisabledTrait
		{
			public bool IsTraitDisabled { get; init; }
			public BitSet<TargetableType> TargetTypes => new("TestGround");
			public bool TargetableBy(Actor self, Actor byActor) { return !IsTraitDisabled; }
			public bool RequiresForceFire => false;
		}

		static ITargetableInfo Loaded(params (string Key, string Value)[][] armors)
		{
			var info = TraitYaml.Load<TargetableByArmorInfo>();
			var traits = armors.Select(a => (TraitInfo)TraitYaml.Load<ArmorInfo>(a)).Append(info).ToArray();
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, new ActorInfo("tactor", traits));
			return info;
		}

		static (string Key, string Value)[] Armor(string type) { return new[] { ("Type", type) }; }

		[Test]
		public void TheTypeIsNamedAfterTheArmor()
		{
			Assert.That(Loaded(Armor("TestPlate")).GetTargetTypes(), Is.EqualTo(ArmorType));
		}

		[Test]
		public void WithoutArmorThereIsNoType()
		{
			Assert.That(Loaded().GetTargetTypes().IsEmpty, Is.True);
			Assert.That(Loaded(Array.Empty<(string, string)>()).GetTargetTypes().IsEmpty, Is.True);
		}

		[Test]
		public void TwoArmorsAreRefused()
		{
			var error = Assert.Throws<YamlException>(() => Loaded(Armor("TestPlate"), Armor("TestWood")));
			Assert.That(error.Message, Does.StartWith("tactor: "));
		}

		[TestCase(new[] { false }, true)]
		[TestCase(new[] { true, false }, true)]
		[TestCase(new[] { true }, false)]
		[TestCase(new bool[0], false)]
		public void TheArmorCountsOnlyWhileSomethingElseCanBeAimedAt(bool[] othersDisabled, bool expected)
		{
			var others = othersDisabled.Select(d => (ITargetable)new FakeTargetable { IsTraitDisabled = d }).ToArray();
			var types = TargetableByArmor.TypesBeside(others, ArmorType);
			Assert.That(types, Is.EqualTo(expected ? ArmorType : default));
		}
	}
}
