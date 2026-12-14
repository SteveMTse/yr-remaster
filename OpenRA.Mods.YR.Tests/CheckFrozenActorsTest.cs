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
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckFrozenActorsTest
	{
		static readonly WeaponInfo[] NoWeapons = Array.Empty<WeaponInfo>();

		// The errors the check reports for one actor, "unit", with the traits given, among the weapons given.
		static List<string> Check(WeaponInfo[] weapons, params TraitInfo[] traits)
		{
			var errors = new List<string>();
			CheckFrozenActors.Check(errors.Add, new[] { new ActorInfo("unit", traits) }, weapons);
			return errors;
		}

		// A weapon that aims at the target types given, as the rules write them ("Ground, Erasable"), with a temporal
		// warhead or none.
		static WeaponInfo Weapon(string validTargets, bool temporal)
		{
			var weapon = TraitYaml.Weapon(null, ("ValidTargets", validTargets));
			if (temporal)
				weapon.Warheads.Add(new TemporalWarhead());

			return weapon;
		}

		// The trait that lets a temporal beam freeze the actor, with "frozen" as its condition.
		static ErasableInfo Erasable()
		{
			return TraitYaml.Load<ErasableInfo>(("FrozenCondition", "frozen"));
		}

		[Test]
		public void AnActorThatCantBeFrozenIsLeftAlone()
		{
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "foot"));
			var errors = Check(NoWeapons, mobile);
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AnEmptyFrozenConditionIsLeftAlone()
		{
			var erasable = TraitYaml.Load<ErasableInfo>(("FrozenCondition", ""));
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "foot"));
			var errors = Check(NoWeapons, erasable, mobile);
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void AnActorThatStopsEverythingPasses()
		{
			var attack = TraitYaml.Load<AttackFrontalInfo>(("PauseOnCondition", "frozen"));
			var turret = TraitYaml.Load<TurretedInfo>(("PauseOnCondition", "frozen"));
			var cloak = TraitYaml.Load<CloakInfo>(("PauseOnCondition", "frozen"));
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "foot"), ("PauseOnCondition", "notmobile || frozen"));
			var cargo = TraitYaml.Load<CargoInfo>(("RequiresCondition", "!frozen"));
			var targetable = TraitYaml.Load<TargetableInfo>(
				("TargetTypes", "Ground"), ("RequiresCondition", "!frozen"));
			var weapons = new[] { Weapon("Ground", false) };
			var errors = Check(weapons, Erasable(), attack, turret, cloak, mobile, cargo, targetable);
			Assert.That(errors, Is.Empty);
		}

		[TestCase("AttackFrontal")]
		[TestCase("Turreted")]
		[TestCase("Mobile")]
		[TestCase("Cloak")]
		public void ATraitThatGoesOnIsReported(string name)
		{
			TraitInfo trait = name switch
			{
				"AttackFrontal" => TraitYaml.Load<AttackFrontalInfo>(),
				"Turreted" => TraitYaml.Load<TurretedInfo>(),
				"Mobile" => TraitYaml.Load<MobileInfo>(("Locomotor", "foot")),
				"Cloak" => TraitYaml.Load<CloakInfo>(),
				_ => throw new ArgumentException($"No test builds a {name}.", nameof(name)),
			};

			var errors = Check(NoWeapons, Erasable(), trait);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain(name));
				Assert.That(errors[0], Does.Contain("PauseOnCondition"));
			});
		}

		[Test]
		public void APauseOnSomethingElseIsReported()
		{
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "foot"), ("PauseOnCondition", "notmobile"));
			var errors = Check(NoWeapons, Erasable(), mobile);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Mobile"));
				Assert.That(errors[0], Does.Contain("'notmobile'"));
			});
		}

		[Test]
		public void CargoThatStaysOpenIsReported()
		{
			var cargo = TraitYaml.Load<CargoInfo>();
			var errors = Check(NoWeapons, Erasable(), cargo);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Cargo"));
				Assert.That(errors[0], Does.Contain("empty"));
			});
		}

		[Test]
		public void ATargetableTypeOrdinaryWeaponsAimAtIsReported()
		{
			var targetable = TraitYaml.Load<TargetableInfo>(("TargetTypes", "Ground"));
			var errors = Check(new[] { Weapon("Ground", false) }, Erasable(), targetable);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Targetable"));
			});
		}

		[Test]
		public void ATypeOnlyTemporalWeaponsAimAtIsExempt()
		{
			var targetable = TraitYaml.Load<TargetableInfo>(("TargetTypes", "Erasable"));
			var errors = Check(new[] { Weapon("Erasable", true), Weapon("Ground", false) }, Erasable(), targetable);
			Assert.That(errors, Is.Empty);
		}

		[Test]
		public void ATypeBothKindsAimAtIsReported()
		{
			var targetable = TraitYaml.Load<TargetableInfo>(("TargetTypes", "Ground"));
			var weapons = new[] { Weapon("Ground, Erasable", true), Weapon("Ground", false) };
			var errors = Check(weapons, Erasable(), targetable);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Targetable"));
			});
		}

		[Test]
		public void ATypeNoWeaponAimsAtIsReported()
		{
			var targetable = TraitYaml.Load<TargetableInfo>(("TargetTypes", "Repair"));
			var errors = Check(new[] { Weapon("Erasable", true) }, Erasable(), targetable);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Targetable"));
			});
		}

		[Test]
		public void ATypeAnOrdinaryWeaponSharesWithTheTemporalOnesIsReported()
		{
			var targetable = TraitYaml.Load<TargetableInfo>(("TargetTypes", "Erasable"));
			var errors = Check(new[] { Weapon("Erasable", true), Weapon("Erasable", false) }, Erasable(), targetable);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Targetable"));
			});
		}
	}
}
