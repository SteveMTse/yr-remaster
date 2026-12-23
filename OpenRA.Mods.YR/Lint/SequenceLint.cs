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
using System.Linq;
using OpenRA.Graphics;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// How a lint that checks actors against the sequences they name runs: as a mod pass and a map pass, not as a sequences
	/// pass. The engine runs each sequences pass with the mod's rules once for each tileset, though a tileset picks only
	/// the sequences' files, not their names; and, for a map with sequences and rules, weapons or voices of its own, again
	/// with the mod's rules. So each of a sequences pass's findings would come once for each tileset, and a map's own
	/// actors would never be checked against the sequences that the map plays with. Instead, the mod's rules are checked
	/// once, against the mod's sequences; and, for a map with actor rules or sequences of its own, the map's rules against
	/// the map's sequences.
	/// </summary>
	static class SequenceLint
	{
		/// <summary>The mod's tilesets, in ordinal order.</summary>
		public static string[] Tilesets(ModData modData)
		{
			return modData.DefaultTerrainInfo.Keys.OrderBy(tileset => tileset, StringComparer.Ordinal).ToArray();
		}

		/// <summary>
		/// The mod's sequences, built for its first tileset, for the caller to dispose. Every tileset has the same images
		/// and sequences: the engine's <c>SequenceSet.Load</c> reads them from the mod's YAML alone, and the loaders'
		/// <c>ParseSequences</c> keeps every one or fails the whole set. Only their files, and so their frames, differ. So
		/// a check may rely on these sequences' names, but not on their files or frames.
		/// </summary>
		public static SequenceSet ModSequences(ModData modData)
		{
			return new SequenceSet(modData.DefaultFileSystem, modData, Tilesets(modData)[0], null);
		}

		/// <summary>
		/// Whether <paramref name="map"/> has actor rules or sequences of its own. One that has neither plays with the mod's
		/// actors and sequences, which the mod pass checks. A map's own weapons and voices don't count, as these lints read
		/// actors alone.
		/// </summary>
		public static bool HasOwnActorRulesOrSequences(Map map)
		{
			return map.RuleDefinitions != null || map.SequenceDefinitions != null;
		}
	}
}
