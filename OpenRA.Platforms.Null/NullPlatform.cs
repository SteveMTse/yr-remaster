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
	/// <summary>
	/// A platform without a window, a picture or a sound, for test maps. How long a tick lasts is still for the game's
	/// speed to say. Choose it with Game.Platform=Null.
	/// </summary>
	public sealed class NullPlatform : IPlatform
	{
		public IPlatformWindow CreateWindow(
			Size size, WindowMode windowMode, float scaleModifier, int vertexBatchSize, int indexBatchSize, int videoDisplay, GLProfile profile)
		{
			// When a platform fails, the engine goes on with another one. tools/testmaps tells by this line that it hasn't.
			Console.WriteLine("Using the Null platform: nothing is drawn or heard");
			return new NullWindow(size);
		}

		public ISoundEngine CreateSound(string device)
		{
			return new NullSoundEngine();
		}

		public IFont CreateFont(byte[] data)
		{
			return new NullFont();
		}
	}

	sealed class NullFont : IFont
	{
		public FontGlyph CreateGlyph(char c, int size, float deviceScale)
		{
			// No glyph at all: every text has no width, and there is nobody to read it.
			return default;
		}

		// A font without glyphs has none for any character, so a fallback never takes its place.
		public bool HasGlyph(char c) { return false; }

		public void Dispose() { }
	}
}
