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

using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;

namespace OpenRA.Mods.YR.Tests
{
	// The game menu's speed slider (D-417): the speeds as its steps, slowest first, and where a value or a pace stands.
	[TestFixture]
	public class GameSpeedStepsTest
	{
		static GameSpeed Speed(int timestep)
		{
			return FieldLoader.Load<GameSpeed>(new MiniYaml("", new[]
			{
				new MiniYamlNode("Name", "speed-" + timestep),
				new MiniYamlNode("Timestep", timestep.ToString(System.Globalization.CultureInfo.InvariantCulture)),
				new MiniYamlNode("OrderLatency", "1"),
			}));
		}

		static GameSpeedSteps Steps()
		{
			return new GameSpeedSteps(new Dictionary<string, GameSpeed>
			{
				{ "default", Speed(40) },
				{ "triple", Speed(13) },
				{ "slowest", Speed(80) },
				{ "fast", Speed(35) },
			});
		}

		[Test]
		public void TheSlowestComeFirst()
		{
			Assert.That(Steps().Steps.Select(s => s.Key), Is.EqualTo(new[] { "slowest", "default", "fast", "triple" }));
		}

		[Test]
		public void SpeedsOfOnePaceStandInTheOrderOfTheirNames()
		{
			var steps = new GameSpeedSteps(new Dictionary<string, GameSpeed> { { "b", Speed(40) }, { "a", Speed(40) } });
			Assert.That(steps.Steps.Select(s => s.Key), Is.EqualTo(new[] { "a", "b" }));
		}

		[Test]
		public void APaceStandsAtItsOwnStep()
		{
			Assert.That(Steps().StepOf(40), Is.EqualTo(1));
			Assert.That(Steps().StepOf(13), Is.EqualTo(3));
		}

		[Test]
		public void APaceBetweenStepsStandsAtTheNearest()
		{
			Assert.That(Steps().StepOf(60), Is.EqualTo(1), "60 is nearer 40 than 80 by none: the faster wins");
			Assert.That(Steps().StepOf(70), Is.EqualTo(0));
			Assert.That(Steps().StepOf(1), Is.EqualTo(3));
			Assert.That(Steps().StepOf(500), Is.EqualTo(0));
		}

		[Test]
		public void ASliderValueStandsAtTheNearestStepWithinThem()
		{
			Assert.That(Steps().StepAt(0.4f), Is.EqualTo(0));
			Assert.That(Steps().StepAt(1.5f), Is.EqualTo(2));
			Assert.That(Steps().StepAt(-3f), Is.EqualTo(0));
			Assert.That(Steps().StepAt(9f), Is.EqualTo(3));
		}

		[Test]
		public void NoSpeedsAreRefused()
		{
			Assert.Throws<ArgumentException>(() => new GameSpeedSteps(new Dictionary<string, GameSpeed>()));
		}
	}
}
