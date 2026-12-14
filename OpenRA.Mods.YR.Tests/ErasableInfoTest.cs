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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch an erasure factor that would erase at once, or one whose product with the actor's maximum
	// health, the sum that erases it, doesn't fit in an int.
	[TestFixture]
	public class ErasableInfoTest
	{
		// Checks an actor named "tank" with the maximum health given, and the erasure factor given or the default.
		static void Check(string hp, string erasureFactor = null)
		{
			var info = erasureFactor == null
				? TraitYaml.Load<ErasableInfo>(("FrozenCondition", "frozen"))
				: TraitYaml.Load<ErasableInfo>(("FrozenCondition", "frozen"), ("ErasureFactor", erasureFactor));

			var health = TraitYaml.Load<HealthInfo>(("HP", hp));
			((IRulesetLoaded<ActorInfo>)info).RulesetLoaded(null, new ActorInfo("tank", health, info));
		}

		static void AssertRefused(TestDelegate check)
		{
			var error = Assert.Throws<YamlException>(check);
			Assert.That(error.Message, Does.Contain("tank").And.Contain("ErasureFactor"));
		}

		[Test]
		public void TheDefaultFactorIsAccepted()
		{
			Assert.DoesNotThrow(() => Check("100"));
		}

		[TestCase("2147483647", "1")]
		[TestCase("1073741823", "2")]
		public void AFactorWhoseSumFitsInAnIntIsAccepted(string hp, string erasureFactor)
		{
			Assert.DoesNotThrow(() => Check(hp, erasureFactor));
		}

		[TestCase("0")]
		[TestCase("-1")]
		public void AFactorBelowOneIsRefused(string erasureFactor)
		{
			AssertRefused(() => Check("100", erasureFactor));
		}

		[TestCase("1073741824", "2")]
		[TestCase("214748365", "10")]
		public void AFactorWhoseSumDoesNotFitInAnIntIsRefused(string hp, string erasureFactor)
		{
			AssertRefused(() => Check(hp, erasureFactor));
		}
	}
}
