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
using OpenRA.Platforms.Default;
using OpenRA.Primitives;

namespace OpenRA.Platforms.Metal
{
	// Renders through Metal in the default platform's SDL2 window, sharing its sound and fonts.
	public sealed class MetalPlatform : IPlatform
	{
		readonly DefaultPlatform defaultPlatform = new();

		public IPlatformWindow CreateWindow(Size size, WindowMode windowMode, float scaleModifier,
			int vertexBatchSize, int indexBatchSize, int videoDisplay, GLProfile profile)
		{
			var window = DefaultPlatform.CreateSdl2Window(size, windowMode, scaleModifier, vertexBatchSize,
				indexBatchSize, videoDisplay, new MetalGraphicsApi());

			// On a Mac, whose graphics API stops SDL's text before the window is made, the window takes text only for the
			// widget that has the keyboard's focus (D-262); iOS has a touch screen for its pointer (touch-input.md).
			return OperatingSystem.IsMacOS() ? new DesktopWindow(window) : new TouchWindow(window);
		}

		public ISoundEngine CreateSound(string device) => defaultPlatform.CreateSound(device);

		public IFont CreateFont(byte[] data) => defaultPlatform.CreateFont(data);
	}
}
