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
using System.Text;
using OpenRA.Mods.YR.Installer;

namespace OpenRA.Ios
{
	// The Files app, where the player keeps the folder of their copy of the game: the content installer asks for the folder
	// there, and has its files downloaded where they are only in iCloud Drive (D-289).
	sealed class FilesAppFolders : IFolderAccess
	{
		// Darwin's longest path, with its NUL.
		const int PathCapacity = 1024;

		const int Picked = 0;
		const int Cancelled = 1;

		public string AskForFolder()
		{
			var path = new byte[PathCapacity];
			var result = Services.PickFolder(path, path.Length);
			if (result == Picked)
				return Encoding.UTF8.GetString(path, 0, Array.IndexOf(path, (byte)0));

			if (result != Cancelled)
				Log.Write("install", $"The Files app's folder picker can't be shown: error {result}.");

			return null;
		}

		public void Download(string path)
		{
			var result = Services.Download(path);
			if (result != 0)
				throw new IOException($"{path} can't be downloaded: error {result}.");
		}
	}
}
