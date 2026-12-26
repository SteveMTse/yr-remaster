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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A rank's sound without the rank's condition would play once, as the unit is made, and never at a promotion.
	[TestFixture]
	public class RankSoundInfoTest
	{
		[Test]
		public void ASoundWithItsRankLoads()
		{
			var info = TraitYaml.Load<RankSoundInfo>(("Sounds", "promoted.wav"), ("RequiresCondition", "rank-veteran"));
			Assert.DoesNotThrow(() => info.RulesetLoaded(null, new ActorInfo("grunt", info)));
		}

		[Test]
		public void ASoundWithoutARankIsRefused()
		{
			var info = TraitYaml.Load<RankSoundInfo>(("Sounds", "promoted.wav"));
			var error = Assert.Throws<YamlException>(() => info.RulesetLoaded(null, new ActorInfo("grunt", info)));
			Assert.That(error.Message, Does.Contain("grunt").And.Contain("RequiresCondition"));
		}
	}
}
