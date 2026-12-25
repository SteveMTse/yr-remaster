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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// A single-player game that iOS ended the app with in the background, whose save the main menu offers to continue
	/// (D-294).
	/// </summary>
	public sealed class WaitingGame
	{
		public readonly string SavePath;
		public readonly MapPreview Map;

		public WaitingGame(string savePath, MapPreview map)
		{
			SavePath = savePath;
			Map = map;
		}

		/// <summary>A mission's, as the missions' browser lists its map, rather than a skirmish's.</summary>
		public bool IsMission => Map.Visibility.HasFlag(MapVisibility.MissionSelector);
	}
}
