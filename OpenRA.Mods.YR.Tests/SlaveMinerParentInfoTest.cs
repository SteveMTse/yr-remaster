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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A miner whose slaves can't gather, or whose search makes no sense, fails at load instead of in a game.
	[TestFixture]
	public class SlaveMinerParentInfoTest
	{
		// A slave that a miner accepts: the slave child, harvester and mobile traits, with the harvester's resources and
		// search.
		static ActorInfo Slave(string name, string resources = "Ore, Gems", string radius = "9")
		{
			return new ActorInfo(name,
				TraitYaml.Load<SlaveChildInfo>(("EnslavedCondition", "enslaved")),
				Harvester(resources, radius),
				Stores(resources),
				Mobile());
		}

		static MobileInfo Mobile()
		{
			return TraitYaml.Load<MobileInfo>(("Locomotor", "foot"));
		}

		static HarvesterInfo Harvester(string resources = "Ore, Gems", string radius = "9")
		{
			return TraitYaml.Load<HarvesterInfo>(("Resources", resources), ("SearchFromProcRadius", radius));
		}

		// The rules refuse a harvester that gathers what its actor can't store.
		static StoresResourcesInfo Stores(string resources = "Ore, Gems")
		{
			return TraitYaml.Load<StoresResourcesInfo>(("Capacity", "20"), ("Resources", resources));
		}

		static SlaveDockInfo Dock()
		{
			return TraitYaml.Load<SlaveDockInfo>(("Type", "SlaveUnload"));
		}

		// Rules that hold the given slaves, or one slave named "slave" when none are given, and the world whose locomotor
		// their Mobile names.
		static Ruleset Rules(params ActorInfo[] slaves)
		{
			if (slaves.Length == 0)
				slaves = new[] { Slave("slave") };

			var actors = new Dictionary<string, ActorInfo>
			{
				["world"] = new ActorInfo("world", TraitYaml.Load<LocomotorInfo>(("Name", "foot"), ("TerrainSpeeds", "")))
			};
			foreach (var slave in slaves)
				actors[slave.Name] = slave;

			return new Ruleset(actors, new Dictionary<string, WeaponInfo>(), null, null, null, null, null);
		}

		// Runs the check on a miner with a dock and the given slaves, and returns the miner's info.
		static SlaveMinerParentInfo Check((string Key, string Value)[] minerFields, params ActorInfo[] slaves)
		{
			var miner = TraitYaml.Load<SlaveMinerParentInfo>(minerFields);
			miner.RulesetLoaded(Rules(slaves), new ActorInfo("miner", miner, Dock()));
			return miner;
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("miner").And.Contain(named));
		}

		static TransformsInfo Transforms(string into)
		{
			return TraitYaml.Load<TransformsInfo>(("IntoActor", into));
		}

		// Runs the check on a miner with a dock and the given traits, in the rules of one slave named "slave" that also
		// hold a slave miner named "deployed" and an actor named "plain" with no traits, for it to transform into.
		static void CheckForms((string Key, string Value)[] minerFields, params TraitInfo[] traits)
		{
			var miner = TraitYaml.Load<SlaveMinerParentInfo>(minerFields);
			var actors = Rules().Actors.ToDictionary(actor => actor.Key, actor => actor.Value);
			actors["deployed"] = new ActorInfo("deployed", TraitYaml.Load<SlaveMinerParentInfo>(("Actors", "slave")), Dock());
			actors["plain"] = new ActorInfo("plain");

			var rules = new Ruleset(actors, new Dictionary<string, WeaponInfo>(), null, null, null, null, null);
			miner.RulesetLoaded(rules, new ActorInfo("miner", traits.Append(miner).Append(Dock()).ToArray()));
		}

		[Test]
		public void AValidMinerIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("Actors", "slave") }));
		}

		[Test]
		public void ASlaveNamedInCapitalsIsFound()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("Actors", "Slave") }));
		}

		[Test]
		public void TheSlaveGivesTheMinerItsResourcesScanAndLocomotor()
		{
			var miner = Check(new[] { ("Actors", "slave") });
			Assert.Multiple(() =>
			{
				Assert.That(miner.SlaveResources, Is.EqualTo(new[] { "Ore", "Gems" }));
				Assert.That(miner.SlaveScan, Is.EqualTo(9));
				Assert.That(miner.SlaveLocomotor, Is.EqualTo("foot"));
			});
		}

		[Test]
		public void PlacesOfOneKindOfSlaveAreAccepted()
		{
			Assert.DoesNotThrow(() => Check(new[] { ("Actors", "slave, Slave, slave") }));
		}

		[Test]
		public void PlacesOfTwoKindsOfSlaveAreRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "slave, other") }, Slave("slave"), Slave("other", "Gems", "3")),
				"same kind of slave");
		}

		[Test]
		public void AMinerAndItsDockCanBeBuiltTogether()
		{
			var miner = new ActorInfo("miner", TraitYaml.Load<SlaveMinerParentInfo>(("Actors", "slave")), Dock());
			Assert.DoesNotThrow(() => miner.TraitsInConstructOrder().ToList());
		}

		[Test]
		public void AMinerWithoutADockIsRefused()
		{
			var miner = TraitYaml.Load<SlaveMinerParentInfo>(("Actors", "slave"));
			AssertRefused(() => miner.RulesetLoaded(Rules(), new ActorInfo("miner", miner)), "SlaveDock");
		}

		[Test]
		public void AMinerWithoutSlavesIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "") }), "Actors");
		}

		[Test]
		public void AnUnknownSlaveIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "drone") }), "drone");
		}

		[Test]
		public void ASlaveWithoutTheSlaveChildTraitIsRefused()
		{
			var slave = new ActorInfo("slave", Harvester(), Stores(), Mobile());
			AssertRefused(() => Check(new[] { ("Actors", "slave") }, slave), "SlaveChild");
		}

		[Test]
		public void ASlaveWithoutTheHarvesterTraitIsRefused()
		{
			var slave = new ActorInfo("slave", TraitYaml.Load<SlaveChildInfo>(("EnslavedCondition", "enslaved")), Mobile());
			AssertRefused(() => Check(new[] { ("Actors", "slave") }, slave), "Harvester");
		}

		[Test]
		public void ASlaveWithoutTheMobileTraitIsRefused()
		{
			var slave = new ActorInfo("slave", TraitYaml.Load<SlaveChildInfo>(("EnslavedCondition", "enslaved")), Harvester(), Stores());
			AssertRefused(() => Check(new[] { ("Actors", "slave") }, slave), "Mobile");
		}

		[TestCase("ReloadDelay", "-1")]
		[TestCase("LongScan", "-1")]
		[TestCase("ShortScan", "-1")]
		[TestCase("ScanCorrection", "-1")]
		[TestCase("KickDelay", "-1")]
		[TestCase("DockRange", "-1c0")]
		public void ANegativeFieldIsRefused(string field, string value)
		{
			AssertRefused(() => Check(new[] { ("Actors", "slave"), (field, value) }), field);
		}

		[Test]
		public void EveryFieldAtZeroIsAccepted()
		{
			Assert.DoesNotThrow(() => Check(new[]
			{
				("Actors", "slave"),
				("ReloadDelay", "0"),
				("LongScan", "0"),
				("ShortScan", "0"),
				("ScanCorrection", "0"),
				("KickDelay", "0"),
				("DockRange", "0c0")
			}));
		}

		[Test]
		public void AnInitialActorCountAboveTheNumberOfSlavesIsRefused()
		{
			AssertRefused(() => Check(new[] { ("Actors", "slave"), ("InitialActorCount", "2") }), "InitialActorCount");
		}

		[Test]
		public void AMinerThatTransformsIntoAnotherSlaveMinerIsAccepted()
		{
			Assert.DoesNotThrow(() => CheckForms(new[] { ("Actors", "slave") }, Transforms("deployed")));
		}

		// The slaves go over to the actor the miner transforms into, which needs places of its own for them.
		[TestCase("plain")]
		[TestCase("nothing")]
		public void AMinerThatTransformsIntoAnythingButASlaveMinerIsRefused(string into)
		{
			AssertRefused(() => CheckForms(new[] { ("Actors", "slave") }, Transforms(into)), into);
		}

		// A seek deploys or undeploys the miner, which only Transforms does.
		[Test]
		public void AMinerThatSeeksOreWithoutTransformsIsRefused()
		{
			AssertRefused(() => CheckForms(new[] { ("Actors", "slave"), ("KickDelay", "7") }), "Transforms");
		}

		// Only the form that carries its slaves drives to the ore; the other undeploys into it to seek.
		[TestCase("false", false, true)]
		[TestCase("true", false, false)]
		[TestCase("true", true, true)]
		public void AMinerThatCarriesItsSlavesAndSeeksOreNeedsMobile(string carriesSlaves, bool mobile, bool accepted)
		{
			var traits = new List<TraitInfo> { Transforms("deployed") };
			if (mobile)
				traits.Add(Mobile());

			var fields = new[] { ("Actors", "slave"), ("KickDelay", "7"), ("CarriesSlaves", carriesSlaves) };
			void Load() => CheckForms(fields, traits.ToArray());

			if (accepted)
				Assert.DoesNotThrow(Load);
			else
				AssertRefused(Load, "Mobile");
		}

		// A miner that never seeks ore never deploys, undeploys or drives by itself.
		[Test]
		public void AMinerThatDoesntSeekOreNeedsNeitherTransformsNorMobile()
		{
			Assert.DoesNotThrow(() => CheckForms(new[] { ("Actors", "slave"), ("CarriesSlaves", "true") }));
		}
	}
}
