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
using System.Linq;
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.YR.Missions;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each actor that the mission importer places as a piece of a high bridge is in the rules, and that the art
	/// listing knows it as a piece of a bridge, by its radar colour (D-167). Upstream's rules give the pieces that colour;
	/// should they stop, the HD batch would make the pieces with soft edges again, each upscaled on its own rather than among
	/// copies of itself (D-168), and nothing else would fail.
	/// </summary>
	public class CheckHighBridgePieces : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors, HighBridgeDecks.Pieces.Values.Select(piece => piece.Actor));
		}

		/// <summary>
		/// Reports each of <paramref name="pieces"/> that <paramref name="actors"/> lacks, or whose radar colour isn't the
		/// bridge's terrain, once, in ordinal order.
		/// </summary>
		public static void Check(Action<string> emitError, IReadOnlyDictionary<string, ActorInfo> actors,
			IEnumerable<string> pieces)
		{
			foreach (var piece in pieces.Distinct().OrderBy(piece => piece, StringComparer.Ordinal))
			{
				if (!actors.TryGetValue(piece, out var actor))
					emitError($"{piece}: the mission importer places it as a piece of a high bridge, "
						+ "but the rules have no such actor.");
				else if (!ArtPalettes.IsBridgePiece(actor))
					emitError($"{piece}: the mission importer places it as a piece of a high bridge, but its radar colour isn't "
						+ "the bridge's terrain, so the art listing neither joins it to its neighbours (D-167) nor gives where "
						+ "the next piece of its deck is drawn (D-168).");
			}
		}
	}
}
