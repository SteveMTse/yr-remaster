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

using System.Linq;
using NUnit.Framework;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GrinderBotModuleInfoTest
	{
		static GrinderBotModuleInfo Load(params (string Key, string Value)[] fields)
		{
			var info = TraitYaml.Load<GrinderBotModuleInfo>(fields);
			info.RulesetLoaded(null, new ActorInfo("player", info));
			return info;
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Load());
		}

		[TestCase("ScanInterval", "1")]
		[TestCase("UnitsPerScan", "1")]
		public void ALimitValueIsAccepted(string key, string value)
		{
			Assert.DoesNotThrow(() => Load((key, value)));
		}

		[TestCase("ScanInterval", "0")]
		[TestCase("ScanInterval", "-1")]
		[TestCase("UnitsPerScan", "0")]
		public void AValueOutOfRangeIsRefusedByName(string key, string value)
		{
			var error = Assert.Throws<YamlException>(() => Load((key, value)));
			Assert.That(error.Message, Does.StartWith("player: " + key));
		}

		[Test]
		public void AModuleWithoutAConditionStartsEnabled()
		{
			var info = Load();
			Assert.That(info.EnabledByDefault, Is.True);
		}
	}

	[TestFixture]
	public class SlaveMinerBotModuleInfoTest
	{
		static SlaveMinerBotModuleInfo Load(string buildType, params (string Key, string Value)[] fields)
		{
			var allFields = new[] { ("MinerTypes", "smin, yarefn"), ("BuildType", buildType) };
			var merged = allFields.Concat(fields).ToArray();
			var info = TraitYaml.Load<SlaveMinerBotModuleInfo>(merged);
			info.RulesetLoaded(null, new ActorInfo("player", info));
			return info;
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Load("smin"));
		}

		[TestCase("Count", "0")]
		[TestCase("ScanInterval", "1")]
		public void ALimitValueIsAccepted(string key, string value)
		{
			Assert.DoesNotThrow(() => Load("smin", (key, value)));
		}

		[TestCase("Count", "-1")]
		[TestCase("ScanInterval", "0")]
		public void AValueOutOfRangeIsRefusedByName(string key, string value)
		{
			var error = Assert.Throws<YamlException>(() => Load("smin", (key, value)));
			Assert.That(error.Message, Does.StartWith("player: " + key));
		}

		[Test]
		public void BuildTypeNotInMinerTypesIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Load("harv"));
			Assert.That(error.Message, Does.StartWith("player: BuildType"));
		}

		[Test]
		public void AModuleWithoutAConditionStartsEnabled()
		{
			var info = Load("smin");
			Assert.That(info.EnabledByDefault, Is.True);
		}
	}
}
