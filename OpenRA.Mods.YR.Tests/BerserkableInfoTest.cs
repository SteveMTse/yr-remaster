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
	// The rules catch intervals that the engine's random numbers would refuse in the middle of a game.
	[TestFixture]
	public class BerserkableInfoTest
	{
		static void Check(string least, string most)
		{
			var info = TraitYaml.Load<BerserkableInfo>(("MinimumScanTimeInterval", least), ("MaximumScanTimeInterval", most));
			info.RulesetLoaded(null, new ActorInfo("grunt", info));
		}

		[TestCase("3", "8")]
		[TestCase("5", "5")]
		public void IntervalsInOrderAreAccepted(string least, string most)
		{
			Assert.DoesNotThrow(() => Check(least, most));
		}

		[Test]
		public void AMaximumBelowTheMinimumIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check("9", "8"));
			Assert.That(error.Message, Does.Contain("grunt").And.Contain("MaximumScanTimeInterval").And.Contain("was 8"));
		}
	}
}
