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
using System.Globalization;
using System.IO;
using System.Linq;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Where the server writes a mod's saves, and the names of the saves that the game writes by itself: checkpoints
	/// and quick saves (D-416). The Load menu lists them all, newest first.
	/// </summary>
	public static class GameSaveFiles
	{
		public const string Extension = ".orasav";

		/// <summary>The folder of the mod's saves, where the server writes them and the Load menu finds them.</summary>
		public static string Folder(ModData modData)
		{
			var manifest = modData.Manifest;
			return Path.Combine(Platform.SupportDir, "Saves", manifest.Id, manifest.Metadata.Version);
		}

		/// <summary>
		/// A save's file name of the prefix and the moment, to the millisecond, so that two saves never share one. Names of
		/// one prefix sort as their moments do.
		/// </summary>
		public static string TimestampedName(string prefix, DateTime moment)
		{
			return prefix + moment.ToString("yyyy-MM-dd-HHmmss-fff", CultureInfo.InvariantCulture) + Extension;
		}

		/// <summary>
		/// The names, among those given, of the saves of the prefix to delete so that <paramref name="keep"/> of them are left,
		/// newest first by name. Other names are never among them.
		/// </summary>
		public static IEnumerable<string> BeyondTheNewest(IEnumerable<string> fileNames, string prefix, int keep)
		{
			return fileNames
				.Where(name => name.StartsWith(prefix, StringComparison.Ordinal) && name.EndsWith(Extension, StringComparison.Ordinal))
				.OrderByDescending(name => name, StringComparer.Ordinal)
				.Skip(Math.Max(keep, 0));
		}

		/// <summary>Deletes the saves of the prefix in the folder so that the newest <paramref name="keep"/> are left.</summary>
		public static void KeepTheNewest(string folder, string prefix, int keep)
		{
			if (!Directory.Exists(folder))
				return;

			var names = Directory.EnumerateFiles(folder, prefix + "*" + Extension).Select(Path.GetFileName);
			foreach (var name in BeyondTheNewest(names, prefix, keep).ToList())
				File.Delete(Path.Combine(folder, name));
		}
	}
}
