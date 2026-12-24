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

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class VanishedFingersTest
	{
		TouchGestureSettings settings;
		RecordedInput input;
		TouchGestures gestures;

		[SetUp]
		public void SetUp()
		{
			settings = new TouchGestureSettings();
			input = new();
			gestures = new TouchGestures(settings);
		}

		void CloseFingersDown()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerDown(2, new float2(140, 200), 20, input);
		}

		void WideFingersDown()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerDown(2, new float2(300, 200), 20, input);
		}

		[Test]
		public void AFirstFingerThatVanishesGivesNoTapAndNoHold()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.Empty);
			gestures.Tick(600, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 700, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AVanishedDragLetsGoOfTheLeftButtonWhereItWas()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerMoved(1, new float2(130, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"move left 130,200 by 30,0"
			}));
			gestures.FingerMoved(1, new float2(140, 200), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move left 140,200 by 10,0"
			}));
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 140,200 x1"
			}));
			gestures.FingerMoved(1, new float2(150, 200), 70, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(150, 200), 80, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AVanishedHoldGivesNothingMore()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.Tick(500, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"key down MENU x1",
				"key up MENU x1"
			}));
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 600, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AFingerThatVanishesMidTwoFingerDragLetsGoOfTheRightButton()
		{
			WideFingersDown();
			gestures.FingerMoved(1, new float2(115, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerMoved(2, new float2(315, 200), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 200,200 by 0,0",
				"down right 200,200 x1",
				"move right 215,200 by 15,0"
			}));
			gestures.KeepOnly(new HashSet<long> { 1 }, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up right 215,200 x1"
			}));
			gestures.FingerMoved(1, new float2(130, 200), 70, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(130, 200), 80, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AVanishedFingerSpoilsTheTwoFingerTap()
		{
			CloseFingersDown();
			gestures.KeepOnly(new HashSet<long> { 2 }, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(2, new float2(140, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void TheLastOfTwoFingersThatVanishesGivesNoTwoFingerTap()
		{
			CloseFingersDown();
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(2, new float2(140, 200), 150, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void APinchWhoseFingerVanishesStopsZooming()
		{
			CloseFingersDown();
			gestures.FingerMoved(2, new float2(146, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 3 at 123,200"
			}));
			gestures.KeepOnly(new HashSet<long> { 2 }, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerMoved(2, new float2(152, 200), 70, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void TheNextFingerAfterAVanishedGestureBeginsANewOne()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerMoved(1, new float2(130, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"move left 130,200 by 30,0"
			}));
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 130,200 x1"
			}));
			gestures.FingerDown(2, new float2(300, 300), 100, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(2, new float2(300, 300), 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 300,300 by 0,0",
				"down left 300,300 x1",
				"up left 300,300 x1"
			}));
		}

		[Test]
		public void ATapAfterAVanishedGestureCountsOne()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
			gestures.FingerDown(2, new float2(100, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerDown(3, new float2(100, 200), 150, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(3, new float2(100, 200), 200, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void AThirdFingerThatVanishesChangesNothing()
		{
			CloseFingersDown();
			gestures.FingerDown(3, new float2(300, 300), 30, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.KeepOnly(new HashSet<long> { 1, 2 }, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(2, new float2(140, 200), 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down right 120,200 x1",
				"up right 120,200 x1"
			}));
		}

		[Test]
		public void FingersStillOnTheScreenChangeNothing()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.KeepOnly(new HashSet<long> { 1, 7 }, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void AnyFingerDownFollowsTheFingers()
		{
			Assert.That(gestures.AnyFingerDown, Is.False);
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			Assert.That(gestures.AnyFingerDown, Is.True);
			gestures.KeepOnly(new HashSet<long>(), input);
			Assert.That(gestures.AnyFingerDown, Is.False);
		}
	}
}
