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

namespace OpenRA.Mods.YR
{
	// Pictures of the screen, for the test tools. The engine encodes a picture on a worker thread, which takes seconds for
	// a large window, and writes its file in one go when done.
	public static class ScreenPictures
	{
		const int PollDelay = 250;

		// Saves the frame the game drew last to `path`.
		public static void Save(string path)
		{
			Directory.CreateDirectory(Path.GetDirectoryName(path));

			// A file left by an earlier run would pass for this one.
			File.Delete(path);
			Game.Renderer.SaveScreenshot(path);
		}

		// Saves the frame as Save does, and calls `written` from the game's loop once the file is there.
		public static void Save(string path, Action written)
		{
			Save(path);
			WhenWritten(path, written);
		}

		static void WhenWritten(string path, Action written)
		{
			if (File.Exists(path))
				written();
			else
				Game.RunAfterDelay(PollDelay, () => WhenWritten(path, written));
		}
	}
}
