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
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using OpenRA.Primitives;
using OpenRA.Widgets;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The engine's SDL window on a Mac, which takes text only while it has the keyboard and a widget has the keyboard's
	/// focus, with SDL's caret on that widget; the graphics API stops SDL's text before the window is made. SDL 2 takes
	/// text from its start on a desktop, with its caret at the window's corner, where macOS may bring up its input
	/// method's UI whenever the window becomes key (D-262).
	/// </summary>
	sealed class DesktopWindow : SdlWindowWrapper, ITextInput
	{
		readonly FocusedFieldText fieldText;
		GCHandle self;

		public unsafe DesktopWindow(IPlatformWindow inner)
			: base(inner)
		{
			fieldText = new FocusedFieldText(this, () => Ui.KeyboardFocusWidget, () => Inner.HasInputFocus);
			self = GCHandle.Alloc(this);
			AddEventWatch(&WatchFocus, GCHandle.ToIntPtr(self));
		}

		public override void PumpInput(IInputHandler inputHandler)
		{
			Inner.PumpInput(inputHandler);

			// The frame's input may have moved the keyboard's focus, or the window may have lost or regained the keyboard.
			fieldText.Update();
		}

		// As the window takes the keyboard back, SDL starts any text that it was taking anew, with its caret at the
		// window's corner. Within one frame's input that goes unseen by the window's focus, which it has before and after.
		[UnmanagedCallersOnly(CallConvs = new[] { typeof(CallConvCdecl) })]
		static unsafe int WatchFocus(IntPtr userdata, IntPtr sdlEvent)
		{
			if (TakesTheKeyboardBack(in *(SDL.SDL_Event*)sdlEvent))
				((DesktopWindow)GCHandle.FromIntPtr(userdata).Target).fieldText.TakeTextAgain();

			// SDL ignores what a watch returns.
			return 1;
		}

		internal static bool TakesTheKeyboardBack(in SDL.SDL_Event e)
			=> e.type == SDL.SDL_EventType.SDL_WINDOWEVENT
				&& e.window.windowEvent == SDL.SDL_WindowEventID.SDL_WINDOWEVENT_FOCUS_GAINED;

		// A new scale moves a field's place in the window's points, though not in the UI's units.
		public override void SetScaleModifier(float scale)
		{
			base.SetScaleModifier(scale);
			fieldText.TakeTextAgain();
		}

		// A Mac's SDL keeps the caret's place on the text field of its own that it makes as it starts taking text, so the
		// place is given once that field is there, unlike on iOS (TouchWindow).
		void ITextInput.Start(Rectangle field)
		{
			SDL.SDL_StartTextInput();
			var rect = InPoints(field);
			SDL.SDL_SetTextInputRect(ref rect);
		}

		void ITextInput.Stop() => SDL.SDL_StopTextInput();

		public override unsafe void Dispose()
		{
			DelEventWatch(&WatchFocus, GCHandle.ToIntPtr(self));
			self.Free();
			base.Dispose();
		}
	}
}
