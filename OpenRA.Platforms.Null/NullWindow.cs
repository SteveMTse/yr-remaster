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

namespace OpenRA.Platforms.Null
{
	sealed class NullWindow : IPlatformWindow
	{
		sealed class NullCursor : IHardwareCursor
		{
			public void Dispose() { }
		}

		public NullWindow(Size size)
		{
			NativeWindowSize = size;
		}

		public IGraphicsContext Context { get; } = new NullGraphicsContext();

		public Size NativeWindowSize { get; }
		public Size EffectiveWindowSize => NativeWindowSize;
		public Size SurfaceSize => NativeWindowSize;
		public Rectangle SafeArea => new(int2.Zero, NativeWindowSize);
		public float NativeWindowScale => 1;
		public float EffectiveWindowScale => 1;
		public int DisplayCount => 1;
		public int CurrentDisplay => 0;
		public bool HasInputFocus => true;

		// The game draws at least one frame a tick, except in a window that is minimized.
		public bool IsSuspended => true;

		public GLProfile GLProfile => GLProfile.Automatic;
		public GLProfile[] SupportedGLProfiles => new[] { GLProfile.Automatic };

		public event Action<float, float, float, float> OnWindowScaleChanged
		{
			add { }
			remove { }
		}

		public IHardwareCursor CreateHardwareCursor(string name, Size size, byte[] data, int2 hotspot, bool pixelDouble)
		{
			return new NullCursor();
		}

		public string GetClipboardText() { return ""; }
		public bool SetClipboardText(string text) { return false; }

		public void PumpInput(IInputHandler inputHandler) { }
		public void GrabWindowMouseFocus() { }
		public void ReleaseWindowMouseFocus() { }
		public void SetHardwareCursor(IHardwareCursor cursor) { }
		public void SetWindowTitle(string title) { }
		public void SetRelativeMouseMode(bool mode) { }
		public void SetScaleModifier(float scale) { }
		public void Dispose() { }
	}
}
