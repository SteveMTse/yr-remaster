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
using System.Runtime.InteropServices;
using OpenRA.Primitives;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	/// <summary>
	/// The engine's SDL window with what an Apple platform's window adds to it: each member that a window of ours leaves
	/// alone is handed on as it is.
	/// </summary>
	abstract class SdlWindowWrapper : IPlatformWindow
	{
		protected readonly IPlatformWindow Inner;

		protected SdlWindowWrapper(IPlatformWindow inner)
		{
			Inner = inner;
		}

		public IGraphicsContext Context => Inner.Context;
		public Size NativeWindowSize => Inner.NativeWindowSize;
		public Size EffectiveWindowSize => Inner.EffectiveWindowSize;
		public float NativeWindowScale => Inner.NativeWindowScale;
		public float EffectiveWindowScale => Inner.EffectiveWindowScale;
		public Size SurfaceSize => Inner.SurfaceSize;
		public virtual Rectangle SafeArea => Inner.SafeArea;
		public int DisplayCount => Inner.DisplayCount;
		public int CurrentDisplay => Inner.CurrentDisplay;
		public bool HasInputFocus => Inner.HasInputFocus;
		public bool IsSuspended => Inner.IsSuspended;
		public GLProfile GLProfile => Inner.GLProfile;
		public GLProfile[] SupportedGLProfiles => Inner.SupportedGLProfiles;

		public event Action<float, float, float, float> OnWindowScaleChanged
		{
			add => Inner.OnWindowScaleChanged += value;
			remove => Inner.OnWindowScaleChanged -= value;
		}

		public abstract void PumpInput(IInputHandler inputHandler);

		public string GetClipboardText() => Inner.GetClipboardText();
		public bool SetClipboardText(string text) => Inner.SetClipboardText(text);
		public void GrabWindowMouseFocus() => Inner.GrabWindowMouseFocus();
		public void ReleaseWindowMouseFocus() => Inner.ReleaseWindowMouseFocus();
		public IHardwareCursor CreateHardwareCursor(string name, Size size, byte[] data, int2 hotspot, bool pixelDouble)
			=> Inner.CreateHardwareCursor(name, size, data, hotspot, pixelDouble);
		public void SetHardwareCursor(IHardwareCursor cursor) => Inner.SetHardwareCursor(cursor);
		public void SetWindowTitle(string title) => Inner.SetWindowTitle(title);
		public void SetRelativeMouseMode(bool mode) => Inner.SetRelativeMouseMode(mode);
		public virtual void SetScaleModifier(float scale) => Inner.SetScaleModifier(scale);
		public virtual void Dispose() => Inner.Dispose();

		/// <summary>The UI's units to one of the window's points, which the UI's scale sets.</summary>
		protected float UnitsPerPoint => (float)Inner.EffectiveWindowSize.Width / Inner.NativeWindowSize.Width;

		/// <summary>The modifier keys held, as the engine's own SDL input reads them.</summary>
		protected static Modifiers ModifiersHeld()
		{
			var raw = (int)SDL.SDL_GetModState();
			return ((raw & (int)SDL.SDL_Keymod.KMOD_ALT) != 0 ? Modifiers.Alt : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_CTRL) != 0 ? Modifiers.Ctrl : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_LGUI) != 0 ? Modifiers.Meta : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_RGUI) != 0 ? Modifiers.Meta : 0)
				| ((raw & (int)SDL.SDL_Keymod.KMOD_SHIFT) != 0 ? Modifiers.Shift : 0);
		}

		/// <summary>A field's bounds in the window's points, where SDL places the system's text UI.</summary>
		protected SDL.SDL_Rect InPoints(Rectangle field)
			=> InPoints(field, Inner.EffectiveWindowSize, Inner.NativeWindowSize);

		/// <summary>
		/// A field's bounds, in the UI's units, in the window's points, which the UI's scale makes differ; parts of a
		/// point are dropped.
		/// </summary>
		internal static SDL.SDL_Rect InPoints(Rectangle field, Size effectiveWindowSize, Size nativeWindowSize)
		{
			var units = effectiveWindowSize.Width;
			var points = nativeWindowSize.Width;
			return new SDL.SDL_Rect
			{
				x = ToPoints(field.X, units, points),
				y = ToPoints(field.Y, units, points),
				w = ToPoints(field.Width, units, points),
				h = ToPoints(field.Height, units, points)
			};

			// Multiplied before it is divided, in whole numbers: a float's ratio of units to points put some fields a point
			// off.
			static int ToPoints(int length, int units, int points) => length * points / units;
		}

		// SDL2-CS takes a watch as a delegate, which native code on iOS can call only through an entry that Mono's
		// ahead-of-time compiler makes for a method marked for it; .NET's own mark is UnmanagedCallersOnly, whose method
		// is passed as a function pointer.
		[DllImport("SDL2", CallingConvention = CallingConvention.Cdecl, EntryPoint = "SDL_AddEventWatch")]
		protected static extern unsafe void AddEventWatch(
			delegate* unmanaged[Cdecl]<IntPtr, IntPtr, int> watch, IntPtr userdata);

		[DllImport("SDL2", CallingConvention = CallingConvention.Cdecl, EntryPoint = "SDL_DelEventWatch")]
		protected static extern unsafe void DelEventWatch(
			delegate* unmanaged[Cdecl]<IntPtr, IntPtr, int> watch, IntPtr userdata);
	}
}
