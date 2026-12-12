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
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	// tools/import/rules_from_ini.py renders tests/fixtures/imported-values.yaml exactly (its pytest
	// checks that). This test checks the other half: the engine merges that output over hand-written
	// rules the way the importer relies on, overriding only the imported fields.
	[TestFixture]
	public class ImportedValuesMergeTest
	{
		const string HandWritten =
			"^TestInfantry:\n\tHealth:\n\t\tHP: 10\n\tMobile:\n\t\tSpeed: 1\n\t\tTurnSpeed: 8\n" +
			"TINFANTRY:\n\tInherits: ^TestInfantry\n\tValued:\n\t\tCost: 5\n" +
			"^TestGun:\n\tReloadDelay: 10\n\tRange: 2c0\n" +
			"\tWarhead@1Dam: SpreadDamage\n\t\tDamage: 1\n\t\tSpread: 128\n\t\tVersus:\n\t\t\tHeavy: 50\n\t\t\tWood: 30\n" +
			"TGUN:\n\tInherits: ^TestGun\n";

		static List<MiniYamlNode> MergeImportedOver(string handWritten)
		{
			var path = Path.Combine(TestContext.CurrentContext.TestDirectory, "fixtures", "imported-values.yaml");
			return MiniYaml.Merge(new[]
			{
				MiniYaml.FromString(handWritten, "hand-written.yaml"),
				MiniYaml.FromString(File.ReadAllText(path), "imported-values.yaml"),
			});
		}

		static MiniYaml Find(IEnumerable<MiniYamlNode> nodes, params string[] keys)
		{
			MiniYaml found = null;
			foreach (var key in keys)
			{
				found = nodes.Single(n => n.Key == key).Value;
				nodes = found.Nodes;
			}

			return found;
		}

		static string Value(IEnumerable<MiniYamlNode> nodes, params string[] keys)
		{
			return Find(nodes, keys).Value;
		}

		[Test]
		public void ImportedActorFieldsOverrideInheritedOnes()
		{
			var merged = MergeImportedOver(HandWritten);

			Assert.That(Value(merged, "TINFANTRY", "Health", "HP"), Is.EqualTo("123"));
			Assert.That(Value(merged, "TINFANTRY", "Mobile", "Speed"), Is.EqualTo("45"));
			Assert.That(Value(merged, "TINFANTRY", "Mobile", "TurnSpeed"), Is.EqualTo("8"));
			Assert.That(Value(merged, "TINFANTRY", "Valued", "Cost"), Is.EqualTo("5"));
			Assert.That(Find(merged, "TINFANTRY").Nodes.Select(n => n.Key), Does.Not.Contain("Inherits"));
		}

		[Test]
		public void ImportedWeaponFieldsOverrideAndTheWarheadKeepsItsType()
		{
			var merged = MergeImportedOver(HandWritten);

			Assert.That(Value(merged, "TGUN", "ReloadDelay"), Is.EqualTo("17"));
			Assert.That(Value(merged, "TGUN", "Range"), Is.EqualTo("2c0"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam"), Is.EqualTo("SpreadDamage"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam", "Damage"), Is.EqualTo("27"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam", "Spread"), Is.EqualTo("128"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam", "Versus", "Heavy"), Is.EqualTo("20"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam", "Versus", "Flak"), Is.EqualTo("85"));
			Assert.That(Value(merged, "TGUN", "Warhead@1Dam", "Versus", "Wood"), Is.EqualTo("30"));
		}

		// D-018: a repeated trait block in the hand-written rules is refused once the import
		// overrides that actor, which is why tests/tools/test_rules_yaml_keys.py forbids them.
		[Test]
		public void ARepeatedHandWrittenKeyIsRefusedUnderAnOverride()
		{
			const string Repeated = "TINFANTRY:\n\tHealth:\n\t\tHP: 1\n\tHealth:\n\t\tHP: 2\n";

			Assert.DoesNotThrow(() => MiniYaml.Merge(new[] { MiniYaml.FromString(Repeated, "hand-written.yaml") }));
			var error = Assert.Throws<ArgumentException>(() => MergeImportedOver(Repeated));
			Assert.That(error.Message, Does.Contain("duplicate values found for the following keys: Health"));
		}
	}
}
