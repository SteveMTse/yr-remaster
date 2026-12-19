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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class GrinderInfoTest
	{
		// The ruleset calls a trait by this interface as the rules load.
		static void Check(IRulesetLoaded<ActorInfo> info)
		{
			info.RulesetLoaded(null, new ActorInfo("grinder", (TraitInfo)info));
		}

		[TestCase("!closed", true)]
		[TestCase("closed", false)]
		public void ItsConditionSaysWhetherItStartsEnabled(string condition, bool enabled)
		{
			var info = TraitYaml.Load<GrinderInfo>(("RefundPercent", "50"), ("RequiresCondition", condition));
			Check(info);
			Assert.That(info.EnabledByDefault, Is.EqualTo(enabled));
		}

		[Test]
		public void AGrinderMayPayNothing()
		{
			Assert.DoesNotThrow(() => Check(TraitYaml.Load<GrinderInfo>(("RefundPercent", "0"))));
		}

		[Test]
		public void ARefundBelowNothingIsRefused()
		{
			var error = Assert.Throws<YamlException>(() => Check(TraitYaml.Load<GrinderInfo>(("RefundPercent", "-1"))));
			Assert.That(error.Message, Does.StartWith("grinder: RefundPercent").And.Contain("-1"));
		}
	}
}
