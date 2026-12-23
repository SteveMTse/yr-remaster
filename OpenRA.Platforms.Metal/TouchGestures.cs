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
using System.Collections.Generic;

namespace OpenRA.Platforms.Metal
{
	/// <summary>The thresholds of the gestures, in the UI's units and in milliseconds.</summary>
	sealed class TouchGestureSettings
	{
		/// <summary>How far a finger may move from where it went down and still tap or hold.</summary>
		public float Slop = 10;

		/// <summary>How long a finger stays down, within the slop, before it holds.</summary>
		public long HoldTime = 500;

		/// <summary>The longest time from a tap's lift to the next tap's touch for the two to be a double tap.</summary>
		public long DoubleTapTime = 300;

		/// <summary>The greatest distance between where two taps went down for them to count as one double tap.</summary>
		public float DoubleTapDistance = 40;

		/// <summary>The longest time from the first finger's touch to the second's lift for a two-finger tap.</summary>
		public long TwoFingerTapTime = 300;

		/// <summary>
		/// How far the midpoint of two fingers moves from the midpoint of where they went down before they drag: at least
		/// the slop. The touch window keeps it past the distance that the engine's view waits for before it scrolls
		/// (<see cref="DragDistancePast"/>).
		/// </summary>
		public float TwoFingerDragDistance = 10;

		/// <summary>The share by which the distance between two fingers changes before they pinch: 0.1 is a tenth.</summary>
		public float PinchSlop = 0.1f;

		/// <summary>The natural logarithm of the zoom that one mouse-wheel step makes: the engine's ZoomSpeed.</summary>
		public float ZoomStep = 0.04f;

		/// <summary>
		/// The least two-finger drag distance whose first move the engine's view scrolls for, with this scroll deadzone.
		/// The view scrolls once the press and a move are more than the deadzone apart in whole units, rounded down, and
		/// rounding both locations to whole units can take up to the square root of 2 off the distance between them.
		/// </summary>
		public static float DragDistancePast(int scrollDeadzone) => scrollDeadzone + 3;
	}

	/// <summary>
	/// Turns a touch screen's fingers into the mouse input and the key that each gesture stands for
	/// (docs/design/touch-input.md), and gives them to an <see cref="IInputHandler"/> as a mouse would.
	/// Positions are in the UI's units; times are in milliseconds and never go back. Before it handles a finger or a
	/// tick at a time, it first does what the time alone brings about by then: a finger held still for the hold time
	/// holds, even when the event that shows that time is that finger's lift or its move. A lift's position counts as
	/// that finger's last move: it gives what a move there gives, and then the lift is handled.
	/// Every location given is the position rounded to the nearest whole unit, halves away from zero. Every input
	/// carries <see cref="Modifiers"/>. A press is always preceded by a move to where it is, with no button held and a
	/// delta of zero, because a finger never hovers and the engine learns where the pointer is from moves. Every press
	/// and release has a tap count of 1, but a tap's; every move and wheel step has a tap count of 0, as the engine's
	/// have. A move with a button held is left out when it would be to the location last given.
	/// A gesture begins when a finger goes down while no finger is down, and lasts until every finger has lifted or
	/// vanished (<see cref="KeepOnly"/>). Only its first finger and its second count: the second is a finger that goes
	/// down while the first is down and is neither a drag nor a hold. Every other finger is ignored. Once either of the
	/// two fingers lifts, the other's lift can still give a two-finger tap, and nothing else comes from the gesture. The
	/// move or lift of a finger that isn't down, and a second touch of a finger that is down, are ignored.
	/// The gestures:
	/// - Tap: the first finger lifts before the hold time, with no second finger, never having moved the slop or more
	///   from where it went down. Gives a move, then the left button down and up, both where the finger went down and
	///   both with the tap count. The count is one more than the previous tap's when the previous gesture was a tap
	///   that lifted less than the double-tap time before this finger went down, and went down less than the double-tap
	///   distance from where this one went down; otherwise it is 1.
	/// - Drag: the first finger moves the slop or more from where it went down, before the hold time and before any
	///   second finger. Gives a move and the left button down where it went down, then a move with the left button
	///   held for this and each later move of the finger (its delta from the location given before), and the left
	///   button up where it lifts.
	/// - Hold: the first finger is still down and within the slop at the hold time, with no second finger. Gives a move
	///   to where it went down, then the key <see cref="Keycode.MENU"/> down and up (tap count 1, no character, not a
	///   repeat). Its later moves and its lift give nothing.
	/// - Two-finger tap: neither finger has moved the slop or more from where it went down, no pinch has begun, and the
	///   second of them to lift lifts no later than the two-finger tap time after the first went down. Gives, at that
	///   lift, a move, then the right button down and up, all at the midpoint of where the two went down.
	/// - Two-finger drag: while both fingers are down, the midpoint of their positions moves the two-finger drag distance
	///   or more from the midpoint of where they went down. Gives a move and the right button down at the midpoint where
	///   they went down, then a move with the right button held to the midpoint for this and each later move of either
	///   finger, and the right button up at the location last given when either lifts.
	/// - Pinch: while both fingers are down, the distance between them changes by the pinch slop or more, as a share of
	///   the distance between where they went down. From that move on, each move of either finger gives a mouse-wheel step
	///   (<see cref="MouseInputEvent.Scroll"/>, no button, a delta of (0, n)) at the midpoint, where n is the whole
	///   number of zoom steps, rounded towards zero, in the natural logarithm of the distance over the distance where
	///   they went down, less the steps given so far, when n isn't 0. Spreading the fingers gives positive steps. Two
	///   fingers that went down at one point never pinch.
	/// A two-finger drag and a pinch may both run at once; when one move gives inputs of both, the drag's come first.
	/// </summary>
	sealed class TouchGestures
	{
		enum Phase
		{
			// No finger is down.
			Idle,

