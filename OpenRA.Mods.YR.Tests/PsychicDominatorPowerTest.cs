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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Tests
{
	[TestFixture]
	public class PsychicDominatorPowerTest
	{
		[TestCase(10, 50, ExpectedResult = 5)]
		[TestCase(100, 25, ExpectedResult = 25)]
		[TestCase(10, 33, ExpectedResult = 4)]
		[TestCase(7, 50, ExpectedResult = 4)]
		[TestCase(3, 1, ExpectedResult = 1)]
		[TestCase(100, 100, ExpectedResult = 100)]
		[TestCase(int.MaxValue, 100, ExpectedResult = int.MaxValue)]
		[TestCase(int.MaxValue, 50, ExpectedResult = int.MaxValue / 2 + 1)]
		public int TheBlastFiresOnTheFirstTickByWhichItsShareHasPlayed(int effectLength, int firePercentage)
		{
			return PsychicDominatorPower.FireTick(effectLength, firePercentage);
		}

		[TestCase(100, 0)]
		[TestCase(0, 50)]
		[TestCase(0, 0)]
		public void WithNoShareOrNoLengthTheBlastFiresOnTheFirstTick(int effectLength, int firePercentage)
		{
			Assert.That(PsychicDominatorPower.FireTick(effectLength, firePercentage), Is.EqualTo(1));
		}

		[TestCase(-1, 50, "effectLength")]
		[TestCase(100, -1, "firePercentage")]
		[TestCase(100, 101, "firePercentage")]
		public void ALengthBelowNoneOrAShareOutsideAHundredPercentIsRejected(int effectLength, int firePercentage, string parameter)
		{
			var error = Assert.Throws<ArgumentOutOfRangeException>(() => PsychicDominatorPower.FireTick(effectLength, firePercentage));
			Assert.That(error.ParamName, Is.EqualTo(parameter));
		}
	}
}
