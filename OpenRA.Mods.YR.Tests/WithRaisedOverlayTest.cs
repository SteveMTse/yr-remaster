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
	[TestFixture]
	public class WithRaisedOverlayTest
	{
		[TestCase(true, 0, ExpectedResult = 1, TestName = "Rises from the bottom")]
		[TestCase(true, 3, ExpectedResult = 1, TestName = "Rises on from where it turned round")]
		[TestCase(true, 9, ExpectedResult = 0, TestName = "Stays at the top")]
		[TestCase(false, 9, ExpectedResult = -1, TestName = "Sinks from the top")]
		[TestCase(false, 3, ExpectedResult = -1, TestName = "Sinks on from where it turned round")]
		[TestCase(false, 0, ExpectedResult = 0, TestName = "Stays at the bottom")]
		public int StepsBetweenItsEnds(bool isRaised, int frame)
		{
			return WithRaisedOverlay.NextStep(isRaised, frame, 10);
		}

		[TestCase(true)]
		[TestCase(false)]
		public void AnOverlayOfOneFrameNeverMoves(bool isRaised)
		{
			Assert.That(WithRaisedOverlay.NextStep(isRaised, 0, 1), Is.Zero);
		}
	}
}
