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
	// A trackpad's scrolls and pinches, as the native layer takes them, turned into the engine's mouse input
	// (docs/design/trackpad.md).
	[TestFixture]
	public class TrackpadGesturesTest
	{
		// AppKit's NSEventPhase bits.
		const int Began = 0x1;
		const int Changed = 0x4;
		const int Ended = 0x8;
		const int MayBegin = 0x20;

		static readonly int2 Here = new(100, 200);
		static readonly int2 There = new(300, 50);

		TrackpadGestureSettings settings;
		RecordedInput input;
		TrackpadGestures gestures;

		[SetUp]
		public void SetUp()
		{
			settings = new TrackpadGestureSettings { UnitsPerPoint = 1, UnitsPerStep = 50, ZoomStep = 0.04f };
			input = new();
			gestures = new TrackpadGestures(settings);
		}

		static NativeMethods.Gesture Scroll(float x, float y, int phase = 0, int momentum = 0) => new()
		{
			Kind = (int)NativeMethods.GestureKind.Scroll,
			Phase = phase,
			MomentumPhase = momentum,
			DeltaX = x,
			DeltaY = y
		};

		static NativeMethods.Gesture Pinch(float magnification, int phase) => new()
		{
			Kind = (int)NativeMethods.GestureKind.Magnify,
			Phase = phase,
			Magnification = magnification
		};

		void Give(NativeMethods.Gesture gesture, int2 pointer) => gestures.Give(gesture, pointer, input);

		// The map follows the fingers as far as they go, wherever the pointer was as they touched.
		[Test]
		public void AScrollCarriesItsDistanceToWhereItStarted()
		{
			Give(Scroll(2, -3, Began), Here);
			Give(Scroll(-1.5f, 4, Changed), There);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 2,-3", "scroll 0 at 100,200 by -1.5,4" }));
		}

		// A distance in the window's points is one in the UI's units only at the UI's own scale.
		[Test]
		public void AScrollsDistanceIsInTheUIsUnits()
		{
			settings.UnitsPerPoint = 0.5f;
			Give(Scroll(6, -4, Began), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 3,-2" }));
		}

		// A list, which takes only steps, moves a step once the fingers have gone as far as a step moves it.
		[Test]
		public void AScrollGivesAStepForEachStepOfDistanceDownTheWindow()
		{
			Give(Scroll(0, 30, Began), Here);
			Give(Scroll(80, 30, Changed), Here);
			Give(Scroll(0, 75, Changed), Here);
			Give(Scroll(0, -90, Changed), Here);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 0 at 100,200 by 0,30",
				"scroll 1 at 100,200 by 80,30",
				"scroll 1 at 100,200 by 0,75",
				"scroll -1 at 100,200 by 0,-90"
			}));
		}

		// What one gesture didn't make a step of is not added to the next.
		[Test]
		public void ANewScrollStartsItsStepsAfresh()
		{
			Give(Scroll(0, 40, Began), Here);
			Give(Scroll(0, 0, Ended), Here);
			Give(Scroll(0, 40, Began), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 0,40", "scroll 0 at 100,200 by 0,40" }));
		}

		// The engine's lists scroll no step when their scroll speed is none.
		[Test]
		public void NoStepSizeGivesNoSteps()
		{
			settings.UnitsPerStep = 0;
			Give(Scroll(0, 400, Began), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 0,400" }));
		}

		// AppKit glides on after the fingers leave, and the glide moves what the fingers moved, though the pointer moves.
		[Test]
		public void TheGlideGoesWhereTheScrollStarted()
		{
			Give(Scroll(0, 20, Began), Here);
			Give(Scroll(0, 0, Ended), Here);
			Give(Scroll(0, 35, 0, Began), There);
			Give(Scroll(0, 10, 0, Changed), There);
			Assert.That(input.Take(), Is.EqualTo(new[]
			{
				"scroll 0 at 100,200 by 0,20",
				"scroll 1 at 100,200 by 0,35",
				"scroll 0 at 100,200 by 0,10"
			}));
		}

		// Fingers that rest, or lift, without moving move nothing.
		[Test]
		public void AScrollWithoutDistanceGivesNothing()
		{
			Give(Scroll(0, 0, MayBegin), Here);
			Give(Scroll(0, 0, Began), Here);
			Give(Scroll(0, 0, Ended), Here);
			Assert.That(input.Take(), Is.Empty);
		}

		[Test]
		public void AScrollCarriesTheModifiersHeld()
		{
			settings.Modifiers = Modifiers.Shift;
			Give(Scroll(1, 0, Began), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 1,0 with Shift" }));
		}

		// A pinch zooms by a step for each step's zoom in its scale, which AppKit adds its magnifications to, where the
		// pointer was as it started.
		[Test]
		public void APinchGivesAStepForEachStepOfZoom()
		{
			Give(Pinch(0, Began), Here);
			Give(Pinch(0.03f, Changed), There);
			Give(Pinch(0.03f, Changed), There);
			Give(Pinch(0.03f, Changed), There);
			Give(Pinch(-0.2f, Changed), There);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 1 at 100,200", "scroll 1 at 100,200", "scroll -4 at 100,200" }));
		}

		// A pinch means zoom, whatever modifier the mouse wheel zooms with.
		[Test]
		public void APinchHoldsTheZoomModifier()
		{
			settings.Modifiers = Modifiers.Shift;
			settings.ZoomModifier = Modifiers.Ctrl;
			Give(Pinch(0.05f, Began), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 1 at 100,200 with Shift, Ctrl" }));
		}

		// AppKit's scale can fall below nothing, whose logarithm is none; the zoom stays finite and goes on from there.
		[Test]
		public void APinchBelowNothingStaysFinite()
		{
			Give(Pinch(-1.5f, Began), Here);
			Give(Pinch(1.5f, Changed), Here);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll -115 at 100,200", "scroll 115 at 100,200" }));
		}

		// Each pinch starts at its own scale, even one whose start the window didn't see.
		[Test]
		public void APinchStartsAfreshAfterTheLastEnded()
		{
			Give(Pinch(0.03f, Began), Here);
			Give(Pinch(0, Ended), Here);
			Give(Pinch(0.03f, Changed), There);
			Assert.That(input.Take(), Is.Empty);
		}

		// A window that lost the keyboard sees no gesture end: the next goes where the pointer is then, from scratch.
		[Test]
		public void CancellingForgetsTheGesturesUnderWay()
		{
			Give(Scroll(0, 40, Began), Here);
			Give(Pinch(0.03f, Began), Here);
			gestures.Cancel();
			Give(Scroll(0, 40, Changed), There);
			Give(Pinch(0.03f, Changed), There);
			Assert.That(input.Take(), Is.EqualTo(new[] { "scroll 0 at 100,200 by 0,40", "scroll 0 at 300,50 by 0,40" }));
		}

		[Test]
		public void AnUnknownGestureGivesNothing()
		{
			Give(new NativeMethods.Gesture { Kind = 7, Phase = Began, DeltaY = 50, Magnification = 1 }, Here);
			Assert.That(input.Take(), Is.Empty);
		}
	}
}
