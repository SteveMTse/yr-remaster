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

using System.IO;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The files that let a single-player game outlive the iOS app (docs/design/ios-port.md): the save written as the app
	/// left the screen, and a mark that says the app may not have come back to it. iOS ends apps in the background
	/// without warning, so the main menu looks for the mark to offer the game (D-294).
	/// </summary>
	public sealed class InterruptedGame
	{
		/// <summary>The save's name, as the game asks the server to write it. The Load menu lists it with the player's own.</summary>
		public const string SaveFileName = "autosave.orasav";

		// Beside the save, in a name that the Load menu, which lists saves only, doesn't show.
		const string MarkFileName = "autosave.resume";

		readonly string folder;

		/// <summary>The files in the folder where the server writes the mod's saves.</summary>
		public InterruptedGame(string folder)
		{
			this.folder = folder;
		}

		public string SavePath => Path.Combine(folder, SaveFileName);

		string MarkPath => Path.Combine(folder, MarkFileName);

		/// <summary>The files of the given mod's saves, where the server writes them.</summary>
		public static InterruptedGame Of(ModData modData)
		{
			return new InterruptedGame(Path.Combine(Platform.SupportDir, "Saves", modData.Manifest.Id, modData.Manifest.Metadata.Version));
		}

		/// <summary>Records that the app left the screen with the saved game in it.</summary>
		public void Mark()
		{
			Directory.CreateDirectory(folder);
			File.WriteAllText(MarkPath, "");
		}

		/// <summary>
		/// Forgets the mark: the app came back to the game, which it still has, or the game is continued, or its save can't
		/// be.
		/// </summary>
		public void Clear()
		{
			// The server makes the folder with its first save, which may still be on its way, and File.Delete fails in a
			// folder that isn't there.
			if (File.Exists(MarkPath))
				File.Delete(MarkPath);
		}

		/// <summary>
		/// The save that waits to be continued, or null if nothing is marked or the save has gone. The mark stays until
		/// the game is continued or the save forgotten, which <see cref="Clear"/> does, or until a later game replaces both.
		/// </summary>
		public string Peek()
		{
			return File.Exists(MarkPath) && File.Exists(SavePath) ? SavePath : null;
		}
	}
}
