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
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using OpenRA.Primitives;
using OpenRA.Widgets;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The engine's SDL window on iOS, whose fingers go to the gesture recognizer (docs/design/touch-input.md): SDL would
	/// make the first finger a mouse, which can't hold, pinch or tap with two fingers. It also raises iOS's keyboard,
	/// which the engine never does, for a touch or a key that gives a text field the focus.
	/// </summary>
	sealed class TouchWindow : IPlatformWindow, ITextInput
	{
		// The gestures' distances in points, Apple's unit for a finger, which the window turns into the UI's units.
		const float SlopPoints = 10;
		const float DoubleTapDistancePoints = 40;

		readonly IPlatformWindow inner;
		readonly MetalGraphicsContext metal;
		readonly TouchGestureSettings settings = new();
		readonly TouchGestures gestures;
		readonly OnScreenKeyboard keyboard;
		readonly MouseInSafeArea mouseInSafeArea;
		readonly HashSet<long> fingersOnScreen = new();
		GCHandle self;

		// The finger events that SDL has queued since they were last handed on, in their order, and those being handed on.
		List<SDL.SDL_Event> queued = new();
		List<SDL.SDL_Event> handing = new();

		SafeAreaInsets insets;
		(int Left, int Top, int Right, int Bottom) drawnInsets;
		long lastTime;
		bool hadInputFocus;

		public unsafe TouchWindow(IPlatformWindow inner)
		{
			this.inner = inner;
			metal = (MetalGraphicsContext)inner.Context;
			gestures = new TouchGestures(settings);
			keyboard = new OnScreenKeyboard(this, () => Ui.KeyboardFocusWidget);
			mouseInSafeArea = new MouseInSafeArea(this, keyboard);

			// Before the engine lays out any UI, which it never lays out again for a window of another size.
			UpdateInsets();

			// The fingers are the recognizer's alone, and a trackpad's or mouse's pointer stays a mouse. An Apple Pencil
			// comes as a finger: on iOS, SDL 2's compatibility layer turns its mouse off with the fingers'.
			SDL.SDL_SetHint(SDL.SDL_HINT_TOUCH_MOUSE_EVENTS, "0");
			SDL.SDL_SetHint(SDL.SDL_HINT_MOUSE_TOUCH_EVENTS, "0");

			// The keyboard's return key lowers it: an iPhone's keyboard has no key of its own for that.
			SDL.SDL_SetHint("SDL_RETURN_KEY_HIDES_IME", "1");

			self = GCHandle.Alloc(this);
			AddEventWatch(&WatchFingers, GCHandle.ToIntPtr(self));
		}

		public IGraphicsContext Context => inner.Context;

		// The engine sees the safe area as the window, counted from its corner (D-278).
		public Size NativeWindowSize => insets.Inside(inner.NativeWindowSize, 1);
		public Size EffectiveWindowSize => insets.Inside(inner.EffectiveWindowSize, UnitsPerPoint);
		public float NativeWindowScale => inner.NativeWindowScale;
		public float EffectiveWindowScale => inner.EffectiveWindowScale;
		public Size SurfaceSize => insets.Inside(inner.SurfaceSize, inner.NativeWindowScale);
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

		// The UI's units to a point, which the UI's scale sets.
		float UnitsPerPoint => (float)inner.EffectiveWindowSize.Width / inner.NativeWindowSize.Width;

		public void PumpInput(IInputHandler inputHandler)
		{
			UpdateInsets();
			UpdateSettings();

			// Every input passes the keyboard, which sees the presses: a finger's and a mouse's.
			keyboard.Engine = inputHandler;

			// The watch takes the fingers that this pump queues. The engine's own pump queues more, which wait for the
			// next frame, and throws away its copies with every other event it doesn't know.
			SDL.SDL_PumpEvents();
			HandFingersOn(keyboard);
			ForgetVanishedFingers(keyboard);
			lastTime = Math.Max(lastTime, SDL.SDL_GetTicks());
			gestures.Tick(lastTime, keyboard);
			inner.PumpInput(mouseInSafeArea);

			if (hadInputFocus && !inner.HasInputFocus)
				gestures.Cancel(keyboard);

			hadInputFocus = inner.HasInputFocus;
			keyboard.Update();
		}

		// The UI's scale and the engine's settings may change at any time.
		void UpdateSettings()
		{
			var unitsPerPoint = UnitsPerPoint;
			settings.Slop = SlopPoints * unitsPerPoint;
			settings.DoubleTapDistance = DoubleTapDistancePoints * unitsPerPoint;

			// The view takes a right-button drag's release, so that it doesn't deselect, once the drag has scrolled it.
			var deadzone = Game.Settings.Game.MouseScrollDeadzone;
			settings.TwoFingerDragDistance = Math.Max(settings.Slop, TouchGestureSettings.DragDistancePast(deadzone));
			settings.ZoomStep = Game.Settings.Game.ZoomSpeed;
			gestures.Modifiers = MakeModifiers((int)SDL.SDL_GetModState());
		}

		// The fingers of the screen itself: an indirect device is a trackpad, whose fingers move a pointer.
		void HandFingersOn(IInputHandler input)
		{
			// The watch may queue more while these are handed on.
			(queued, handing) = (handing, queued);
			var window = inner.EffectiveWindowSize;
			var inside = EffectiveWindowSize;
			var unitsPerPoint = UnitsPerPoint;
			foreach (var e in handing)
			{
				var finger = e.tfinger;
				if (SDL.SDL_GetTouchDeviceType(finger.touchId) != SDL.SDL_TouchDeviceType.SDL_TOUCH_DEVICE_DIRECT)
					continue;

				// SDL gives a finger's position as a share of the whole window.
				var inWindow = new float2(finger.x * window.Width, finger.y * window.Height);
				var position = insets.FromWindow(inWindow, unitsPerPoint, inside);
				lastTime = Math.Max(lastTime, finger.timestamp);
				switch (e.type)
				{
					case SDL.SDL_EventType.SDL_FINGERDOWN:
						gestures.FingerDown(finger.fingerId, position, lastTime, input);
						break;
					case SDL.SDL_EventType.SDL_FINGERMOTION:
						gestures.FingerMoved(finger.fingerId, position, lastTime, input);
						break;
					case SDL.SDL_EventType.SDL_FINGERUP:
						gestures.FingerUp(finger.fingerId, position, lastTime, input);
						break;
				}
			}

			handing.Clear();
		}

		// A finger can leave the screen with no lift: SDL 2's compatibility layer drops the event of a touch that iOS
		// cancels, as for a gesture of the system's, but SDL's list of the fingers down loses it all the same.
		unsafe void ForgetVanishedFingers(IInputHandler input)
		{
			if (!gestures.AnyFingerDown)
				return;

			fingersOnScreen.Clear();
			var devices = SDL.SDL_GetNumTouchDevices();
			for (var d = 0; d < devices; d++)
			{
				var device = SDL.SDL_GetTouchDevice(d);
				var fingers = SDL.SDL_GetNumTouchFingers(device);
				for (var f = 0; f < fingers; f++)
				{
					var finger = (SDL.SDL_Finger*)SDL.SDL_GetTouchFinger(device, f);
					if (finger != null)
						fingersOnScreen.Add(finger->id);
				}
			}

			gestures.KeepOnly(fingersOnScreen, input);
		}

		// SDL calls a watch as it queues each event, in whichever pump that is, on the main thread, where the game runs.
		[UnmanagedCallersOnly(CallConvs = new[] { typeof(CallConvCdecl) })]
		static unsafe int WatchFingers(IntPtr userdata, IntPtr sdlEvent)
		{
			var e = (SDL.SDL_Event*)sdlEvent;
			if (e->type is SDL.SDL_EventType.SDL_FINGERDOWN or SDL.SDL_EventType.SDL_FINGERMOTION
				or SDL.SDL_EventType.SDL_FINGERUP)
				((TouchWindow)GCHandle.FromIntPtr(userdata).Target).queued.Add(*e);

			// SDL ignores what a watch returns.
			return 1;
		}

		// SDL2-CS takes the watch as a delegate, which native code on iOS can call only through an entry that Mono's
		// ahead-of-time compiler makes for a method marked for it; .NET's own mark is UnmanagedCallersOnly, whose method
		// is passed as a function pointer.
		[DllImport("SDL2", CallingConvention = CallingConvention.Cdecl, EntryPoint = "SDL_AddEventWatch")]
		static extern unsafe void AddEventWatch(delegate* unmanaged[Cdecl]<IntPtr, IntPtr, int> watch, IntPtr userdata);

		[DllImport("SDL2", CallingConvention = CallingConvention.Cdecl, EntryPoint = "SDL_DelEventWatch")]
		static extern unsafe void DelEventWatch(delegate* unmanaged[Cdecl]<IntPtr, IntPtr, int> watch, IntPtr userdata);

		// iOS shows its keyboard while SDL takes text, and SDL moves the view up to keep the field clear of it.
		void ITextInput.Start(Rectangle field)
		{
			var unitsPerPoint = UnitsPerPoint;
			var corner = insets.ToWindowPoints(new float2(field.X, field.Y), unitsPerPoint);
			var rect = new SDL.SDL_Rect
			{
				x = (int)corner.X,
				y = (int)corner.Y,
				w = (int)(field.Width / unitsPerPoint),
				h = (int)(field.Height / unitsPerPoint)
			};

			SDL.SDL_SetTextInputRect(ref rect);
			SDL.SDL_StartTextInput();
		}

		void ITextInput.Stop() => SDL.SDL_StopTextInput();

		// UIKit's safe area, which the Metal layer draws the frame inside. It is read again once a frame, though the
		// UI keeps the layout it was given.
		void UpdateInsets()
		{
			insets = metal.SafeArea();
			var pixels = insets.InUnits(inner.NativeWindowScale);
			if (pixels == drawnInsets)
				return;

			drawnInsets = pixels;
			metal.SetWindowInsets(pixels.Left, pixels.Top, pixels.Right, pixels.Bottom);
		}

		// The engine's own SDL input counts the mouse's positions from the whole window's corner.
		sealed class MouseInSafeArea : IInputHandler
		{
			readonly TouchWindow window;
			readonly IInputHandler next;

			public MouseInSafeArea(TouchWindow window, IInputHandler next)
			{
				this.window = window;
				this.next = next;
			}

			public void OnMouseInput(MouseInput input)
			{
				var inside = window.EffectiveWindowSize;
				input.Location = window.insets.FromWindow(input.Location, window.UnitsPerPoint, inside);
				next.OnMouseInput(input);
			}

			public void ModifierKeys(Modifiers mods) => next.ModifierKeys(mods);
			public void OnKeyInput(KeyInput input) => next.OnKeyInput(input);
			public void OnTextInput(string text) => next.OnTextInput(text);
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

		public unsafe void Dispose()
		{
			DelEventWatch(&WatchFingers, GCHandle.ToIntPtr(self));
			self.Free();
			inner.Dispose();
		}
	}
}
