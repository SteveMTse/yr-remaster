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
using NUnit.Framework;
using OpenRA.Mods.YR.Effects;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class PsychicDominatorEffectTest
	{
		[TestCase(12, 40, ExpectedResult = 12)]
		[TestCase(40, 1, ExpectedResult = 1)]
		[TestCase(5, 80, ExpectedResult = 10)]
		public int AnAnimationThatEndsWithAWorldTickTakesThatMany(int sequenceLength, int sequenceTick)
		{
			return PsychicDominatorEffect.PlayTicks(sequenceLength, sequenceTick);
		}

		[TestCase(41, 1, ExpectedResult = 2)]
		[TestCase(1, 1, ExpectedResult = 1)]
		[TestCase(3, 50, ExpectedResult = 4)]
		public int AnAnimationThatEndsPartWayThroughAWorldTickTakesThatTickToo(int sequenceLength, int sequenceTick)
		{
			return PsychicDominatorEffect.PlayTicks(sequenceLength, sequenceTick);
		}

		[TestCase(0, 10)]
		[TestCase(10, 0)]
		public void AnAnimationOfNoFramesOrOfFramesOfNoLengthTakesNoTicks(int sequenceLength, int sequenceTick)
		{
			Assert.That(PsychicDominatorEffect.PlayTicks(sequenceLength, sequenceTick), Is.Zero);
		}

		[Test]
		public void AProductPastTheLargestIntIsComputedWhole()
		{
			Assert.That(PsychicDominatorEffect.PlayTicks(2000000000, 2), Is.EqualTo(100000000));
		}

		[TestCase(-1, 10, "sequenceLength")]
		[TestCase(10, -1, "sequenceTick")]
		public void ANegativeLengthOrTickIsRejected(int sequenceLength, int sequenceTick, string parameter)
		{
			var error = Assert.Throws<ArgumentOutOfRangeException>(() => PsychicDominatorEffect.PlayTicks(sequenceLength, sequenceTick));
			Assert.That(error.ParamName, Is.EqualTo(parameter));
		}
	}
}
