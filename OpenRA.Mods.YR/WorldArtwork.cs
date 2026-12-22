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

namespace OpenRA.Mods.YR
{
	[Desc("The styles of larger artwork that a player can have the world drawn with, in place of the game's own.")]
	public class WorldArtwork : IGlobalModData
	{
		/// <summary>The value of the setting for the game's own artwork.</summary>
		public const string Classic = "classic";

		[Desc("How many times as wide and as high as the game's own files the larger ones are. Must be a power of two.")]
		public readonly int Resolution = 1;

		[Desc("For each style, what its files have at the end of their names, before the extension.",
			"A style without a file of its own takes the file of the next ending. The first style that has files is the default.")]
		public readonly Dictionary<string, string[]> Styles = new();

		readonly HashSet<string> reported = new();
		List<string> offered;

		/// <summary>The styles that have files of their own, in the order in which the mod names them.</summary>
		public IReadOnlyList<string> Offered(FileSystem.FileSystem files)
		{
			// Mods mount their packages once, so what they hold doesn't change.
			return offered ??= OfferedBy(files.MountedPackages.SelectMany(package => package.Contents)).ToList();
		}

		/// <summary>The larger files to draw the world with, or null to draw it with the game's own.</summary>
		public LargerArtwork Selected(FileSystem.FileSystem files)
		{
			// Without a renderer nobody looks at the world, and what the lint checks must not depend on a player's settings.
			if (Game.Renderer == null)
				return null;

			var style = Choose(Game.Settings.Graphics.WorldArtwork, Offered(files));
			return style == null ? null : new LargerArtwork(Resolution, Styles[style], files.Exists, Report);
		}

		/// <summary>The style that a player who chose <paramref name="setting"/> sees, or null for the game's own artwork.</summary>
		public static string Choose(string setting, IReadOnlyList<string> offered)
		{
			if (setting == Classic || offered.Count == 0)
				return null;

			return offered.Contains(setting) ? setting : offered[0];
		}

		public IEnumerable<string> OfferedBy(IEnumerable<string> filenames)
		{
			var endings = filenames.Select(LargerArtwork.EndingOf).ToHashSet();
			return Styles.Where(style => endings.Contains(style.Value[0])).Select(style => style.Key);
		}

		void Report(string filename)
		{
			if (reported.Add(filename))
				Log.Write("debug", $"{filename} has no larger artwork.");
		}
	}

	/// <summary>The larger files of one style.</summary>
	public class LargerArtwork
	{
		// Stands before the ending of a larger file's name, such as gi@2x.shp, and in no name of the game's own.
		const char Mark = '@';

		/// <summary>How many times as wide and as high as the game's own files these are.</summary>
		public readonly int Resolution;

		readonly string[] endings;
		readonly Func<string, bool> exists;
		readonly Action<string> onMissing;

		public LargerArtwork(int resolution, string[] endings, Func<string, bool> exists, Action<string> onMissing)
		{
			Resolution = resolution;
			this.endings = endings;
			this.exists = exists;
			this.onMissing = onMissing;
		}

		/// <summary>The larger file for one of the game's own, or null where there is none.</summary>
		public string Find(string filename)
		{
			// The larger files are in a package of their own, so the one that a sequence takes its file from doesn't count.
			var name = filename[(filename.IndexOf('|') + 1)..];
			var stem = Path.GetFileNameWithoutExtension(name);
			var extension = Path.GetExtension(name);
			var found = endings.Select(ending => stem + ending + extension).FirstOrDefault(exists);
			if (found == null)
				onMissing(filename);

			return found;
		}

		/// <summary>What <paramref name="filename"/> has at the end of its name if it is a larger file, or null.</summary>
		public static string EndingOf(string filename)
		{
			var stem = Path.GetFileNameWithoutExtension(filename);
			var mark = stem.LastIndexOf(Mark);
			return mark < 0 ? null : stem[mark..];
		}
	}
}
