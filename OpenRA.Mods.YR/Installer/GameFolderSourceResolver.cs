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
	/// lists the folders to try after it. In both, <c>~</c> stands for the player's home folder.
	/// </summary>
	public class GameFolderSourceResolver : ISourceResolver
	{
		// The installer calls this in a task that nobody watches: an exception would leave its progress bar running for good.
		public string FindSourcePath(ModContent.ModSource modSource)
		{
			var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
			return Candidates(modSource.Type, home, Environment.GetEnvironmentVariable)
				.FirstOrDefault(folder => Directory.Exists(folder) && InstallerUtils.IsValidSourcePath(folder, modSource));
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

			// A relative path would depend on the folder the game was started in. The installer takes a path apart to ignore
			// its case, which fails at an empty part or at "..", so the paths are normalized.
			return folders
				.Select(folder => folder == "~" || folder.StartsWith("~/", StringComparison.Ordinal) ? home + folder[1..] : folder)
				.Where(Path.IsPathRooted)
				.Select(Path.GetFullPath);
		}
	}
}
