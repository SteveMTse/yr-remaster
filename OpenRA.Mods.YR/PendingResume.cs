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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The save that the main menu's Continue started to load (Traits.ResumableGame, D-294), until a world of its map
	/// has loaded it. The lines that it gives go to debug.log, which every start writes anew, so that the device test
	/// can tell a Continue that resumed the game from one that didn't or hadn't finished, and read how long the restore
	/// took (docs/design/ios-port.md).
	/// </summary>
	public sealed class PendingResume
	{
		string savePath;
		string mapUid;
		long startedAt;

		/// <summary>
		/// Remembers the save that is being resumed, its map's UID and when its load began, in place of any other,
		/// and gives the line to log for it.
		/// </summary>
		public string Start(string savePath, string mapUid, long millisecondsSinceStart)
		{
			this.savePath = savePath;
			this.mapUid = mapUid;
			startedAt = millisecondsSinceStart;
			return FormattableString.Invariant(
				$"The interrupted game's save {savePath} is being resumed, {millisecondsSinceStart} ms after the engine's start.");
		}

		/// <summary>
		/// The line to log as a save of the map with <paramref name="loadedMapUid"/> has loaded, at the game's
		/// <paramref name="tick"/>, if it is the save being resumed; otherwise null. The save is forgotten once its
		/// line has been given.
		/// </summary>
		public string Loaded(string loadedMapUid, int tick, long millisecondsSinceStart)
		{
			if (savePath == null || loadedMapUid != mapUid)
				return null;

			var times = FormattableString.Invariant(
				$"{millisecondsSinceStart} ms after the engine's start and {millisecondsSinceStart - startedAt} ms after its load began");
			var line = FormattableString.Invariant($"The interrupted game's save {savePath} is resumed at tick {tick}, {times}.");
			Forget();
			return line;
		}

		/// <summary>Forgets the save being resumed, whose load ended without it, as when the menu is back.</summary>
		public void Forget()
		{
			savePath = null;
			mapUid = null;
		}
	}
}
