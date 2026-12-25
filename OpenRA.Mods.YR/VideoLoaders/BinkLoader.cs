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

using System.IO;
using OpenRA.Mods.YR.FileFormats.Bink;
using OpenRA.Video;

namespace OpenRA.Mods.YR.VideoLoaders
{
	/// <summary>Plays the Bink 1 films of revisions f to i (D-230, D-232), and declines any other stream.</summary>
	public class BinkLoader : IVideoLoader
	{
		public bool TryParseVideo(Stream s, bool useFramePadding, out IVideo video)
		{
			video = null;
			var start = s.Position;
			if (!BinkHeader.TryRead(s, out var header))
				return false;

			video = new BinkVideo(s, start, header, useFramePadding);
			return true;
		}
	}
}