			// The first finger is down, and is not yet a tap, a drag, a hold or one of two fingers.
			Undecided,
			Dragging,
			Holding,
			TwoFingers,

			// One of the two fingers has lifted: the other's lift may still give a two-finger tap.
			OneOfTwoLifted,

			// The gesture has given all it gives, and ends when its last finger lifts.
			Over
		}

		struct Finger
		{
			public long Id;
			public float2 Down;
			public float2 Position;
			public long DownTime;
		}

		readonly TouchGestureSettings settings;
		readonly HashSet<long> fingersDown = new();
		readonly List<long> vanished = new();
		Phase phase;
		Finger first;
		Finger second;

		// The finger of the two that is still down, once the other has lifted.
		long remaining;

		float2 downMidpoint;
		float downDistance;
		bool aFingerMovedTheSlop;
		bool pinching;
		int stepsGiven;
		bool leftHeld;
		bool rightHeld;
		int2 lastLocation;

		// The previous gesture's tap, which a tap's count follows; 0 when the previous gesture wasn't a tap.
		int lastTapCount;
		long lastTapLiftTime;
		float2 lastTapDown;

		public TouchGestures(TouchGestureSettings settings)
		{
			this.settings = settings;
		}

		/// <summary>The keyboard's modifiers, given with every input: an iPad's keyboard may hold Shift.</summary>
		public Modifiers Modifiers { get; set; }

		/// <summary>Whether a finger is down.</summary>
		public bool AnyFingerDown => fingersDown.Count > 0;

		/// <summary>A finger touches the screen.</summary>
		public void FingerDown(long finger, float2 position, long time, IInputHandler input)
		{
			AdvanceTime(time, input);
			if (!fingersDown.Add(finger))
				return;

			if (phase == Phase.Idle)
			{
				first = new Finger { Id = finger, Down = position, Position = position, DownTime = time };
				aFingerMovedTheSlop = false;
				pinching = false;
				stepsGiven = 0;
				phase = Phase.Undecided;
			}
			else if (phase == Phase.Undecided)
			{
				second = new Finger { Id = finger, Down = position, Position = position, DownTime = time };
				downMidpoint = (first.Down + second.Down) * 0.5f;
				downDistance = (first.Down - second.Down).Length;
				lastTapCount = 0;
				phase = Phase.TwoFingers;
			}
		}

		/// <summary>A finger that is down moves.</summary>
		public void FingerMoved(long finger, float2 position, long time, IInputHandler input)
		{
			AdvanceTime(time, input);
			if (!fingersDown.Contains(finger))
				return;

			Move(finger, position, input);
		}

