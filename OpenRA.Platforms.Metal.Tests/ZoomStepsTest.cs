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

namespace OpenRA.Platforms.Metal.Tests
{
	// The mouse-wheel steps that a touch screen's and a trackpad's pinches zoom by.
	[TestFixture]
	public class ZoomStepsTest
	{
		const float Step = 0.04f;

		[TestCase(0.0, 0)]
		[TestCase(0.03, 0)]
		[TestCase(0.05, 1)]
		[TestCase(0.13, 3)]
		[TestCase(-0.03, 0)]
		[TestCase(-0.05, -1)]
		[TestCase(-0.13, -3)]
		public void AZoomMakesItsWholeStepsTowardNone(double logScale, int steps)
		{
			Assert.That(ZoomSteps.Of(Math.Exp(logScale), Step), Is.EqualTo(steps));
		}
	}
}
