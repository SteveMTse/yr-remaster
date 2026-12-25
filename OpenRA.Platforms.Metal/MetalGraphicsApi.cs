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
using System.IO;
using OpenRA.Platforms.Default;
using OpenRA.Primitives;
using SDL2;

namespace OpenRA.Platforms.Metal
{
	// Prepares the SDL2 window for Metal and makes the Metal graphics context.
	sealed class MetalGraphicsApi : ISdl2GraphicsApi
	{
		public SDL.SDL_WindowFlags WindowFlag => SDL.SDL_WindowFlags.SDL_WINDOW_METAL;

		public GLProfile Profile => GLProfile.Automatic;

		// Metal has no OpenGL profile, so the display settings grey out the choice.
		public GLProfile[] SupportedProfiles => Array.Empty<GLProfile>();

		// SDL 2 turns a trackpad's glide off for the whole app as it starts, and AppKit reads that setting as the
		// app's first scroll comes, which may be while SDL makes the window, so a Mac turns the glide back on before
		// SDL starts (D-266).
		public void Initialize()
		{
			if (OperatingSystem.IsMacOS())
				NativeMethods.AllowTrackpadGlides();
		}

		// SDL 2 takes text from the start of its video on a desktop, and a Mac's window that became key while it did would
		// bring up macOS's input UI at once, so a Mac's window takes text only while a widget has the keyboard's focus
		// (D-262).
		public void SetWindowAttributes()
		{
			if (OperatingSystem.IsMacOS())
				SDL.SDL_StopTextInput();
		}

		public Size GetDrawableSize(IntPtr sdlWindow)
		{
			SDL.SDL_Metal_GetDrawableSize(sdlWindow, out var width, out var height);
			return new Size(width, height);
		}

		// The batch sizes are unused: they size the OpenGL render thread's queues, and Metal has no render thread.
		public IGraphicsContext CreateContext(IPlatformWindow window, IntPtr sdlWindow, int vertexBatchSize, int indexBatchSize)
		{
			var view = SDL.SDL_Metal_CreateView(sdlWindow);
			if (view == IntPtr.Zero)
				throw new InvalidOperationException($"SDL could not create a Metal view: {SDL.SDL_GetError()}");

			try
			{
				return new MetalGraphicsContext(window, view, Path.Combine(Platform.BinDir, "yrmetal"));
			}
			catch
			{
				SDL.SDL_Metal_DestroyView(view);
				throw;
			}
		}
	}
}
