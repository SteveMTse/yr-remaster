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
using System.IO;
using System.Linq;
using System.Text.Json;
using NUnit.Framework;
using OpenRA.Mods.Common.HitShapes;
using OpenRA.Mods.Common.Projectiles;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.UtilityCommands;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class EffectiveRulesJsonCommandTest
	{
		static JsonElement Written(Action<Utf8JsonWriter> write)
		{
			using var stream = new MemoryStream();
			using (var writer = new Utf8JsonWriter(stream))
				write(writer);

			return JsonDocument.Parse(stream.ToArray()).RootElement.Clone();
		}

		// An object with the one entry, as the command writes each actor and weapon among the others.
		static void WriteOneNamed(string kind, string name, Utf8JsonWriter writer, Action write)
		{
			writer.WriteStartObject();
			EffectiveRulesJsonCommand.WriteNamed(kind, name, writer, write);
			writer.WriteEndObject();
		}

		static T Named<T>(T info, string instanceName) where T : TraitInfo
		{
			typeof(TraitInfo).GetField(nameof(TraitInfo.InstanceName)).SetValue(info, instanceName);
			return info;
		}

		static SpreadDamageWarhead Warhead(string yaml)
		{
			return FieldLoader.Load<SpreadDamageWarhead>(new MiniYaml("", MiniYaml.FromString(yaml, "test.yaml")));
		}

		[Test]
		public void AnUnnamedTraitIsKeyedByItsName()
		{
			Assert.That(EffectiveRulesJsonCommand.TraitKey(new HealthInfo()), Is.EqualTo("Health"));
		}

		[Test]
		public void ANamedTraitIsKeyedAsItsYamlKey()
		{
			var armament = Named(new ArmamentInfo(), "primary");
			Assert.That(EffectiveRulesJsonCommand.TraitKey(armament), Is.EqualTo("Armament@primary"));
		}

		[Test]
		public void WarheadKeysKeepTheirOrderAndSkipOtherKeys()
		{
			var weapon = new MiniYaml("", MiniYaml.FromString(
				"ReloadDelay: 5\nWarhead@2Eff: CreateEffect\nRange: 4c0\nWarhead@1Dam: SpreadDamage\n", "test.yaml"));

			Assert.That(EffectiveRulesJsonCommand.WarheadKeys(weapon), Is.EqualTo(new[] { "Warhead@2Eff", "Warhead@1Dam" }));
		}

		[Test]
		public void AnActorWritesEveryLoadedFieldIncludingDefaults()
		{
			var health = TraitYaml.Load<HealthInfo>(("HP", "300"));
			var actor = Written(w => EffectiveRulesJsonCommand.WriteActor(new TraitInfo[] { health }, w));

			Assert.That(actor.GetProperty("Health").GetProperty("HP").GetString(), Is.EqualTo("300"));
			Assert.That(actor.GetProperty("Health").GetProperty("NotifyAppliedDamage").GetString(), Is.EqualTo("True"));
		}

		[Test]
		public void TwoTraitsWithOneKeyAreRefused()
		{
			var traits = new TraitInfo[] { Named(new ArmamentInfo(), "primary"), Named(new ArmamentInfo(), "primary") };

			Assert.Throws<InvalidOperationException>(() => Written(w => EffectiveRulesJsonCommand.WriteActor(traits, w)));
		}

		[Test]
		public void AnActorIsWrittenUnderItsName()
		{
			var traits = new TraitInfo[] { TraitYaml.Load<HealthInfo>(("HP", "300")) };

			var actors = Written(w => WriteOneNamed("actor", "ttank", w, () => EffectiveRulesJsonCommand.WriteActor(traits, w)));

			Assert.That(actors.GetProperty("ttank").GetProperty("Health").GetProperty("HP").GetString(), Is.EqualTo("300"));
		}

		[Test]
		public void ARefusalNamesTheActorItConcerns()
		{
			var traits = new TraitInfo[] { Named(new ArmamentInfo(), "primary"), Named(new ArmamentInfo(), "primary") };

			var error = Assert.Throws<InvalidOperationException>(
				() => Written(w => WriteOneNamed("actor", "ttank", w, () => EffectiveRulesJsonCommand.WriteActor(traits, w))));

			Assert.That(error.Message, Is.EqualTo("actor ttank: two traits have the key Armament@primary"));
		}

		[Test]
		public void ADictionaryIsWrittenAsAnObject()
		{
			var warhead = Warhead("Damage: 100\nVersus:\n\tnone: 50\n\theavy: 25\n");
			var fields = Written(w => EffectiveRulesJsonCommand.WriteFields(warhead, w));

			var versus = fields.GetProperty("Versus");
			Assert.That(versus.ValueKind, Is.EqualTo(JsonValueKind.Object));
			Assert.That(versus.GetProperty("heavy").GetString(), Is.EqualTo("25"));
			Assert.That(versus.GetProperty("none").GetString(), Is.EqualTo("50"));
		}

		[Test]
		public void ALocomotorsTerrainIsWrittenAsItsSpeed()
		{
			var locomotor = new LocomotorInfo();
			FieldLoader.Load(locomotor, new MiniYaml("", MiniYaml.FromString("TerrainSpeeds:\n\tClear: 70\n\tRough: 45\n", "test.yaml")));
			var speeds = Written(w => EffectiveRulesJsonCommand.WriteFields(locomotor, w)).GetProperty("TerrainSpeeds");
			Assert.That(speeds.GetProperty("Clear").GetString(), Is.EqualTo("70"));
			Assert.That(speeds.GetProperty("Rough").GetString(), Is.EqualTo("45"));
		}

		[Test]
		public void AWeaponWritesItsWarheadsUnderTheirKeys()
		{
			var weapon = TraitYaml.Weapon(null, ("ReloadDelay", "40"));
			weapon.Warheads.Add(Warhead("Damage: 100\n"));
			var keys = new List<string> { "Warhead@1Dam" };

			var written = Written(w => EffectiveRulesJsonCommand.WriteWeapon(weapon, keys, w));

			Assert.That(written.GetProperty("fields").GetProperty("ReloadDelay").GetString(), Is.EqualTo("40"));
			Assert.That(written.GetProperty("fields").TryGetProperty("Warheads", out _), Is.False);
			var warhead = written.GetProperty("warheads").GetProperty("Warhead@1Dam");
			Assert.That(warhead.GetProperty("$type").GetString(), Is.EqualTo("SpreadDamage"));
			Assert.That(warhead.GetProperty("$fields").GetProperty("Damage").GetString(), Is.EqualTo("100"));
		}

		[Test]
		public void WarheadKeysThatDontMatchTheWarheadsAreRefused()
		{
			var weapon = TraitYaml.Weapon(null);
			weapon.Warheads.Add(Warhead("Damage: 100\n"));

			Assert.Throws<InvalidOperationException>(
				() => Written(w => EffectiveRulesJsonCommand.WriteWeapon(weapon, Array.Empty<string>(), w)));
		}

		[Test]
		public void ARefusalNamesTheWeaponItConcerns()
		{
			var weapon = TraitYaml.Weapon(null);
			weapon.Warheads.Add(Warhead("Damage: 100\n"));

			var error = Assert.Throws<InvalidOperationException>(
				() => Written(w => WriteOneNamed(
					"weapon", "tcannon", w, () => EffectiveRulesJsonCommand.WriteWeapon(weapon, Array.Empty<string>(), w))));

			Assert.That(error.Message, Is.EqualTo("weapon tcannon: 0 warhead keys for 1 warheads"));
		}

		[Test]
		public void AFootprintIsWrittenAsItsRowsFromTheTop()
		{
			var footprint = new Dictionary<CVec, FootprintCellType>
			{
				[new CVec(0, 0)] = FootprintCellType.Occupied,
				[new CVec(1, 0)] = FootprintCellType.Occupied,
				[new CVec(2, 0)] = FootprintCellType.Empty,
				[new CVec(0, 1)] = FootprintCellType.OccupiedPassable,
				[new CVec(1, 1)] = FootprintCellType.Occupied,
				[new CVec(2, 1)] = FootprintCellType.Occupied,
			};

			Assert.That(EffectiveRulesJsonCommand.FootprintText(footprint), Is.EqualTo("xx_ =xx"));
		}

		[Test]
		public void AConditionIsWrittenAsItsExpression()
		{
			var info = TraitYaml.Load<ArmorInfo>(("Type", "Heavy"), ("RequiresCondition", "a && !b"));

			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(info, w));

			Assert.That(written.GetProperty("RequiresCondition").GetString(), Is.EqualTo("a && !b"));
		}

		[TestCase(null, "True")]
		[TestCase("!a", "True")]
		[TestCase("a", "False")]
		[TestCase("!a || b", "True")]
		public void ATraitWithAConditionSaysWhetherItIsOnWhileNothingGrantsOne(string condition, string enabled)
		{
			var info = condition == null ? new ArmorInfo() : TraitYaml.Load<ArmorInfo>(("RequiresCondition", condition));

			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(info, w));

			Assert.That(written.GetProperty("$enabled").GetString(), Is.EqualTo(enabled));
		}

		[Test]
		public void ATraitThatHidesTheEnginesAnswerSaysItToo()
		{
			// CashTrickler checks its rules by a method of its own, so the engine's, which works the answer out, never runs.
			var info = TraitYaml.Load<CashTricklerInfo>(("ShowTicks", "false"));
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, null);

			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(info, w));

			Assert.That(written.GetProperty("$enabled").GetString(), Is.EqualTo("True"));
		}

		[Test]
		public void ATraitWithoutAConditionSaysNothingOfOne()
		{
			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(new HealthInfo(), w));

			Assert.That(written.TryGetProperty("$enabled", out _), Is.False);
		}

		[Test]
		public void ASetIsWrittenAsItsMembersSorted()
		{
			var info = TraitYaml.Load<TargetableInfo>(("TargetTypes", "wheel, infantry"));

			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(info, w));

			var members = written.GetProperty("TargetTypes");
			Assert.That(members.ValueKind, Is.EqualTo(JsonValueKind.Array));
			Assert.That(members.EnumerateArray().Select(m => m.GetString()), Is.EqualTo(new[] { "infantry", "wheel" }));
		}

		[Test]
		public void WarheadKeysLeaveOutARemovedWarhead()
		{
			var weapon = new MiniYaml("", MiniYaml.FromString(
				"Warhead@1Dam: SpreadDamage\nWarhead@2Eff: CreateEffect\n-Warhead@1Dam:\n", "test.yaml"));

			Assert.That(EffectiveRulesJsonCommand.WarheadKeys(weapon), Is.EqualTo(new[] { "Warhead@2Eff" }));
		}

		[Test]
		public void AProjectileIsWrittenWithItsTypeAndFields()
		{
			var weapon = TraitYaml.Weapon(new BulletInfo());

			var written = Written(w => EffectiveRulesJsonCommand.WriteWeapon(weapon, Array.Empty<string>(), w));

			var projectile = written.GetProperty("fields").GetProperty("Projectile");
			Assert.That(projectile.GetProperty("$type").GetString(), Is.EqualTo("Bullet"));
			Assert.That(projectile.GetProperty("$fields").ValueKind, Is.EqualTo(JsonValueKind.Object));
		}

		[Test]
		public void AHitShapeIsWrittenWithItsTypeAndFields()
		{
			var info = new HitShapeInfo();
			typeof(HitShapeInfo).GetField(nameof(HitShapeInfo.Type)).SetValue(info, new CircleShape());

			var written = Written(w => EffectiveRulesJsonCommand.WriteFields(info, w));

			var shape = written.GetProperty("Type");
			Assert.That(shape.GetProperty("$type").GetString(), Is.EqualTo("Circle"));
			Assert.That(shape.GetProperty("$fields").GetProperty("Radius").GetString(), Is.EqualTo("0c426"));
		}
	}
}
