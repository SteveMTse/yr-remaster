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

namespace OpenRA.Platforms.Metal.Tests
{
	[TestFixture]
	public class TouchGesturesTest
	{
		RecordedInput input;
		TouchGestures gestures;

		[SetUp]
		public void SetUp()
		{
			input = new RecordedInput();
			gestures = new TouchGestures(new TouchGestureSettings());
		}

		[Test]
		public void ATapClicksWhereTheFingerWentDown()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(105, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(105, 200), 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void MovingLessThanTheSlopIsStillATap()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(109, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(109, 200), 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void ASecondTapSoonAndNearIsADoubleTap()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));

			gestures.FingerDown(1, new float2(120, 200), 399, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(120, 200), 450, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down left 120,200 x2",
				"up left 120,200 x2"
			}));
		}

		[Test]
		public void ATapAtTheDoubleTapTimeStartsAgain()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));

			gestures.FingerDown(1, new float2(120, 200), 400, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(120, 200), 450, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down left 120,200 x1",
				"up left 120,200 x1"
			}));
		}

		[Test]
		public void ATapAtTheDoubleTapDistanceStartsAgain()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));

			gestures.FingerDown(1, new float2(140, 200), 399, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(140, 200), 450, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 140,200 by 0,0",
				"down left 140,200 x1",
				"up left 140,200 x1"
			}));

			gestures.FingerDown(1, new float2(179, 200), 500, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(179, 200), 550, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 179,200 by 0,0",
				"down left 179,200 x2",
				"up left 179,200 x2"
			}));
		}

		[Test]
		public void AThirdTapCountsThree()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));

			gestures.FingerDown(1, position, 100, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x2",
				"up left 100,200 x2"
			}));

			gestures.FingerDown(1, position, 200, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 250, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x3",
				"up left 100,200 x3"
			}));
		}

		[Test]
		public void MovingTheSlopMakesADrag()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(110, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"move left 110,200 by 10,0"
			}));

			gestures.FingerMoved(1, new float2(130, 210), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move left 130,210 by 20,10"
			}));

			gestures.FingerUp(1, new float2(130, 210), 70, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 130,210 x1"
			}));
		}

		[Test]
		public void HoldingGivesTheMenuKey()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.Tick(499, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.Tick(500, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"key down MENU x1",
				"key up MENU x1"
			}));

			gestures.FingerMoved(1, new float2(200, 200), 600, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(200, 200), 700, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void ALiftAfterTheHoldTimeHoldsAndDoesntTap()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 600, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"key down MENU x1",
				"key up MENU x1"
			}));
		}

		[Test]
		public void AMoveAfterTheHoldTimeHoldsAndDoesntDrag()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(150, 200), 600, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"key down MENU x1",
				"key up MENU x1"
			}));

			gestures.FingerUp(1, new float2(150, 200), 650, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void ADragBreaksTheDoubleTap()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));

			gestures.FingerDown(1, new float2(300, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(330, 200), 110, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 300,200 by 0,0",
				"down left 300,200 x1",
				"move left 330,200 by 30,0"
			}));

			gestures.FingerUp(1, new float2(330, 200), 120, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 330,200 x1"
			}));

			gestures.FingerDown(1, position, 150, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 200, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void ModifiersComeWithEveryInput()
		{
			gestures.Modifiers = Modifiers.Shift;
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 100, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0 with Shift",
				"down left 100,200 x1 with Shift",
				"up left 100,200 x1 with Shift"
			}));
		}

		[Test]
		public void CancelLetsGoOfTheDraggedButton()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(130, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"move left 130,200 by 30,0"
			}));

			gestures.Cancel(input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 130,200 x1"
			}));

			gestures.FingerMoved(1, new float2(150, 200), 60, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, new float2(150, 200), 70, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerDown(1, position, 80, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 130, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void ALiftPastTheSlopWithNoMoveIsADrag()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerUp(1, new float2(130, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"move left 130,200 by 30,0",
				"up left 130,200 x1"
			}));
		}

		[Test]
		public void CancelForgetsTheLastTap()
		{
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			gestures.FingerUp(1, position, 50, input);
			input.Take();

			gestures.Cancel(input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerDown(1, position, 100, input);
			gestures.FingerUp(1, position, 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void FingersThatArentDownAreIgnored()
		{
			var position = new float2(100, 200);

			gestures.FingerMoved(7, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(7, new float2(100, 200), 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerDown(1, position, 0, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerDown(1, new float2(140, 200), 10, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerUp(1, position, 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		// A hold that ends sooner than the double-tap time after a tap's lift isn't a tap: the next tap counts one.
		[Test]
		public void AHoldEndsATapSeries()
		{
			gestures = new TouchGestures(new TouchGestureSettings { HoldTime = 100 });
			var position = new float2(100, 200);

			gestures.FingerDown(1, position, 0, input);
			gestures.FingerUp(1, position, 50, input);
			gestures.FingerDown(1, position, 60, input);
			gestures.Tick(160, input);
			gestures.FingerUp(1, position, 170, input);
			input.Take();

			gestures.FingerDown(1, position, 180, input);
			gestures.FingerUp(1, position, 190, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void HalvesRoundAwayFromZero()
		{
			gestures.FingerDown(1, new float2(2.5f, 3.5f), 0, input);
			gestures.FingerUp(1, new float2(2.5f, 3.5f), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 3,4 by 0,0",
				"down left 3,4 x1",
				"up left 3,4 x1"
			}));

			gestures.FingerDown(1, new float2(-2.5f, -0.5f), 500, input);
			gestures.FingerUp(1, new float2(-2.5f, -0.5f), 550, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none -3,-1 by 0,0",
				"down left -3,-1 x1",
				"up left -3,-1 x1"
			}));
		}
	}
}
