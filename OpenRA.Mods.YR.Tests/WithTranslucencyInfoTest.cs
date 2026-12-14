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
using OpenRA.Mods.YR.Traits.Render;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch an Alpha that no opacity can be: below 0, invisible, or above 1, as usual.
	[TestFixture]
	public class WithTranslucencyInfoTest
	{
		static void Check(params (string Key, string Value)[] fields)
		{
			var info = TraitYaml.Load<WithTranslucencyInfo>(fields);
			info.RulesetLoaded(null, new ActorInfo("translucent", info));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[TestCase("0")]
		[TestCase("0.25")]
		[TestCase("1")]
		public void AnAlphaFromZeroToOneIsAccepted(string alpha)
		{
			Assert.DoesNotThrow(() => Check(("Alpha", alpha)));
		}

		[TestCase("-1")]
		[TestCase("-0.01")]
		[TestCase("1.01")]
		[TestCase("2")]
		public void AnAlphaOutsideZeroToOneIsRefused(string alpha)
		{
			var error = Assert.Throws<YamlException>(() => Check(("Alpha", alpha)));
			Assert.That(error.Message, Does.StartWith("translucent: Alpha"));
		}
	}
}
