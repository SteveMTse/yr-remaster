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
	[TestFixture]
	public class TwoFingerGesturesTest
	{
		readonly TouchGestureSettings settings = new();
		RecordedInput input;
		TouchGestures gestures;

		[SetUp]
		public void SetUp()
		{
			input = new();
			gestures = new TouchGestures(settings);
		}

		void TwoFingersDown(float2 pos1, float2 pos2)
		{
			gestures.FingerDown(1, pos1, 0, input);
			gestures.FingerDown(2, pos2, 20, input);
		}

		[Test]
		public void ATwoFingerTapRightClicksAtTheMidpoint()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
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

		// The touch window keeps the drag distance past the view's scroll deadzone, which may lie beyond the slop.
		[Test]
		public void TheMidpointDragsOnlyOnceItMovesTheDragDistance()
		{
			gestures = new TouchGestures(new TouchGestureSettings { TwoFingerDragDistance = 20 });
			TwoFingersDown(new float2(100, 200), new float2(300, 200));
			gestures.FingerMoved(1, new float2(115, 200), 50, input);
			gestures.FingerMoved(2, new float2(315, 200), 60, input);
			Assert.That(input.Take(), Is.Empty);

			gestures.FingerMoved(1, new float2(125, 200), 70, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 200,200 by 0,0",
				"down right 200,200 x1",
				"move right 220,200 by 20,0"
			}));
		}

		[Test]
		public void ADragPastTheScrollDeadzoneScrollsTheViewAtItsFirstMove()
		{
			// The engine's view scrolls once a right-button drag's move is more than its deadzone from the press in whole
			// units, rounded down (ViewportControllerWidget, int2.Length). From wherever the fingers go down and whichever
			// way they drag, the first move that the drag gives must be that far, though both of its locations are rounded.
			// Rounding takes the most off in narrow bands of direction, about 27 degrees either side of each axis, when
			// the fingers go down half a unit from a whole one: so every degree, from starts a quarter of a unit apart.
			const int Deadzone = 8;
			var fractions = new[] { 0f, 0.25f, 0.5f, 0.75f };
			foreach (var fx in fractions)
			{
				foreach (var fy in fractions)
				{
					for (var degrees = 0; degrees < 360; degrees++)
					{
						var drag = DragFrom(new float2(500 + fx, 300 + fy), degrees, Deadzone);
						Assert.That(drag.FirstMove.HasValue, $"no drag from {fx},{fy} at {degrees} degrees");
						var length = (drag.FirstMove.Value - drag.Press.Value).Length;
						Assert.That(length, Is.GreaterThan(Deadzone), $"from {fx},{fy} at {degrees} degrees");
					}
				}
			}
		}

		// Two fingers 120 apart about the midpoint, moved by turns a quarter of a unit at a time, so that the midpoint
		// passes the drag distance by an eighth at most and the distance between them never changes enough to pinch.
		static FirstRightDrag DragFrom(float2 midpoint, int degrees, int deadzone)
		{
			var drag = new FirstRightDrag();
			var distance = TouchGestureSettings.DragDistancePast(deadzone);
			var twoFingers = new TouchGestures(new() { TwoFingerDragDistance = distance });
			var radians = degrees * MathF.PI / 180;
			var step = 0.25f * new float2(MathF.Cos(radians), MathF.Sin(radians));
			var finger1 = midpoint - new float2(60, 0);
			var finger2 = midpoint + new float2(60, 0);
			twoFingers.FingerDown(1, finger1, 0, drag);
			twoFingers.FingerDown(2, finger2, 1, drag);
			for (var time = 2; !drag.FirstMove.HasValue && time < 1000; time += 2)
			{
				finger1 += step;
				twoFingers.FingerMoved(1, finger1, time, drag);
				finger2 += step;
				twoFingers.FingerMoved(2, finger2, time + 1, drag);
			}

			return drag;
		}

		[Test]
		public void ATwoFingerTapEndsInTime()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 300, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down right 120,200 x1",
				"up right 120,200 x1"
			}));

			input = new();
			gestures = new TouchGestures(settings);
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 301, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AFingerThatMovesTheSlopSpoilsTheTwoFingerTap()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerMoved(1, new float2(100, 210), 50, input);
			gestures.FingerUp(1, new float2(100, 210), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 150, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void TheSecondFingerTakesTheFirstFingersTapAndHold()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.Tick(600, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void MovingTheMidpointTheSlopDragsWithTheRightButton()
		{
			TwoFingersDown(new float2(100, 200), new float2(300, 200));
			gestures.FingerMoved(1, new float2(115, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerMoved(2, new float2(315, 200), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 200,200 by 0,0",
				"down right 200,200 x1",
				"move right 215,200 by 15,0"
			}));
			gestures.FingerMoved(1, new float2(125, 200), 70, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move right 220,200 by 5,0"
			}));
			gestures.FingerUp(1, new float2(125, 200), 80, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up right 220,200 x1"
			}));
			gestures.FingerMoved(2, new float2(315, 200), 90, input);
			gestures.FingerUp(2, new float2(315, 200), 100, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void SpreadingTheFingersZoomsIn()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerMoved(2, new float2(146, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 3 at 123,200"
			}));
			gestures.FingerMoved(2, new float2(150, 200), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 2 at 125,200"
			}));
			gestures.FingerMoved(2, new float2(152, 200), 70, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 1 at 126,200"
			}));
		}

		[Test]
		public void ASmallChangeIsNoPinch()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerMoved(2, new float2(143, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void PinchingInZoomsOut()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerMoved(2, new float2(134, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll -4 at 117,200"
			}));
			gestures.FingerMoved(2, new float2(130, 200), 60, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll -3 at 115,200"
			}));
		}

		[Test]
		public void ADragAndAPinchRunTogether()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerMoved(2, new float2(170, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down right 120,200 x1",
				"move right 135,200 by 15,0",
				"scroll 13 at 135,200"
			}));
		}

		[Test]
		public void AThirdFingerIsIgnored()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerDown(3, new float2(300, 300), 30, input);
			gestures.FingerMoved(3, new float2(300, 300), 40, input);
			gestures.FingerUp(3, new float2(300, 300), 50, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down right 120,200 x1",
				"up right 120,200 x1"
			}));
		}

		[Test]
		public void NothingHappensUntilEveryFingerLifts()
		{
			TwoFingersDown(new float2(100, 200), new float2(300, 200));
			gestures.FingerMoved(1, new float2(115, 200), 50, input);
			gestures.FingerMoved(2, new float2(315, 200), 60, input);
			gestures.FingerMoved(1, new float2(125, 200), 70, input);
			gestures.FingerUp(1, new float2(125, 200), 80, input);
			input.Take();
			gestures.FingerDown(3, new float2(300, 300), 85, input);
			gestures.FingerUp(3, new float2(300, 300), 87, input);
			gestures.FingerUp(2, new float2(315, 200), 90, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerDown(1, new float2(100, 200), 100, input);
			gestures.FingerUp(1, new float2(100, 200), 150, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 100,200 by 0,0",
				"down left 100,200 x1",
				"up left 100,200 x1"
			}));
		}

		[Test]
		public void ASecondFingerAfterADragBeganIsIgnored()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerMoved(1, new float2(130, 200), 50, input);
			input.Take();
			gestures.FingerDown(2, new float2(200, 200), 60, input);
			gestures.FingerMoved(2, new float2(200, 200), 70, input);
			gestures.FingerUp(2, new float2(200, 200), 80, input);
			Assert.That(input.Take(), Is.Empty);
			gestures.FingerUp(1, new float2(130, 200), 90, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up left 130,200 x1"
			}));
		}

		[Test]
		public void ASecondFingerAfterAHoldIsIgnored()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.Tick(500, input);
			input.Take();
			gestures.FingerDown(2, new float2(200, 200), 600, input);
			gestures.FingerMoved(2, new float2(210, 200), 610, input);
			gestures.FingerUp(2, new float2(210, 200), 620, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void CancelLetsGoOfTheRightButton()
		{
			TwoFingersDown(new float2(100, 200), new float2(300, 200));
			gestures.FingerMoved(1, new float2(115, 200), 50, input);
			gestures.FingerMoved(2, new float2(315, 200), 60, input);
			input.Take();
			gestures.Cancel(input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"up right 215,200 x1"
			}));
		}

		[Test]
		public void TwoFingersAtOnePointDontPinch()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerDown(2, new float2(100, 200), 20, input);
			gestures.FingerMoved(2, new float2(105, 200), 50, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void APinchSpoilsTheTwoFingerTap()
		{
			gestures.FingerDown(1, new float2(100, 200), 0, input);
			gestures.FingerDown(2, new float2(120, 200), 20, input);
			gestures.FingerMoved(2, new float2(126, 200), 50, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 6 at 113,200"
			}));
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerUp(2, new float2(126, 200), 150, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AFingerThatLiftsPastTheSlopSpoilsTheTwoFingerTap()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerUp(1, new float2(100, 215), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 150, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void TheLastFingerMovingTheSlopSpoilsTheTwoFingerTap()
		{
			TwoFingersDown(new float2(100, 200), new float2(140, 200));
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerMoved(2, new float2(140, 215), 120, input);
			gestures.FingerUp(2, new float2(140, 215), 150, input);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void ATwoFingerTapBreaksTheDoubleTap()
		{
			gestures.FingerDown(1, new float2(120, 200), 0, input);
			gestures.FingerUp(1, new float2(120, 200), 50, input);
			input.Take();

			gestures.FingerDown(1, new float2(100, 200), 60, input);
			gestures.FingerDown(2, new float2(140, 200), 70, input);
			gestures.FingerUp(1, new float2(100, 200), 100, input);
			gestures.FingerUp(2, new float2(140, 200), 110, input);
			input.Take();

			gestures.FingerDown(1, new float2(120, 200), 150, input);
			gestures.FingerUp(1, new float2(120, 200), 200, input);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"move none 120,200 by 0,0",
				"down left 120,200 x1",
				"up left 120,200 x1"
			}));
		}

		/// <summary>The location of the right button's press, and of the first move that holds it.</summary>
		sealed class FirstRightDrag : IInputHandler
		{
			public int2? Press;
			public int2? FirstMove;

			void IInputHandler.ModifierKeys(Modifiers mods) { }

			void IInputHandler.OnKeyInput(KeyInput input) { }

			void IInputHandler.OnTextInput(string text) { }

			void IInputHandler.OnMouseInput(MouseInput input)
			{
				if (input.Button != MouseButton.Right)
					return;

				if (input.Event == MouseInputEvent.Down)
					Press = input.Location;
				else if (input.Event == MouseInputEvent.Move && Press.HasValue && !FirstMove.HasValue)
					FirstMove = input.Location;
			}
		}
	}
}
