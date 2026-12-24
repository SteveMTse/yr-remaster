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
	/// The save that the app's start resumes (Traits.ResumableGame), until a world of its map has loaded it. The line that
	/// it gives then goes to debug.log, which every start writes anew, so that the device test can tell a start that
	/// resumed the game from one that didn't, and read how long the restore took (docs/design/ios-port.md).
	/// </summary>
	public sealed class PendingResume
	{
		string savePath;
		string mapUid;

		/// <summary>Remembers the save that is being resumed and its map's UID, in place of any other.</summary>
		public void Start(string savePath, string mapUid)
		{
			this.savePath = savePath;
			this.mapUid = mapUid;
		}

		/// <summary>
		/// The line to log as a save of the map with <paramref name="loadedMapUid"/> has loaded, at the game's
		/// <paramref name="tick"/>, if it is the save being resumed; otherwise null. The save is forgotten once its line
		/// has been given.
		/// </summary>
		public string Loaded(string loadedMapUid, int tick, long millisecondsSinceStart)
		{
			if (savePath == null || loadedMapUid != mapUid)
				return null;

			var line = FormattableString.Invariant(
				$"The interrupted game's save {savePath} is resumed at tick {tick}, {millisecondsSinceStart} ms after the app's start.");
			savePath = null;
			mapUid = null;
			return line;
		}
	}
}
