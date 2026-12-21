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

using System.Collections.Generic;
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Traits.Render;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Lint;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class CheckDeathReactionsTest
	{
		// Shows every death that these tests' other soldiers may lack, as one of the mod's soldiers does.
		static readonly ActorInfo Conscript =
			new("conscript", Animates("BulletDeath: 1", "FlameDeath: 6", "MutationDeath: 1"));

		static List<string> Check(WeaponInfo[] weapons, params ActorInfo[] actors)
		{
			var errors = new List<string>();
			CheckDeathReactions.Check(errors.Add, actors, weapons);
			return errors;
		}

		static WithDeathAnimationInfo Animates(params string[] deathTypes)
		{
			return Animation("DeathTypes:\n\t" + string.Join("\n\t", deathTypes));
		}

		static WithDeathAnimationInfo Animation(string yaml)
		{
			var info = new WithDeathAnimationInfo();
			FieldLoader.Load(info, new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
			return info;
		}

		static WeaponInfo Weapon(params string[] damageTypesOfWarheads)
		{
			return WeaponOfDamage("1", damageTypesOfWarheads);
		}

		static WeaponInfo WeaponOfDamage(string damage, params string[] damageTypesOfWarheads)
		{
			var weapon = TraitYaml.Weapon(null);
			var warheads = new List<IWarhead>();
			foreach (var damageTypes in damageTypesOfWarheads)
				warheads.Add(TraitYaml.Load<TargetDamageWarhead>(("Damage", damage), ("DamageTypes", damageTypes)));

			typeof(WeaponInfo).GetField(nameof(WeaponInfo.Warheads)).SetValue(weapon, warheads);
			return weapon;
		}

		static string Vanishes(string actor, string deathTypes)
		{
			return $"Actor type `{actor}` vanishes as it dies by {deathTypes}: none of its traits shows a death for that.";
		}

		[Test]
		public void ASoldierWithAnAnimationForEveryDeathPasses()
		{
			Assert.That(Check(new[] { Weapon("BulletDeath"), Weapon("FlameDeath") }, Conscript), Is.Empty);
		}

		[Test]
		public void ADeathThatASoldierShowsNothingForIsReported()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("BulletDeath"), Weapon("FlameDeath") }, Conscript, dog),
				Is.EqualTo(new[] { Vanishes("dog", "FlameDeath") }));
		}

		[Test]
		public void OneOfAWarheadsDeathTypesIsEnough()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("FlameDeath, BulletDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void TheDeathTypesOfAWarheadAreReportedTogether()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("MutationDeath, FlameDeath") }, Conscript, dog),
				Is.EqualTo(new[] { Vanishes("dog", "FlameDeath, MutationDeath") }));
		}

		[Test]
		public void EachWarheadOfAWeaponIsLookedAt()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("BulletDeath", "FlameDeath") }, Conscript, dog),
				Is.EqualTo(new[] { Vanishes("dog", "FlameDeath") }));
		}

		[Test]
		public void ADeathThatTwoWeaponsGiveIsReportedOnceForEachSoldier()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			var cow = new ActorInfo("cow", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("FlameDeath"), Weapon("FlameDeath") }, Conscript, dog, cow),
				Is.EqualTo(new[] { Vanishes("dog", "FlameDeath"), Vanishes("cow", "FlameDeath") }));
		}

		[Test]
		public void AnActorThatTakesItsPlaceIsEnough()
		{
			var burning = TraitYaml.Load<SpawnActorOnDeathInfo>(("Actor", "flameguy"), ("DeathType", "FlameDeath"));
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"), burning);
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void AMutationIsEnough()
		{
			var mutation = TraitYaml.Load<MutatesOnDeathInfo>(
				("Actor", "brute"), ("DeathTypes", "MutationDeath"), ("Image", "mutation"));
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"), mutation);
			Assert.That(Check(new[] { Weapon("MutationDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void AnActorThatTakesItsPlaceWhateverKillsItIsEnough()
		{
			var corpse = TraitYaml.Load<SpawnActorOnDeathInfo>(("Actor", "corpse"));
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"), corpse);
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void AnAnimationThatPlaysWhateverKillsItIsEnough()
		{
			var dog = new ActorInfo("dog", Animation("UseDeathTypeSuffix: false"));
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void ATraitWithAConditionCounts()
		{
			var dog = new ActorInfo("dog", Animation("RequiresCondition: ablaze\nDeathTypes:\n\tFlameDeath: 1"));
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void ABlastAtItsDeathIsEnough()
		{
			var cloud = TraitYaml.Load<FireWarheadsOnDeathInfo>(("Weapon", "Cloud"), ("DeathTypes", "FlameDeath"));
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"), cloud);
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
			Assert.That(Check(new[] { Weapon("MutationDeath") }, Conscript, dog),
				Is.EqualTo(new[] { Vanishes("dog", "MutationDeath") }));
		}

		[Test]
		public void ABlastWhateverKillsItIsEnough()
		{
			var bomb = TraitYaml.Load<FireWarheadsOnDeathInfo>(("Weapon", "Bomb"));
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"), bomb);
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void AWarheadWhoseDamageTypesNoSoldierShowsADeathForIsReportedForEach()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("TriggerProne, Prone50Percent") }, Conscript, dog),
				Is.EqualTo(new[]
				{
					Vanishes("conscript", "Prone50Percent, TriggerProne"), Vanishes("dog", "Prone50Percent, TriggerProne")
				}));
		}

		[Test]
		public void OnlyTheDeathTypesOfAWarheadAreReportedIfItHasAny()
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { Weapon("Prone50Percent, FlameDeath") }, Conscript, dog),
				Is.EqualTo(new[] { Vanishes("dog", "FlameDeath") }));
		}

		[TestCase("0")]
		[TestCase("-1")]
		public void AWarheadThatDoesNoHarmKillsNobody(string damage)
		{
			var dog = new ActorInfo("dog", Animates("BulletDeath: 2"));
			Assert.That(Check(new[] { WeaponOfDamage(damage, "FlameDeath") }, Conscript, dog), Is.Empty);
		}

		[Test]
		public void AWarheadWithoutDamageTypesIsPassedOver()
		{
			Assert.That(Check(new[] { Weapon("") }, Conscript), Is.Empty);
		}

		[Test]
		public void AnActorWithoutADeathAnimationIsNoSoldier()
		{
			var burning = TraitYaml.Load<SpawnActorOnDeathInfo>(("Actor", "wreck"), ("DeathType", "BulletDeath"));
			Assert.That(Check(new[] { Weapon("FlameDeath") }, Conscript, new ActorInfo("tank", burning)), Is.Empty);
		}
	}
}
