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
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class SdlWindowWrapperTest
	{
		static string InPoints(Rectangle field, Size effectiveWindowSize, Size nativeWindowSize)
		{
			var rect = SdlWindowWrapper.InPoints(field, effectiveWindowSize, nativeWindowSize);
			return $"{rect.x},{rect.y} {rect.w}x{rect.h}";
		}

		[Test]
		public void WithNoUiScaleAFieldKeepsItsBounds()
		{
			Assert.That(InPoints(new Rectangle(100, 500, 300, 25), new Size(1440, 900), new Size(1440, 900)),
				Is.EqualTo("100,500 300x25"));
		}

		[Test]
		public void ALargerUiPutsAFieldOnMorePointsThanUnits()
		{
			Assert.That(InPoints(new Rectangle(100, 500, 300, 25), new Size(1152, 720), new Size(1440, 900)),
				Is.EqualTo("125,625 375x31"));
		}

		[Test]
		public void AFieldOnWholePointsLandsOnThemAtAnyScale()
		{
			// At 175 % on a window 1470 points wide, a float's ratio of units to points put it at 48,97 and 55 high.
			Assert.That(InPoints(new Rectangle(28, 56, 300, 32), new Size(840, 546), new Size(1470, 956)),
				Is.EqualTo("49,98 525x56"));
		}

		[Test]
		public void PartsOfAPointAreDropped()
		{
			Assert.That(InPoints(new Rectangle(101, 501, 301, 25), new Size(2880, 1800), new Size(1440, 900)),
				Is.EqualTo("50,250 150x12"));
		}
	}
}