		/// <summary>A finger lifts from the screen.</summary>
		public void FingerUp(long finger, float2 position, long time, IInputHandler input)
		{
			AdvanceTime(time, input);
			if (!fingersDown.Contains(finger))
				return;

			Move(finger, position, input);
			fingersDown.Remove(finger);

			switch (phase)
			{
				case Phase.Undecided:
					if (finger == first.Id)
					{
						Tap(time, input);
						phase = Phase.Over;
					}

					break;

				case Phase.Dragging:
					if (finger == first.Id)
					{
						GiveButton(MouseInputEvent.Up, MouseButton.Left, Round(position), 1, input);
						leftHeld = false;
						phase = Phase.Over;
					}

					break;

				case Phase.Holding:
					if (finger == first.Id)
						phase = Phase.Over;

					break;

				case Phase.TwoFingers:
					if (finger == first.Id || finger == second.Id)
					{
						if (rightHeld)
						{
							GiveButton(MouseInputEvent.Up, MouseButton.Right, lastLocation, 1, input);
							rightHeld = false;
						}

						remaining = finger == first.Id ? second.Id : first.Id;
						phase = Phase.OneOfTwoLifted;
					}

					break;

				case Phase.OneOfTwoLifted:
					if (finger == remaining)
					{
						TwoFingerTap(time, input);
						phase = Phase.Over;
					}

					break;
			}

			if (fingersDown.Count == 0)
				phase = Phase.Idle;
		}

		/// <summary>The time passes with no finger event: a finger held still may hold.</summary>
		public void Tick(long time, IInputHandler input)
		{
			AdvanceTime(time, input);
		}

		/// <summary>
		/// The screen is lost to the app. Lets go of the button that a drag holds, up at the location last given, and
		/// forgets every finger and the gesture, the tap count's history included.
		/// </summary>
		public void Cancel(IInputHandler input)
		{
			LetGoOfTheButtons(input);
			fingersDown.Clear();
			lastTapCount = 0;
			phase = Phase.Idle;
		}

		/// <summary>
		/// Tells which fingers the screen still has. A finger that is down here but not among them has gone without its
		/// lift reaching here, because iOS cancelled its touch or its lift's event was lost, and gives nothing more, not
		/// even what the time alone would bring about. When it is a finger that the gesture still counts (the first while
		/// it is alone, either of two, or the one of two still down), the gesture ends as <see cref="Cancel"/> ends it:
		/// it lets go of the button that it holds, up at the location last given, and gives no tap and no two-finger tap;
		/// the next tap's count is 1. Its other fingers then give nothing until they lift, and the next finger to go down
		/// once none is down begins a new gesture. Any other finger that has vanished is forgotten, and nothing else
		/// changes.
		/// </summary>
		public void KeepOnly(IReadOnlySet<long> fingersOnScreen, IInputHandler input)
		{
			vanished.Clear();
			foreach (var finger in fingersDown)
				if (!fingersOnScreen.Contains(finger))
					vanished.Add(finger);

			foreach (var finger in vanished)
				Vanish(finger, input);
		}

		void Vanish(long finger, IInputHandler input)
		{
			fingersDown.Remove(finger);
			var counted = phase switch
			{
				Phase.Undecided or Phase.Dragging or Phase.Holding => finger == first.Id,
				Phase.TwoFingers => finger == first.Id || finger == second.Id,
				Phase.OneOfTwoLifted => finger == remaining,
				_ => false
			};

			if (counted)
			{
				LetGoOfTheButtons(input);
				lastTapCount = 0;
				phase = Phase.Over;
			}

			if (fingersDown.Count == 0)
				phase = Phase.Idle;
		}

		void LetGoOfTheButtons(IInputHandler input)
		{
			if (leftHeld)
				GiveButton(MouseInputEvent.Up, MouseButton.Left, lastLocation, 1, input);

			if (rightHeld)
				GiveButton(MouseInputEvent.Up, MouseButton.Right, lastLocation, 1, input);

			leftHeld = false;
			rightHeld = false;
		}

		void AdvanceTime(long time, IInputHandler input)
		{
			if (phase == Phase.Undecided && time - first.DownTime >= settings.HoldTime)
			{
				GivePointerAt(Round(first.Down), input);
				GiveMenuKey(KeyInputEvent.Down, input);
				GiveMenuKey(KeyInputEvent.Up, input);
				lastTapCount = 0;
				phase = Phase.Holding;
			}
		}

		void Move(long finger, float2 position, IInputHandler input)
		{
			if (finger == first.Id && (phase == Phase.Undecided || phase == Phase.Dragging))
				MoveFirstAlone(position, input);
			else if (phase == Phase.TwoFingers && (finger == first.Id || finger == second.Id))
				MoveOneOfTwo(finger, position, input);
			else if (phase == Phase.OneOfTwoLifted && finger == remaining)
			{
				var down = remaining == first.Id ? first.Down : second.Down;
				if ((position - down).Length >= settings.Slop)
					aFingerMovedTheSlop = true;
			}
		}

