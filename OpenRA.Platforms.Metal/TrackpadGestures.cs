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

namespace OpenRA.Platforms.Metal
{
	/// <summary>What a trackpad's gestures need of the window and of the engine's settings, which may change at any time.</summary>
	sealed class TrackpadGestureSettings
	{
		/// <summary>The UI's units to one of the window's points, which the UI's scale sets.</summary>
		public float UnitsPerPoint = 1;

		/// <summary>
		/// How far a scroll goes for each mouse-wheel step it gives, in the UI's units: as far as a list moves for a step,
		/// the engine's UIScrollSpeed, so that a list keeps up with the fingers. None gives no steps.
		/// </summary>
		public float UnitsPerStep = 50;

		/// <summary>The natural logarithm of the zoom that one mouse-wheel step makes: the engine's ZoomSpeed.</summary>
		public float ZoomStep = 0.04f;

		/// <summary>The modifier keys held.</summary>
		public Modifiers Modifiers;

		/// <summary>The modifier keys with which the mouse wheel zooms the game's view: the engine's ZoomModifier.</summary>
		public Modifiers ZoomModifier;
	}

	/// <summary>
	/// Turns a trackpad's scrolls and pinches, as the native layer takes them out of AppKit's queue before SDL sees
	/// them, into the engine's mouse input (docs/design/trackpad.md, D-266):
	///   a scroll gives <see cref="MouseInputEvent.Scroll"/> input that carries its distance in
	///   <see cref="MouseInput.ScrollDistance"/>, which the game's view moves by, and the whole mouse-wheel steps that
	///   the distance has made by then in <see cref="MouseInput.Delta"/>, for widgets that only take steps, such as
	///   lists;
	///   a pinch gives mouse-wheel steps with the zoom modifier held, as a touch screen's pinch does, which zoom the
	///   view.
	/// Positions and distances are in the UI's units. A gesture's input goes where the pointer was as it started, and so
	/// does the glide that AppKit adds to a scroll after the fingers leave, while the pointer may move on.
	/// </summary>
	sealed class TrackpadGestures
	{
		// AppKit's NSEventPhase bits.
		const int Began = 0x1;
		const int Ended = 0x8;
		const int Cancelled = 0x10;

		// The least scale that a pinch counts as, which keeps the logarithm of one that AppKit takes below nothing finite.
		const double LeastScale = 0.01;

		readonly TrackpadGestureSettings settings;

		// Where the scroll under way goes, and the part of its distance down the window that it has given no step for.
		int2? scrollLocation;
		float unstepped;

		// Where the pinch under way goes, the change of scale that AppKit has given for it, and the steps given for that.
		int2? pinchLocation;
		float magnification;
		int stepsGiven;

		public TrackpadGestures(TrackpadGestureSettings settings)
		{
			this.settings = settings;
		}

		/// <summary>Gives what <paramref name="gesture"/> does, with the pointer at <paramref name="pointer"/>.</summary>
		public void Give(in NativeMethods.Gesture gesture, int2 pointer, IInputHandler input)
		{
			switch ((NativeMethods.GestureKind)gesture.Kind)
			{
				case NativeMethods.GestureKind.Scroll:
					Scroll(gesture, pointer, input);
					break;
				case NativeMethods.GestureKind.Magnify:
					Pinch(gesture, pointer, input);
					break;
			}
		}

		/// <summary>Forgets the gestures under way, whose ends the window won't see once it has lost the keyboard.</summary>
		public void Cancel()
		{
			scrollLocation = null;
			unstepped = 0;
			pinchLocation = null;
		}

		void Scroll(in NativeMethods.Gesture gesture, int2 pointer, IInputHandler input)
		{
			var starts = (gesture.Phase & Began) != 0;
			if (starts || scrollLocation == null)
				scrollLocation = pointer;

			if (starts)
				unstepped = 0;

			var distance = new float2(gesture.DeltaX, gesture.DeltaY) * settings.UnitsPerPoint;
			if (distance != float2.Zero)
			{
				var steps = 0;
				if (settings.UnitsPerStep > 0)
				{
					unstepped += distance.Y;
					steps = (int)(unstepped / settings.UnitsPerStep);
					unstepped -= steps * settings.UnitsPerStep;
				}

				var delta = new int2(0, steps);
				var scroll = new MouseInput(MouseInputEvent.Scroll, MouseButton.None, scrollLocation.Value, delta, settings.Modifiers, 0)
				{
					ScrollDistance = distance
				};

				input.OnMouseInput(scroll);
			}
		}

		void Pinch(in NativeMethods.Gesture gesture, int2 pointer, IInputHandler input)
		{
			if ((gesture.Phase & Began) != 0 || pinchLocation == null)
			{
				pinchLocation = pointer;
				magnification = 0;
				stepsGiven = 0;
			}

			// AppKit's magnifications add up to the change of the scale, which starts at 1.
			magnification += gesture.Magnification;
			var steps = ZoomSteps.Of(Math.Max(1 + magnification, LeastScale), settings.ZoomStep) - stepsGiven;
			if (steps != 0)
			{
				var delta = new int2(0, steps);
				var modifiers = settings.Modifiers | settings.ZoomModifier;
				input.OnMouseInput(new MouseInput(MouseInputEvent.Scroll, MouseButton.None, pinchLocation.Value, delta, modifiers, 0));
				stepsGiven += steps;
			}

			if ((gesture.Phase & (Ended | Cancelled)) != 0)
				pinchLocation = null;
		}
	}
}
