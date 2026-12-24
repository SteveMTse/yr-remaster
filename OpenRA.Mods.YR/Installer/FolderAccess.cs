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
using System.Linq;
using FS = OpenRA.FileSystem.FileSystem;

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
		/// are only in the cloud, also for a file that the folder shows as a hidden stand-in until then. A path with no file
		/// is no error where only the file system answers for it, though a cloud's provider may answer with an error of its
		/// own. Throws an <see cref="IOException"/> when the contents can't be downloaded.
		/// </summary>
		void Download(string path);
	}

	/// <summary>The host's <see cref="IFolderAccess"/>, for the content installer.</summary>
	public static class FolderAccess
	{
		// The end of the name of iCloud Drive's hidden stand-in, ".<name>.icloud", for a file that is only in the cloud.
		const string StandInEnd = ".icloud";

		/// <summary>Set by the host before the game starts. Null where the installer's own folders can be read (D-241).</summary>
		public static IFolderAccess Current { get; set; }

		/// <summary>
		/// The file at <paramref name="path"/>, by its name in any case, with its contents downloaded through
		/// <paramref name="access"/> unless that is null; or null when the folder has no such file.
		/// </summary>
		public static string Fetch(IFolderAccess access, string path)
		{
			var found = FS.ResolveCaseInsensitivePath(path);
			if (access == null)
				return found;

			access.Download(found ?? FileInTheCloud(path) ?? path);
			return found ?? FS.ResolveCaseInsensitivePath(path);
		}

		// iCloud Drive may show a file that is only in the cloud as a hidden stand-in until it is downloaded, and downloads it
		// by its own name, in the stand-in's case: on an iPhone's disk, which minds case, a name in another case is no file.
		static string FileInTheCloud(string path)
		{
			var folder = FS.ResolveCaseInsensitivePath(Path.GetDirectoryName(path));
			if (folder == null)
				return null;

			var standIn = "." + Path.GetFileName(path) + StandInEnd;
			var name = Directory.EnumerateFiles(folder)
				.Select(Path.GetFileName)
				.FirstOrDefault(entry => entry.Equals(standIn, StringComparison.OrdinalIgnoreCase));

			return name == null ? null : Path.Combine(folder, name[1..^StandInEnd.Length]);
		}
	}
}
