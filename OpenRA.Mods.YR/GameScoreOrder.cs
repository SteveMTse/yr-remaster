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
	/// What a game's score table lists, and in which order, as the original's score screen at a game's end (D-418):
	/// the players who took part, the local player first, then its allies, then the rest, each group as the world lists them.
	/// </summary>
	public static class GameScoreOrder
	{
		/// <summary>
		/// Whether a player has a row: every player who could be played, and any other who fought, which leaves out a
		/// mission's onlookers that neither fought nor earned.
		/// </summary>
		public static bool IsListed(bool nonCombatant, bool playable, int deedsCount)
		{
			return !nonCombatant && (playable || deedsCount > 0);
		}

		/// <summary>The group a player's row belongs to: lower comes first.</summary>
		public static int GroupOf(bool isLocal, bool isAlly)
		{
			return isLocal ? 0 : isAlly ? 1 : 2;
		}
	}
}
