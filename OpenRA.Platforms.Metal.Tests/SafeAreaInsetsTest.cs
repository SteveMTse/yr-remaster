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
	public class SafeAreaInsetsTest
	{
		// An iPhone in landscape, whose island and corners cut both sides and whose home indicator cuts the bottom.
		static readonly SafeAreaInsets Phone = new(0, 62, 21, 62);
		static readonly Size PhoneWindow = new(874, 402);

		[Test]
		public void InsetsAreRoundedUpToWholePoints()
		{
			var insets = new SafeAreaInsets(0.2f, 61.5f, 20.01f, 62);
			Assert.That((insets.Top, insets.Left, insets.Bottom, insets.Right), Is.EqualTo((1, 62, 21, 62)));
		}

		[Test]
		public void NegativeInsetsAndOnesThatAreNoNumberAreNone()
		{
			Assert.That(new SafeAreaInsets(-3, float.NaN, -0.5f, 0), Is.EqualTo(default(SafeAreaInsets)));
		}

		[Test]
		public void AnyInsetMakesThemSome()
		{
			Assert.That(new SafeAreaInsets(0, 0, 1, 0), Is.Not.EqualTo(default(SafeAreaInsets)));
			Assert.That(new SafeAreaInsets(0, 0, 0, 0.1f), Is.Not.EqualTo(default(SafeAreaInsets)));
		}

		[Test]
		public void TheSafeAreaInPointsLosesEveryInsetAndStandsAtTheirCorner()
		{
			Assert.That(Phone.Of(PhoneWindow, 1), Is.EqualTo(new Rectangle(62, 0, 750, 381)));
		}

		[Test]
		public void TheSafeAreaInPixelsLosesTheInsetsInPixels()
		{
			Assert.That(Phone.Of(new Size(2622, 1206), 3), Is.EqualTo(new Rectangle(186, 0, 2250, 1143)));
		}

		[Test]
		public void AtAUIScaleTheInsetsAreRoundedInTheScalesUnits()
		{
			// At a UI scale of 1.25 there are 0.8 units to a point: 62 points are 49.6 units, 21 are 16.8.
			Assert.That(Phone.Of(new Size(699, 321), 0.8f), Is.EqualTo(new Rectangle(50, 0, 599, 304)));
		}

		[Test]
		public void TheSafeAreaIsNeverLessThanOneUnit()
		{
			var insets = new SafeAreaInsets(300, 500, 300, 500);
			Assert.That(insets.Of(PhoneWindow, 1), Is.EqualTo(new Rectangle(500, 300, 1, 1)));
		}

		[Test]
		public void TheSafeAreaNeverLeavesTheWindow()
		{
			var insets = new SafeAreaInsets(900, 1000, 0, 0);
			Assert.That(insets.Of(PhoneWindow, 1), Is.EqualTo(new Rectangle(873, 401, 1, 1)));
			Assert.That(insets.Of(new Size(0, 0), 1), Is.EqualTo(new Rectangle(0, 0, 1, 1)));
		}

		[Test]
		public void NoInsetsLeaveTheWindowWhole()
		{
			Assert.That(default(SafeAreaInsets).Of(PhoneWindow, 1), Is.EqualTo(new Rectangle(0, 0, 874, 402)));
			var scaled = new Size(699, 321);
			Assert.That(default(SafeAreaInsets).Of(scaled, 0.8f), Is.EqualTo(new Rectangle(0, 0, 699, 321)));
		}

		[Test]
		public void InsetsAreEqualByEveryEdge()
		{
			Assert.That(new SafeAreaInsets(0, 62, 21, 62) == Phone, Is.True);
			Assert.That(new SafeAreaInsets(0, 62, 21, 61) != Phone, Is.True);
			Assert.That(new SafeAreaInsets(1, 62, 21, 62).Equals(Phone), Is.False);
			Assert.That(new SafeAreaInsets(0, 62, 21, 62).GetHashCode(), Is.EqualTo(Phone.GetHashCode()));
		}
	}
}
