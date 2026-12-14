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
using NUnit.Framework;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	// A missile whose stages cannot advance, or whose launch pitch the arc cannot fly, is refused when the rules load
	// instead of failing in flight.
	[TestFixture]
	public class BallisticMissileInfoTest
	{
		static void Check(params (string Key, string Value)[] fields)
		{
			var nodes = new List<MiniYamlNode>();
			foreach (var (key, value) in fields)
				nodes.Add(new MiniYamlNode(key, value));

			var info = FieldLoader.Load<BallisticMissileInfo>(new MiniYaml("", nodes));
			info.RulesetLoaded(null, new ActorInfo("missile", info));
		}

		[Test]
		public void TheDefaultsAreAccepted()
		{
			Assert.DoesNotThrow(() => Check());
		}

		[TestCase("RestTicks", "0")]
		[TestCase("TiltTicks", "0")]
		[TestCase("LaunchPitch", "0")]
		[TestCase("LaunchPitch", "255")]
		[TestCase("Acceleration", "1")]
		[TestCase("Speed", "1")]
		public void ALimitValueIsAccepted(string key, string value)
		{
			Assert.DoesNotThrow(() => Check((key, value)));
		}

		[TestCase("RestTicks", "-1")]
		[TestCase("TiltTicks", "-1")]
		[TestCase("Acceleration", "0")]
		[TestCase("Acceleration", "-10")]
		[TestCase("Speed", "0")]
		[TestCase("LaunchPitch", "256")]
		[TestCase("LaunchPitch", "512")]
		public void AValueOutOfRangeIsRefusedByName(string key, string value)
		{
			var error = Assert.Throws<YamlException>(() => Check((key, value)));
			Assert.That(error.Message, Does.StartWith("missile: " + key));
		}
	}
}
