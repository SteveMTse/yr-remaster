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
using System.Linq;
using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A mutation makes a soldier that must stand beside others where its victim stood (D-091): the rules are refused as
	// they load when the actor it makes couldn't, or when the search for a place has no sense.
	[TestFixture]
	public class MutatesOnDeathInfoTest
	{
		static readonly LocomotorInfo Foot = Locomotor("foot", sharesCell: true);
		static readonly LocomotorInfo Wheeled = Locomotor("wheeled", sharesCell: false);

		static LocomotorInfo Locomotor(string name, bool sharesCell)
		{
			return TraitYaml.Load<LocomotorInfo>(("Name", name), ("SharesCell", sharesCell.ToString()), ("TerrainSpeeds", ""));
		}

		// A mobile actor "brute" on the locomotor named.
		static ActorInfo Brute(string locomotor)
		{
			return new ActorInfo("brute", TraitYaml.Load<MobileInfo>(("Locomotor", locomotor)));
		}

		static MutatesOnDeathInfo Load(params (string Key, string Value)[] fields)
		{
			var required = new[] { ("Actor", "brute"), ("DeathTypes", "MutationDeath"), ("Image", "mutation") };
			return TraitYaml.Load<MutatesOnDeathInfo>(required.Where(r => fields.All(f => f.Key != r.Item1)).Concat(fields).ToArray());
		}

		// Loads the trait of the actor "conscript" with rules that hold the actor given, if any, and a world with the
		// locomotors given.
		static void Check(MutatesOnDeathInfo info, ActorInfo actor, params LocomotorInfo[] locomotors)
		{
			var actors = new Dictionary<string, ActorInfo> { ["world"] = new ActorInfo("world", locomotors) };
			if (actor != null)
				actors.Add(actor.Name, actor);

			var rules = new Ruleset(actors, new Dictionary<string, WeaponInfo>(), null, null, null, null, null);
			info.RulesetLoaded(rules, new ActorInfo("conscript", info));
		}

		[Test]
		public void AMobileActorThatSharesCellsIsAccepted()
		{
			var info = Load();
			Check(info, Brute("foot"), Foot);
			Assert.That(info.ActorLocomotor, Is.SameAs(Foot));
		}

		[Test]
		public void TheLocomotorIsTheOneTheActorNames()
		{
			var info = Load();
			Check(info, Brute("foot"), Wheeled, Foot);
			Assert.That(info.ActorLocomotor, Is.SameAs(Foot));
		}

		[Test]
		public void TheActorIsFoundWhateverTheCaseOfItsName()
		{
			Assert.DoesNotThrow(() => Check(Load(("Actor", "BRUTE")), Brute("foot"), Foot));
		}

		[Test]
		public void AnActorTheRulesLackIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load(), null, Foot));
			Assert.That(error.Message, Is.EqualTo("conscript: MutatesOnDeath's Actor 'brute' is no actor of the rules."));
		}

		[Test]
		public void AnActorThatIsntMobileIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load(), new ActorInfo("brute"), Foot));
			Assert.That(error.Message, Is.EqualTo("conscript: MutatesOnDeath's Actor 'brute' isn't mobile."));
		}

		[Test]
		public void AnActorOnALocomotorTheWorldLacksIsRefused()
		{
			// The engine refuses such an actor as it loads the actor's Mobile, so the check is met when the rules load the
			// actor that mutates first, as they may.
			var actors = new Dictionary<string, ActorInfo>
			{
				["world"] = new ActorInfo("world", Wheeled),
				["conscript"] = new ActorInfo("conscript", Load()),
				["brute"] = Brute("foot")
			};
			var error = Assert.Throws<YamlException>(() => new Ruleset(actors, new Dictionary<string, WeaponInfo>(), null, null, null, null, null));
			Assert.That(error.Message, Is.EqualTo("Actor type conscript: conscript: MutatesOnDeath's Actor 'brute' has no locomotor 'foot'."));
		}

		[Test]
		public void AnActorThatDoesntShareCellsIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load(), Brute("wheeled"), Foot, Wheeled));
			Assert.That(error.Message, Is.EqualTo("conscript: MutatesOnDeath's Actor 'brute' doesn't share cells."));
		}

		[TestCase("0")]
		[TestCase("2")]
		public void ASearchRangeOfNoneOrMoreIsAccepted(string searchRange)
		{
			Assert.DoesNotThrow(() => Check(Load(("SearchRange", searchRange)), Brute("foot"), Foot));
		}

		[Test]
		public void ANegativeSearchRangeIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load(("SearchRange", "-1")), Brute("foot"), Foot));
			Assert.That(error.Message, Is.EqualTo("conscript: MutatesOnDeath's SearchRange is less than none."));
		}

		[Test]
		public void TheActorIsCheckedBeforeTheSearchRange()
		{
			var error = Assert.Throws<YamlException>(() => Check(Load(("SearchRange", "-1")), null, Foot));
			Assert.That(error.Message, Does.Contain("is no actor of the rules"));
		}

		[Test]
		public void TheActorTheDeathTypesAndTheImageAreRequired()
		{
			var error = Assert.Throws<FieldLoader.MissingFieldsException>(() => TraitYaml.Load<MutatesOnDeathInfo>());
			Assert.That(error.Missing, Is.EquivalentTo(new[] { "Actor", "DeathTypes", "Image" }));
		}
	}
}
