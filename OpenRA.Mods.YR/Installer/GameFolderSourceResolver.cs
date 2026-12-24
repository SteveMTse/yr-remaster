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
using System.Collections.Generic;
using System.IO;
using System.Linq;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Installer;

namespace OpenRA.Mods.YR.Installer
{
	/// <summary>
	/// Finds the player's copy of the game in a folder, where no registry tells where it was installed. Below a source's
	/// <c>Type: GameFolder</c>, <c>Variable</c> names an environment variable that may hold the folder, and <c>Folders</c>
	/// lists the folders to try after it. In both, <c>~</c> stands for the player's home folder. Where none holds the
	/// game and the host has a way to them, the player is asked for the folder (D-289): once for each such source, as the
	/// engine asks a mod's sources in turn.
	/// </summary>
	public class GameFolderSourceResolver : ISourceResolver
	{
		readonly IFolderAccess folderAccess;

		public GameFolderSourceResolver()
			: this(FolderAccess.Current) { }

		/// <summary>A resolver that asks the player for the folder through <paramref name="folderAccess"/>, unless null.</summary>
		public GameFolderSourceResolver(IFolderAccess folderAccess)
		{
			this.folderAccess = folderAccess;
		}

		// The installer calls this in a task that nobody watches: an exception would leave its progress bar running for good.
		// The task is also what lets the player be asked, as the game goes on drawing its screen.
		public string FindSourcePath(ModContent.ModSource modSource)
		{
			var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
			return Candidates(modSource.Type, home, Environment.GetEnvironmentVariable)
				.FirstOrDefault(folder => HoldsTheGame(folder, modSource)) ?? AskForFolder(modSource);
		}

		static bool HoldsTheGame(string folder, ModContent.ModSource modSource)
		{
			return Directory.Exists(folder) && InstallerUtils.IsValidSourcePath(folder, modSource);
		}

		// The folder that the player chooses, if it holds the game. The ID files are downloaded first, where they are only in
		// the cloud, since the check reads them whole.
		string AskForFolder(ModContent.ModSource modSource)
		{
			if (folderAccess == null)
				return null;

			try
			{
				var folder = folderAccess.AskForFolder();
				if (folder == null)
				{
					Log.Write("install", "The player gave no folder.");
					return null;
				}

				// The ID files' downloads may take long, with no more on the screen than that the installer searches.
				Log.Write("install", $"Looking for {modSource.Title} in {folder}.");
				if (modSource.IDFiles != null)
				{
					foreach (var idFile in modSource.IDFiles.Nodes)
						FolderAccess.Fetch(folderAccess, Path.Combine(folder, idFile.Key));
				}

				if (HoldsTheGame(folder, modSource))
					return folder;

				Log.Write("install", $"{folder} doesn't hold {modSource.Title}.");
				return null;
			}
			catch (Exception e)
			{
				// Whatever the host throws ends here, a native library's missing function among it (see FindSourcePath).
				Log.Write("install", $"The player's folder can't be asked for or read: {e}");
				return null;
			}
		}

		public Availability GetAvailability()
		{
			return Availability.DigitalInstall;
		}

		/// <summary>The folders to try, in order, whether they exist or not.</summary>
		public static IEnumerable<string> Candidates(MiniYaml type, string home, Func<string, string> environment)
		{
			var variable = type.NodeWithKeyOrDefault("Variable")?.Value.Value;
			var folders = FieldLoader.GetValue<string[]>("Folders", type.NodeWithKeyOrDefault("Folders")?.Value.Value);
			if (variable != null)
				folders = folders.Prepend(environment(variable) ?? "").ToArray();

			// A relative path would depend on the folder the game was started in. The others are normalized, as the
			// installer's log shows them.
			return folders
				.Select(folder => folder == "~" || folder.StartsWith("~/", StringComparison.Ordinal) ? home + folder[1..] : folder)
				.Where(Path.IsPathRooted)
				.Select(Path.GetFullPath);
		}
	}
}