		void MoveFirstAlone(float2 position, IInputHandler input)
		{
			first.Position = position;
			if (phase == Phase.Undecided && (position - first.Down).Length >= settings.Slop)
			{
				lastTapCount = 0;
				GivePointerAt(Round(first.Down), input);
				GiveButton(MouseInputEvent.Down, MouseButton.Left, Round(first.Down), 1, input);
				leftHeld = true;
				phase = Phase.Dragging;
			}

			if (phase == Phase.Dragging)
				GiveHeldMove(MouseButton.Left, Round(position), input);
		}

		void MoveOneOfTwo(long finger, float2 position, IInputHandler input)
		{
			if (finger == first.Id)
				first.Position = position;
			else
				second.Position = position;

			var down = finger == first.Id ? first.Down : second.Down;
			if ((position - down).Length >= settings.Slop)
				aFingerMovedTheSlop = true;

			var midpoint = (first.Position + second.Position) * 0.5f;

			if (!rightHeld && (midpoint - downMidpoint).Length >= settings.TwoFingerDragDistance)
			{
				GivePointerAt(Round(downMidpoint), input);
				GiveButton(MouseInputEvent.Down, MouseButton.Right, Round(downMidpoint), 1, input);
				rightHeld = true;
			}

			if (rightHeld)
				GiveHeldMove(MouseButton.Right, Round(midpoint), input);

			if (downDistance > 0)
			{
				var distance = (first.Position - second.Position).Length;
				if (!pinching && Math.Abs(distance / downDistance - 1) >= settings.PinchSlop)
					pinching = true;

				if (pinching && distance > 0)
				{
					var steps = (int)(Math.Log(distance / downDistance) / settings.ZoomStep) - stepsGiven;
					if (steps != 0)
					{
						GiveWheelSteps(Round(midpoint), steps, input);
						stepsGiven += steps;
					}
				}
			}
		}

		void Tap(long time, IInputHandler input)
		{
			var location = Round(first.Down);
			var follows = lastTapCount > 0 && first.DownTime - lastTapLiftTime < settings.DoubleTapTime
				&& (first.Down - lastTapDown).Length < settings.DoubleTapDistance;
			var count = follows ? lastTapCount + 1 : 1;
			GivePointerAt(location, input);
			GiveButton(MouseInputEvent.Down, MouseButton.Left, location, count, input);
			GiveButton(MouseInputEvent.Up, MouseButton.Left, location, count, input);
			lastTapCount = count;
			lastTapLiftTime = time;
			lastTapDown = first.Down;
		}

		void TwoFingerTap(long time, IInputHandler input)
		{
			if (!aFingerMovedTheSlop && !pinching && time - first.DownTime <= settings.TwoFingerTapTime)
			{
				var location = Round(downMidpoint);
				GivePointerAt(location, input);
				GiveButton(MouseInputEvent.Down, MouseButton.Right, location, 1, input);
				GiveButton(MouseInputEvent.Up, MouseButton.Right, location, 1, input);
			}
		}

		void GivePointerAt(int2 location, IInputHandler input)
		{
			input.OnMouseInput(new MouseInput(MouseInputEvent.Move, MouseButton.None, location, int2.Zero, Modifiers, 0));
			lastLocation = location;
		}

		void GiveHeldMove(MouseButton button, int2 location, IInputHandler input)
		{
			if (location == lastLocation)
				return;

			input.OnMouseInput(new MouseInput(MouseInputEvent.Move, button, location, location - lastLocation, Modifiers, 0));
			lastLocation = location;
		}

		void GiveButton(MouseInputEvent ev, MouseButton button, int2 location, int tapCount, IInputHandler input)
		{
			input.OnMouseInput(new MouseInput(ev, button, location, int2.Zero, Modifiers, tapCount));
			lastLocation = location;
		}

		void GiveWheelSteps(int2 location, int steps, IInputHandler input)
		{
			var delta = new int2(0, steps);
			input.OnMouseInput(new MouseInput(MouseInputEvent.Scroll, MouseButton.None, location, delta, Modifiers, 0));
			lastLocation = location;
		}

		void GiveMenuKey(KeyInputEvent ev, IInputHandler input)
		{
			input.OnKeyInput(new KeyInput { Event = ev, Key = Keycode.MENU, Modifiers = Modifiers, MultiTapCount = 1 });
		}

		static int2 Round(float2 position)
		{
			return new int2(
				(int)Math.Round(position.X, MidpointRounding.AwayFromZero),
				(int)Math.Round(position.Y, MidpointRounding.AwayFromZero));
		}
	}
}
