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
			var insets = new SafeAreaInsets(-3, float.NaN, -0.5f, 0);
			Assert.That(insets.IsNone, Is.True);
			Assert.That(insets, Is.EqualTo(default(SafeAreaInsets)));
		}

		[Test]
		public void AnyInsetMakesThemSome()
		{
			Assert.That(new SafeAreaInsets(0, 0, 1, 0).IsNone, Is.False);
			Assert.That(new SafeAreaInsets(0, 0, 0, 0.1f).IsNone, Is.False);
		}

		[Test]
		public void TheSafeAreaInPointsLosesEveryInset()
		{
			Assert.That(Phone.Inside(PhoneWindow, 1), Is.EqualTo(new Size(750, 381)));
		}

		[Test]
		public void TheSafeAreaInPixelsLosesTheInsetsInPixels()
		{
			Assert.That(Phone.Inside(new Size(2622, 1206), 3), Is.EqualTo(new Size(2250, 1143)));
		}

		[Test]
		public void AtAUIScaleTheInsetsAreRoundedInTheScalesUnits()
		{
			// At a UI scale of 1.25 there are 0.8 units to a point: 62 points are 49.6 units, 21 are 16.8.
			Assert.That(Phone.Inside(new Size(699, 321), 0.8f), Is.EqualTo(new Size(599, 304)));
		}

		[Test]
		public void TheSafeAreaIsNeverLessThanOneUnit()
		{
			var insets = new SafeAreaInsets(300, 500, 300, 500);
			Assert.That(insets.Inside(PhoneWindow, 1), Is.EqualTo(new Size(1, 1)));
		}

		[Test]
		public void NoInsetsLeaveTheWindowWhole()
		{
			Assert.That(default(SafeAreaInsets).Inside(PhoneWindow, 1), Is.EqualTo(PhoneWindow));
			Assert.That(default(SafeAreaInsets).InUnits(3), Is.EqualTo((0, 0, 0, 0)));
		}

		[Test]
		public void TheInsetsInUnitsAreWhatTheSafeAreaLoses()
		{
			var window = new Size(2622, 1206);
			var (left, top, right, bottom) = Phone.InUnits(3);
			var inside = Phone.Inside(window, 3);
			Assert.That((left, top, right, bottom), Is.EqualTo((186, 0, 186, 63)));
			Assert.That((window.Width - left - right, window.Height - top - bottom),
				Is.EqualTo((inside.Width, inside.Height)));
		}

		[Test]
		public void APointOfTheWindowIsCountedFromTheSafeAreasCorner()
		{
			var inside = Phone.Inside(PhoneWindow, 1);
			Assert.That(Phone.FromWindow(new float2(100.5f, 200), 1, inside), Is.EqualTo(new float2(38.5f, 200)));
			Assert.That(Phone.FromWindow(new int2(100, 200), 1, inside), Is.EqualTo(new int2(38, 200)));
		}

		[Test]
		public void APointOnABlackBandIsKeptAtTheSafeAreasEdge()
		{
			var inside = Phone.Inside(PhoneWindow, 1);
			Assert.That(Phone.FromWindow(new float2(10, 50), 1, inside), Is.EqualTo(new float2(0, 50)));
			Assert.That(Phone.FromWindow(new float2(860, 50), 1, inside), Is.EqualTo(new float2(749, 50)));
			Assert.That(Phone.FromWindow(new float2(400, 395), 1, inside), Is.EqualTo(new float2(338, 380)));
			Assert.That(Phone.FromWindow(new int2(-5, -5), 1, inside), Is.EqualTo(new int2(0, 0)));
			Assert.That(Phone.FromWindow(new int2(873, 401), 1, inside), Is.EqualTo(new int2(749, 380)));
		}

		[Test]
		public void APointIsMovedByTheInsetsInTheUIsUnits()
		{
			// At 0.8 units to a point the left inset is 50 units.
			var inside = Phone.Inside(new Size(699, 321), 0.8f);
			Assert.That(Phone.FromWindow(new float2(150, 20), 0.8f, inside), Is.EqualTo(new float2(100, 20)));
		}

		[Test]
		public void APointOfTheSafeAreaGoesBackToTheWindowsPoints()
		{
			Assert.That(Phone.ToWindowPoints(new float2(38.5f, 200), 1), Is.EqualTo(new float2(100.5f, 200)));
			Assert.That(Phone.ToWindowPoints(new float2(80, 40), 0.8f), Is.EqualTo(new float2(162, 50)));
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
