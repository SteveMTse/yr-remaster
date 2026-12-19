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
using OpenRA.Mods.Cnc.Traits;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.RA2.Traits;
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

		// The engine keeps Crushable's and PortableChrono's info types to itself, so a test names them.
		static TraitInfo Crushable(params (string Key, string Value)[] fields)
		{
			return TraitYaml.Load("OpenRA.Mods.Common.Traits.CrushableInfo", typeof(MobileInfo), fields);
		}

		static TraitInfo PortableChrono(params (string Key, string Value)[] fields)
		{
			return TraitYaml.Load("OpenRA.Mods.Cnc.Traits.PortableChronoInfo", typeof(ChronoshiftableInfo), fields);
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
			var paused = ("PauseOnCondition", "frozen");
			var disabled = ("RequiresCondition", "!frozen");
			var traits = new TraitInfo[]
			{
				Erasable(),
				TraitYaml.Load<AttackFrontalInfo>(paused),
				TraitYaml.Load<AttackLeapInfo>(paused),
				TraitYaml.Load<ArmamentInfo>(("Weapon", "bite"), paused),
				TraitYaml.Load<TurretedInfo>(paused),
				TraitYaml.Load<CloakInfo>(paused),
				TraitYaml.Load<MobileInfo>(("Locomotor", "foot"), ("PauseOnCondition", "notmobile || frozen")),
				TraitYaml.Load<InfestOnAttackInfo>(("ArmamentNames", "primary"), paused),
				TraitYaml.Load<TransformsInfo>(("IntoActor", "building"), paused),
				TraitYaml.Load<GrantConditionOnDeployInfo>(("DeployedCondition", "deployed"), paused),
				TraitYaml.Load<GrantTimedConditionOnDeployInfo>(("DeployedCondition", "deployed"), paused),
				TraitYaml.Load<MindControllerInfo>(("ControllingCondition", "controlling"), paused),
				TraitYaml.Load<MindControllableInfo>(paused),
				TraitYaml.Load<GrinderInfo>(("RefundPercent", "50"), paused),
				TraitYaml.Load<GattlingInfo>(("Condition", "gattling"), ("Stages", "100"), paused),
				TraitYaml.Load<TankBunkerInfo>(paused),
				TraitYaml.Load<BerserkableInfo>(("RequiresCondition", "berserk"), paused),
				TraitYaml.Load<CargoInfo>(disabled),
				TraitYaml.Load<PeriodicExplosionInfo>(("Weapon", "blast"), ("RequiresCondition", "deployed && !frozen")),
				TraitYaml.Load<SellableInfo>(disabled),
				TraitYaml.Load<CapturableInfo>(("Types", "building"), disabled),
				TraitYaml.Load<DemolishableInfo>(disabled),
				TraitYaml.Load<ChronoshiftableWithSpriteEffectInfo>(disabled),
				TraitYaml.Load<SlaveMinerParentInfo>(("Actors", "slave"), disabled),
				TraitYaml.Load<SlaveDockInfo>(("Type", "Slave"), disabled),
				TraitYaml.Load<DrainableInfo>(disabled),
				Crushable(disabled),
				PortableChrono(paused),
				TraitYaml.Load<TargetableInfo>(("TargetTypes", "Ground"), disabled),
			};

			var errors = Check(new[] { Weapon("Ground", false) }, traits);
			Assert.That(errors, Is.Empty);
		}

		[TestCase("AttackFrontal")]
		[TestCase("Turreted")]
		[TestCase("Mobile")]
		[TestCase("Cloak")]
		[TestCase("InfestOnAttack")]
		[TestCase("Transforms")]
		[TestCase("GrantConditionOnDeploy")]
		[TestCase("GrantTimedConditionOnDeploy")]
		[TestCase("PortableChrono")]
		[TestCase("MindController")]
		[TestCase("MindControllable")]
		[TestCase("Grinder")]
		[TestCase("Gattling")]
		[TestCase("TankBunker")]
		[TestCase("Berserkable")]
		public void ATraitThatGoesOnIsReported(string name)
		{
			var trait = name switch
			{
				"AttackFrontal" => TraitYaml.Load<AttackFrontalInfo>(),
				"Turreted" => TraitYaml.Load<TurretedInfo>(),
				"Mobile" => TraitYaml.Load<MobileInfo>(("Locomotor", "foot")),
				"Cloak" => TraitYaml.Load<CloakInfo>(),
				"InfestOnAttack" => TraitYaml.Load<InfestOnAttackInfo>(("ArmamentNames", "primary")),
				"Transforms" => TraitYaml.Load<TransformsInfo>(("IntoActor", "building")),
				"GrantConditionOnDeploy" => TraitYaml.Load<GrantConditionOnDeployInfo>(("DeployedCondition", "deployed")),
				"GrantTimedConditionOnDeploy" => TraitYaml.Load<GrantTimedConditionOnDeployInfo>(("DeployedCondition", "deployed")),
				"PortableChrono" => PortableChrono(),
				"MindController" => TraitYaml.Load<MindControllerInfo>(("ControllingCondition", "controlling")),
				"MindControllable" => TraitYaml.Load<MindControllableInfo>(),
				"Grinder" => TraitYaml.Load<GrinderInfo>(("RefundPercent", "50")),
				"Gattling" => TraitYaml.Load<GattlingInfo>(("Condition", "gattling"), ("Stages", "100")),
				"TankBunker" => TraitYaml.Load<TankBunkerInfo>(),
				"Berserkable" => TraitYaml.Load<BerserkableInfo>(("RequiresCondition", "berserk")),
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

		[TestCase("Cargo")]
		[TestCase("PeriodicExplosion")]
		[TestCase("Sellable")]
		[TestCase("Capturable")]
		[TestCase("Demolishable")]
		[TestCase("Crushable")]
		[TestCase("Chronoshiftable")]
		[TestCase("ChronoshiftableWithSpriteEffect")]
		[TestCase("SlaveMinerParent")]
		[TestCase("SlaveDock")]
		[TestCase("Drainable")]
		public void ATraitThatStaysEnabledIsReported(string name)
		{
			var trait = name switch
			{
				"Cargo" => TraitYaml.Load<CargoInfo>(),
				"PeriodicExplosion" => TraitYaml.Load<PeriodicExplosionInfo>(("Weapon", "blast")),
				"Sellable" => TraitYaml.Load<SellableInfo>(),
				"Capturable" => TraitYaml.Load<CapturableInfo>(("Types", "building")),
				"Demolishable" => TraitYaml.Load<DemolishableInfo>(),
				"Crushable" => Crushable(),
				"Chronoshiftable" => TraitYaml.Load<ChronoshiftableInfo>(),
				"ChronoshiftableWithSpriteEffect" => TraitYaml.Load<ChronoshiftableWithSpriteEffectInfo>(),
				"SlaveMinerParent" => TraitYaml.Load<SlaveMinerParentInfo>(("Actors", "slave")),
				"SlaveDock" => TraitYaml.Load<SlaveDockInfo>(("Type", "Slave")),
				"Drainable" => TraitYaml.Load<DrainableInfo>(),
				_ => throw new ArgumentException($"No test builds a {name}.", nameof(name)),
			};

			var errors = Check(NoWeapons, Erasable(), trait);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain(name));
				Assert.That(errors[0], Does.Contain("RequiresCondition is empty"));
			});
		}

		// A unit's own rules can replace the condition a template gives a trait, as the Guardian GI's do his crush's.
		[Test]
		public void ARequiresConditionOfSomethingElseIsReported()
		{
			var crushable = Crushable(("RequiresCondition", "undeployed"));
			var errors = Check(NoWeapons, Erasable(), crushable);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Crushable"));
				Assert.That(errors[0], Does.Contain("'undeployed'"));
			});
		}

		// A leap's landing attacks whether or not its attack is paused, so only a leaper's own armaments stop its bite.
		[Test]
		public void ALeapersArmamentThatGoesOnIsReported()
		{
			var leap = TraitYaml.Load<AttackLeapInfo>(("PauseOnCondition", "frozen"));
			var pausing = TraitYaml.Load<ArmamentInfo>(("Weapon", "bite"), ("PauseOnCondition", "frozen"));
			var going = TraitYaml.Load<ArmamentInfo>(("Weapon", "infest"));
			var errors = Check(NoWeapons, Erasable(), leap, pausing, going);
			Assert.Multiple(() =>
			{
				Assert.That(errors, Has.Count.EqualTo(1));
				Assert.That(errors[0], Does.Contain("Armament must pause"));
			});
		}

		[Test]
		public void AnArmamentOfAnActorThatDoesntLeapIsLeftAlone()
		{
			var attack = TraitYaml.Load<AttackFrontalInfo>(("PauseOnCondition", "frozen"));
			var armament = TraitYaml.Load<ArmamentInfo>(("Weapon", "gun"));
			var errors = Check(NoWeapons, Erasable(), attack, armament);
			Assert.That(errors, Is.Empty);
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
