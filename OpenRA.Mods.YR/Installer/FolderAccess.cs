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

namespace OpenRA.Mods.YR.Installer
{
	/// <summary>
	/// The way to the folders that the player gives the game, on a platform that lets an app read no others: on iOS, the
	/// Files app's (D-289).
	/// </summary>
	public interface IFolderAccess
	{
		/// <summary>
		/// Asks the player for a folder and waits for the answer: the folder's path, or null when the player cancels or the
		/// platform can't ask. As it waits for the player, the game's own thread never calls it.
		/// </summary>
		string AskForFolder();

		/// <summary>
		/// Waits until the contents of the file at <paramref name="path"/> are on the device, downloading them where they
		/// are only in the cloud. Throws an <see cref="System.IO.IOException"/> when they can't be.
		/// </summary>
		void Download(string path);
	}

	/// <summary>The host's <see cref="IFolderAccess"/>, for the content installer.</summary>
	public static class FolderAccess
	{
		/// <summary>Set by the host before the game starts. Null where the installer's own folders can be read (D-241).</summary>
		public static IFolderAccess Current { get; set; }
	}
}
