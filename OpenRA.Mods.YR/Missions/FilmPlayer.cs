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
using OpenRA.FileSystem;
using OpenRA.Mods.Common.Scripting;
using OpenRA.Mods.YR.FileFormats.Bink;
using OpenRA.Video;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Hands a mission's films to the engine's players, each only once it is sure to play to its end. Those players move
	/// a film on only as they draw it, and the full-screen one holds the game until its film ends: a film nothing draws,
	/// or one nobody can read, would hold the game for ever (docs/design/bink-films.md).
	/// </summary>
	public static class FilmPlayer
	{
		/// <summary>
		/// The file of a film that a mission's action names as the game's list of films does. The engine finds a file in
		/// an archive by the name its list of known names gives, case included, and that list spells films in lower case;
		/// the game itself takes any case (D-235).
		/// </summary>
		public static string FileOf(string film) => film.ToLowerInvariant() + ".bik";

		/// <summary>
		/// Whether <paramref name="file"/> plays to its end: the game's window shows pictures, which a minimized one and
		/// the test maps' headless platform don't, and the mounted packages hold a film the Bink loader reads.
		/// </summary>
		public static bool CanPlay(string file)
		{
			return Game.Renderer != null && !Game.Renderer.WindowIsSuspended && IsReadable(Game.ModData.DefaultFileSystem, file);
		}

		/// <summary>Whether <paramref name="files"/> hold <paramref name="file"/>, with a header the Bink loader takes.</summary>
		public static bool IsReadable(IReadOnlyFileSystem files, string file)
		{
			if (!files.TryOpen(file, out var stream))
				return false;

			using (stream)
				return BinkHeader.TryRead(stream, out _);
		}

		/// <summary>
		/// Plays <paramref name="files"/> full screen one after the other, the game held, and calls
		/// <paramref name="after"/> once they have played. A film that can't play is passed over.
		/// </summary>
		public static void PlayFullscreen(World world, IReadOnlyList<string> files, Action after)
		{
			PlayFullscreen(world, files, 0, after);
		}

		/// <summary>Loads <paramref name="file"/> as the engine's players do; null if it can't be read.</summary>
		public static IVideo Load(string file)
		{
			try
			{
				return VideoLoader.GetVideo(Game.ModData.DefaultFileSystem.Open(file), true, Game.ModData.VideoLoaders);
			}
			catch (Exception e) when (e is IOException || e is InvalidDataException)
			{
				Log.Write("debug", $"A film couldn't be loaded: {e.Message}");
				return null;
			}
		}

		static void PlayFullscreen(World world, IReadOnlyList<string> files, int next, Action after)
		{
			while (next < files.Count && !CanPlay(files[next]))
				next++;

			if (next == files.Count)
				after();
			else
				Media.PlayFMVFullscreen(world, files[next], () => PlayFullscreen(world, files, next + 1, after));
		}
	}
}
