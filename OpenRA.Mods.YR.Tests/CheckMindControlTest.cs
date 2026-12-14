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
using OpenRA.Mods.RA2.Traits;
using OpenRA.Mods.YR.Lint;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckMindControlTest
	{
		static readonly Dictionary<string, WeaponInfo> ControlWeapon = new() { ["control"] = Weapon("MindControl") };

		[Test]
		public void AnActorWithoutMindControlIsLeftAlone()
		{
			Assert.That(Check(ControlWeapon, new ActorInfo("unit", Array.Empty<TraitInfo>())), Is.Empty);
		}

		[Test]
		public void AControllerWhoseNamedArmamentsAllExistIsLeftAlone()
		{
			var controller = Controller(1, true, "primary, secondary", Armament("primary"), Armament("secondary"));

			Assert.That(Check(ControlWeapon, controller), Is.Empty);
		}

		[Test]
		public void AControllerNamingAnArmamentItLacksIsReported()
		{
			var errors = Check(ControlWeapon, Controller(1, true, "primary, secondary", Armament("primary")));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("controller").And.Contain("secondary"));
		}

		[Test]
		public void AnUncontrollableUnitThatAControlWeaponAimsAtIsReported()
		{
			var errors = Check(ControlWeapon, Discarding(), Victim(false, "Ground, MindControl"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("victim"));
		}

		[Test]
		public void AControllableUnitThatAControlWeaponAimsAtIsLeftAlone()
		{
			Assert.That(Check(ControlWeapon, Discarding(), Victim(true, "Ground, MindControl")), Is.Empty);
		}

		[Test]
		public void AUnitThatOnlyAnotherWeaponAimsAtIsLeftAlone()
		{
			var weapons = new Dictionary<string, WeaponInfo>
			{
				["control"] = Weapon("MindControl"),
				["rifle"] = Weapon("Ground"),
			};

			Assert.That(Check(weapons, Discarding(), Victim(false, "Ground")), Is.Empty);
		}

		[Test]
		public void AUnitWhoseTypesTheControlWeaponRulesOutIsLeftAlone()
		{
			var weapons = new Dictionary<string, WeaponInfo> { ["control"] = Weapon("MindControl", "Vehicle") };

			Assert.That(Check(weapons, Discarding(), Victim(false, "MindControl, Vehicle")), Is.Empty);
		}

		[Test]
		public void AUnitIsReportedIfAnyOfItsTargetablesAloneLetsAControlWeaponAimAtIt()
		{
			// Each Targetable may be the only one its conditions leave enabled, so another one's type that the weapon
			// rules out doesn't keep the unit safe.
			var weapons = new Dictionary<string, WeaponInfo> { ["control"] = Weapon("MindControl", "Vehicle") };

			var errors = Check(weapons, Discarding(), Victim(false, "MindControl", "Vehicle"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("victim"));
		}

		[TestCase("mindcontrolling < 3")]
		[TestCase("!empdisable && mindcontrolling < 3")]
		[TestCase("rank-elite && mindcontrolling < 3")]
		public void ARefusingControllerThatFiresOnlyBelowItsCapacityIsLeftAlone(string gate)
		{
			Assert.That(Check(ControlWeapon, Controller(3, false, "primary", Armament("primary", gate))), Is.Empty);
		}

		[TestCase(null)]
		[TestCase("mindcontrolling <= 3")]
		[TestCase("mindcontrolling < 2")]
		[TestCase("rank-elite || mindcontrolling < 3")]
		public void ARefusingControllerWhoseGateMissesItsCapacityIsReported(string gate)
		{
			var errors = Check(ControlWeapon, Controller(3, false, "primary", Armament("primary", gate)));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("controller"));
		}

		[Test]
		public void EachArmamentOfANamedKindIsChecked()
		{
			var controller = Controller(3, false, "primary",
				Armament("primary", "!rank-elite && mindcontrolling < 3"), Armament("primary", "rank-elite"));

			var errors = Check(ControlWeapon, controller);

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("'rank-elite'"));
		}

		[Test]
		public void EachArmamentOfANamedKindFiresAControlWeapon()
		{
			var weapons = new Dictionary<string, WeaponInfo>
			{
				["control"] = Weapon("MindControl"),
				["elitecontrol"] = Weapon("Vehicle"),
			};

			var controller = Controller(1, true, "primary", Armament("primary"), Armament("primary", weapon: "EliteControl"));
			var errors = Check(weapons, controller, Victim(false, "Vehicle"));

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("victim"));
		}

		[Test]
		public void AControllerThatDiscardsNeedsNoGate()
		{
			Assert.That(Check(ControlWeapon, Discarding()), Is.Empty);
		}

		[Test]
		public void AControllerWithNoLimitNeedsNoGate()
		{
			Assert.That(Check(ControlWeapon, Controller(0, false, "primary", Armament("primary"))), Is.Empty);
		}

		[Test]
		public void ARefusingControllerThatCountsByNoConditionIsReportedOnce()
		{
			var controller = Uncounted(3, false, Armament("primary"), Armament("primary", "rank-elite"));

			var errors = Check(ControlWeapon, controller);

			Assert.That(errors, Has.Count.EqualTo(1));
			Assert.That(errors[0], Does.Contain("controller").And.Contain("ControllingCondition"));
		}

		[TestCase(1, true)]
		[TestCase(0, false)]
		public void AControllerThatNeverRefusesNeedsNoCondition(int capacity, bool discardOldest)
		{
			Assert.That(Check(ControlWeapon, Uncounted(capacity, discardOldest, Armament("primary"))), Is.Empty);
		}

		static List<string> Check(Dictionary<string, WeaponInfo> weapons, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckMindControl.Check(errors.Add, actors, weapons);
			return errors;
		}

		// A controller whose MindController counts its units by mindcontrolling.
		static ActorInfo Controller(int capacity, bool discardOldest, string armamentNames, params ArmamentInfo[] armaments)
		{
			return ControllerCountingBy("mindcontrolling", capacity, discardOldest, armamentNames, armaments);
		}

		// A controller of the armaments named primary whose MindController names no condition to count its units by.
		static ActorInfo Uncounted(int capacity, bool discardOldest, params ArmamentInfo[] armaments)
		{
			return ControllerCountingBy(null, capacity, discardOldest, "primary", armaments);
		}

		// A controller whose MindController counts its units by the condition, or by none if it is null.
		static ActorInfo ControllerCountingBy(string condition, int capacity, bool discardOldest, string armamentNames,
			ArmamentInfo[] armaments)
		{
			var fields = new List<(string Key, string Value)>
			{
				("Capacity", capacity.ToStringInvariant()),
				("DiscardOldest", discardOldest ? "True" : "False"),
				("ArmamentNames", armamentNames),
			};

			if (condition != null)
				fields.Add(("ControllingCondition", condition));

			var traits = new List<TraitInfo> { TraitYaml.Load<MindControllerInfo>(fields.ToArray()) };
			traits.AddRange(armaments);
			return new ActorInfo("controller", traits.ToArray());
		}

		static ActorInfo Discarding()
		{
			return Controller(1, true, "primary", Armament("primary"));
		}

		static ArmamentInfo Armament(string name, string requiresCondition = null, string weapon = "control")
		{
			var fields = new List<(string Key, string Value)> { ("Name", name), ("Weapon", weapon) };
			if (requiresCondition != null)
				fields.Add(("RequiresCondition", requiresCondition));

			return TraitYaml.Load<ArmamentInfo>(fields.ToArray());
		}

		static WeaponInfo Weapon(string validTargets, string invalidTargets = null)
		{
			var fields = new List<(string Key, string Value)> { ("ValidTargets", validTargets) };
			if (invalidTargets != null)
				fields.Add(("InvalidTargets", invalidTargets));

			return TraitYaml.Weapon(null, fields.ToArray());
		}

		// One Targetable trait for each list of types.
		static ActorInfo Victim(bool controllable, params string[] targetables)
		{
			var traits = new List<TraitInfo>();
			if (controllable)
				traits.Add(TraitYaml.Load<MindControllableInfo>());

			foreach (var types in targetables)
				traits.Add(TraitYaml.Load<TargetableInfo>(("TargetTypes", types)));

			return new ActorInfo("victim", traits.ToArray());
		}
	}
}
