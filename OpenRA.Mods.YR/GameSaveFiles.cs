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
using System.Text;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Where the server writes a mod's saves, and the names of the saves that the game writes by itself: checkpoints
	/// and quick saves (D-416). The Load menu lists them all, newest first.
	/// </summary>
	public static class GameSaveFiles
	{
		public const string Extension = ".orasav";

		const string MomentFormat = "yyyy-MM-dd-HHmmss-fff";

		// Enough to tell maps apart in the Load menu, and far within a file name's limit with the moment after it.
		const int MaxTitleLength = 40;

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
			return prefix + moment.ToString(MomentFormat, CultureInfo.InvariantCulture) + Extension;
		}

		/// <summary>
		/// The prefix of one map's saves: the ASCII letters and digits of its title, each run of other characters made one dash,
		/// after <paramref name="prefix"/>, so that a game prunes only its own map's checkpoints.
		/// </summary>
		public static string MapPrefix(string prefix, string mapTitle)
		{
			var words = new List<string>();
			var word = new StringBuilder();
			foreach (var c in mapTitle)
			{
				if (c < 128 && char.IsLetterOrDigit(c))
					word.Append(c);
				else if (word.Length > 0)
				{
					words.Add(word.ToString());
					word.Clear();
				}
			}

			if (word.Length > 0)
				words.Add(word.ToString());

			var title = string.Join("-", words);
			if (title.Length > MaxTitleLength)
				title = title[..MaxTitleLength].TrimEnd('-');

			return title.Length == 0 ? prefix : prefix + title + "-";
		}

		/// <summary>
		/// The names, among those given, of the saves of the prefix to delete so that <paramref name="keep"/> of them are left,
		/// newest first by name. Other names, those of another map whose prefix starts with this one among them, are never
		/// among them: only the moment may follow the prefix.
		/// </summary>
		public static IEnumerable<string> BeyondTheNewest(IEnumerable<string> fileNames, string prefix, int keep)
		{
			return fileNames
				.Where(name => IsTimestamped(name, prefix))
				.OrderByDescending(name => name, StringComparer.Ordinal)
				.Skip(Math.Max(keep, 0));
		}

		static bool IsTimestamped(string name, string prefix)
		{
			if (name.Length < prefix.Length + Extension.Length || !name.StartsWith(prefix, StringComparison.Ordinal)
				|| !name.EndsWith(Extension, StringComparison.Ordinal))
				return false;

			var moment = name.Substring(prefix.Length, name.Length - prefix.Length - Extension.Length);
			return DateTime.TryParseExact(moment, MomentFormat, CultureInfo.InvariantCulture, DateTimeStyles.None, out _);
		}

		/// <summary>
		/// Deletes the saves of the prefix in the folder so that the newest <paramref name="keep"/> are left. A file that
		/// can't be read or deleted stays, and is logged: pruning must never end the game.
		/// </summary>
		public static void KeepTheNewest(string folder, string prefix, int keep)
		{
			List<string> old;
			try
			{
				if (!Directory.Exists(folder))
					return;

				var names = Directory.EnumerateFiles(folder, prefix + "*" + Extension).Select(Path.GetFileName);
				old = BeyondTheNewest(names, prefix, keep).ToList();
			}
			catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
			{
				Log.Write("debug", $"The saves in {folder} couldn't be listed: {e.Message}");
				return;
			}

			foreach (var name in old)
			{
				try
				{
					File.Delete(Path.Combine(folder, name));
				}
				catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
				{
					Log.Write("debug", $"The old save {name} was left: {e.Message}");
				}
			}
		}
	}
}
