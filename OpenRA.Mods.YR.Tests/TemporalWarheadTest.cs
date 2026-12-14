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

using NUnit.Framework;
using OpenRA.GameRules;
using OpenRA.Mods.YR.Warheads;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a beam that would add nothing towards erasing its target, or whose hits would hold it for no
	// time.
	[TestFixture]
	public class TemporalWarheadTest
	{
		static void Check(string erasePerTick, string reloadDelay)
		{
			var warhead = TraitYaml.Load<TemporalWarhead>(("ErasePerTick", erasePerTick));
			var weapon = TraitYaml.Load<WeaponInfo>(("ReloadDelay", reloadDelay));
			((IRulesetLoaded<WeaponInfo>)warhead).RulesetLoaded(null, weapon);
		}

		static void AssertRefused(TestDelegate check, string named)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("TemporalWarhead").And.Contain(named));
		}

		[TestCase("1", "1")]
		[TestCase("5", "20")]
		public void ARateAndADelayOfAtLeastOneAreAccepted(string erasePerTick, string reloadDelay)
		{
			Assert.DoesNotThrow(() => Check(erasePerTick, reloadDelay));
		}

		[TestCase("0")]
		[TestCase("-3")]
		public void ARateBelowOneIsRefused(string erasePerTick)
		{
			AssertRefused(() => Check(erasePerTick, "20"), "ErasePerTick");
		}

		[TestCase("0")]
		[TestCase("-1")]
		public void AReloadDelayBelowOneIsRefused(string reloadDelay)
		{
			AssertRefused(() => Check("5", reloadDelay), "ReloadDelay");
		}

		[Test]
		public void AWarheadWithoutARateIsRefused()
		{
			Assert.Catch<YamlException>(() => TraitYaml.Load<TemporalWarhead>());
		}
	}
}
