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
using OpenRA.Primitives;
using OpenRA.Widgets;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The engine's SDL window on iOS, with the fingers taken out of SDL's queue for the gesture recognizer
	/// (docs/design/touch-input.md). SDL would make the first finger a mouse, which can't hold, pinch or tap with
	/// two fingers; and the engine never raises iOS's keyboard, which this window does while a text field has the
	/// keyboard's focus.
	/// </summary>
	sealed class TouchWindow : IPlatformWindow
	{
		// The gestures' distances in points, Apple's unit for a finger, which the window turns into the UI's units.
		const float SlopPoints = 10;
		const float DoubleTapDistancePoints = 40;

		readonly IPlatformWindow inner;
		readonly TouchGestureSettings settings = new();
		readonly TouchGestures gestures;
		readonly SDL.SDL_Event[] events = new SDL.SDL_Event[16];

		long lastTime;
		bool hadInputFocus;
		Widget lastKeyboardFocus;

		public TouchWindow(IPlatformWindow inner)
		{
			this.inner = inner;
			gestures = new TouchGestures(settings);

			// The fingers are the recognizer's alone, and a trackpad's or mouse's pointer stays a mouse.
			SDL.SDL_SetHint(SDL.SDL_HINT_TOUCH_MOUSE_EVENTS, "0");
			SDL.SDL_SetHint(SDL.SDL_HINT_MOUSE_TOUCH_EVENTS, "0");
		}

		public IGraphicsContext Context => inner.Context;
		public Size NativeWindowSize => inner.NativeWindowSize;
		public Size EffectiveWindowSize => inner.EffectiveWindowSize;
		public float NativeWindowScale => inner.NativeWindowScale;
		public float EffectiveWindowScale => inner.EffectiveWindowScale;
		public Size SurfaceSize => inner.SurfaceSize;
		public int DisplayCount => inner.DisplayCount;
		public int CurrentDisplay => inner.CurrentDisplay;
		public bool HasInputFocus => inner.HasInputFocus;
		public bool IsSuspended => inner.IsSuspended;
		public GLProfile GLProfile => inner.GLProfile;
		public GLProfile[] SupportedGLProfiles => inner.SupportedGLProfiles;

		public event Action<float, float, float, float> OnWindowScaleChanged
		{
			add => inner.OnWindowScaleChanged += value;
			remove => inner.OnWindowScaleChanged -= value;
		}

		public void PumpInput(IInputHandler inputHandler)
		{
			var unitsPerPoint = (float)inner.EffectiveWindowSize.Width / inner.NativeWindowSize.Width;
			UpdateSettings(unitsPerPoint);

			// The engine's own pump takes every event that is left, fingers included, so the fingers go first.
			PumpFingers(inputHandler);
			lastTime = Math.Max(lastTime, SDL.SDL_GetTicks());
			gestures.Tick(lastTime, inputHandler);
			inner.PumpInput(inputHandler);

			if (hadInputFocus && !inner.HasInputFocus)
				gestures.Cancel(inputHandler);

			hadInputFocus = inner.HasInputFocus;
			FollowKeyboardFocus(unitsPerPoint);
		}

		// The UI's scale and the zoom speed may change in the settings at any time.
		void UpdateSettings(float unitsPerPoint)
		{
			settings.Slop = SlopPoints * unitsPerPoint;
			settings.DoubleTapDistance = DoubleTapDistancePoints * unitsPerPoint;
			settings.ZoomStep = Game.Settings.Game.ZoomSpeed;
			gestures.Modifiers = MakeModifiers((int)SDL.SDL_GetModState());
		}

		void PumpFingers(IInputHandler inputHandler)
		{
			SDL.SDL_PumpEvents();
			var size = inner.EffectiveWindowSize;
			int count;
			do
			{
				count = SDL.SDL_PeepEvents(events, events.Length, SDL.SDL_eventaction.SDL_GETEVENT,
					SDL.SDL_EventType.SDL_FINGERDOWN, SDL.SDL_EventType.SDL_FINGERMOTION);

				for (var i = 0; i < count; i++)
				{
					var finger = events[i].tfinger;

					// Only the screen's own fingers: an indirect device is a trackpad, whose fingers move a pointer.
					if (SDL.SDL_GetTouchDeviceType(finger.touchId) != SDL.SDL_TouchDeviceType.SDL_TOUCH_DEVICE_DIRECT)
						continue;

					var position = new float2(finger.x * size.Width, finger.y * size.Height);
					lastTime = Math.Max(lastTime, finger.timestamp);
					switch (events[i].type)
					{
						case SDL.SDL_EventType.SDL_FINGERDOWN:
							gestures.FingerDown(finger.fingerId, position, lastTime, inputHandler);
							break;
						case SDL.SDL_EventType.SDL_FINGERMOTION:
							gestures.FingerMoved(finger.fingerId, position, lastTime, inputHandler);
							break;
						case SDL.SDL_EventType.SDL_FINGERUP:
							gestures.FingerUp(finger.fingerId, position, lastTime, inputHandler);
							break;
					}
				}
			}
			while (count == events.Length);
		}

		// iOS shows its keyboard only while SDL takes text, so text input follows the keyboard's focus, and the
		// keyboard keeps clear of the field that has it.
		void FollowKeyboardFocus(float unitsPerPoint)
		{
			var focused = Ui.KeyboardFocusWidget;
			if (focused == lastKeyboardFocus)
				return;

			lastKeyboardFocus = focused;
			if (focused == null)
			{
				SDL.SDL_StopTextInput();
				return;
			}

			var bounds = focused.RenderBounds;
			var rect = new SDL.SDL_Rect
			{
				x = (int)(bounds.X / unitsPerPoint),
				y = (int)(bounds.Y / unitsPerPoint),
				w = (int)(bounds.Width / unitsPerPoint),
				h = (int)(bounds.Height / unitsPerPoint)
			};

			SDL.SDL_SetTextInputRect(ref rect);
			SDL.SDL_StartTextInput();
		}

		// As the engine's own SDL input reads them.
		static Modifiers MakeModifiers(int raw)
		{
			return ((raw & (int)SDL.SDL_Keymod.KMOD_ALT) != 0 ? Modifiers.Alt : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_CTRL) != 0 ? Modifiers.Ctrl : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_LGUI) != 0 ? Modifiers.Meta : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_RGUI) != 0 ? Modifiers.Meta : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_SHIFT) != 0 ? Modifiers.Shift : 0);
		}

		public string GetClipboardText() => inner.GetClipboardText();
		public bool SetClipboardText(string text) => inner.SetClipboardText(text);
		public void GrabWindowMouseFocus() => inner.GrabWindowMouseFocus();
		public void ReleaseWindowMouseFocus() => inner.ReleaseWindowMouseFocus();
		public IHardwareCursor CreateHardwareCursor(string name, Size size, byte[] data, int2 hotspot, bool pixelDouble)
			=> inner.CreateHardwareCursor(name, size, data, hotspot, pixelDouble);
		public void SetHardwareCursor(IHardwareCursor cursor) => inner.SetHardwareCursor(cursor);
		public void SetWindowTitle(string title) => inner.SetWindowTitle(title);
		public void SetRelativeMouseMode(bool mode) => inner.SetRelativeMouseMode(mode);
		public void SetScaleModifier(float scale) => inner.SetScaleModifier(scale);
		public void Dispose() => inner.Dispose();
	}
}
