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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// These rules catch a vehicle that a beam would never lift, or that would never come down: one with no condition to
	// pause its Mobile on, a lift to no height, a climb of nothing, or a negative speed, distance or height.
	[TestFixture]
	public class TractableInfoTest
	{
		// Checks an actor named "tank" whose Tractable has the fields given, and the lifted condition "lifted" unless they
		// give one.
		static void Check(params (string Key, string Value)[] fields)
		{
			if (!fields.Any(f => f.Key == "LiftedCondition"))
				fields = fields.Prepend(("LiftedCondition", "lifted")).ToArray();

			var info = TraitYaml.Load<TractableInfo>(fields);
			var mobile = TraitYaml.Load<MobileInfo>(("Locomotor", "tracked"));
			info.RulesetLoaded(null, new ActorInfo("tank", mobile, info));
		}

		static void AssertRefused(string field, string value)
		{
			var error = Assert.Throws<YamlException>(() => Check((field, value)));
			Assert.That(error.Message, Does.Contain("tank").And.Contain(field));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[Test]
		public void TheLeastValuesAreAccepted()
		{
			Assert.DoesNotThrow(() => Check(("LiftHeight", "1"), ("ClimbSpeed", "1"), ("AirborneHeight", "1"),
				("CrashSpeed", "0"), ("DragSpeed", "0"), ("HangDistance", "0"), ("MaxTakeHeight", "0")));
		}

		[Test]
		public void AnAirborneHeightAboveTheLiftHeightIsAccepted()
		{
			// Such a vehicle stays a ground target while it is lifted.
			Assert.DoesNotThrow(() => Check(("AirborneHeight", "4c0"), ("LiftHeight", "2c0")));
		}

		[Test]
		public void AnEmptyLiftedConditionIsRefused()
		{
			AssertRefused("LiftedCondition", "");
		}

		[Test]
		public void ALiftedConditionIsRequired()
		{
			Assert.Catch<YamlException>(() => TraitYaml.Load<TractableInfo>());
		}

		[TestCase("LiftHeight", "0")]
		[TestCase("LiftHeight", "-1")]
		[TestCase("ClimbSpeed", "0")]
		[TestCase("AirborneHeight", "0")]
		public void ANumberBelowOneIsRefused(string field, string value)
		{
			AssertRefused(field, value);
		}

		[TestCase("CrashSpeed", "-1")]
		[TestCase("DragSpeed", "-1")]
		[TestCase("HangDistance", "-1")]
		[TestCase("MaxTakeHeight", "-1")]
		public void ANumberBelowZeroIsRefused(string field, string value)
		{
			AssertRefused(field, value);
		}
	}
}
