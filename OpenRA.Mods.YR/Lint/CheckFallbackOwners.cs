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
using OpenRA.Mods.RA2.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a map has the players to whom units are given when freed after their creators have lost: each
	/// <c>MindControllable</c>'s <c>FallbackOwner</c>. The game looks that player up as it frees such a unit and crashes
	/// where the map has none, which only a game in which a side loses while another holds a unit of its own reaches.
	/// </summary>
	public class CheckFallbackOwners : ILintMapPass
	{
		void ILintMapPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Map map)
		{
			var players = new MapPlayers(map.PlayerDefinitions).Players.Values.Select(p => p.Name).ToHashSet();
			Check(emitError, map.Rules.Actors.Values, players);
		}

		/// <summary>
		/// Reports each name that <paramref name="players"/> lacks and that the <c>MindControllable</c> of an actor among
		/// <paramref name="actors"/> gives as its <c>FallbackOwner</c>, once per name, in ordinal order of the names.
		/// Each report names the player, the actor whose name comes first in ordinal order among those that give it, by
		/// its name and its trait's key, and how many other actors give it.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors, IReadOnlySet<string> players)
		{
			var givers = new SortedDictionary<string, SortedDictionary<string, string>>(StringComparer.Ordinal);
			foreach (var actor in actors)
			{
				foreach (var info in actor.TraitInfos<MindControllableInfo>())
				{
					var owner = info.FallbackOwner ?? string.Empty;
					if (players.Contains(owner))
						continue;

					if (!givers.TryGetValue(owner, out var traitKeys))
						givers[owner] = traitKeys = new SortedDictionary<string, string>(StringComparer.Ordinal);

					traitKeys.TryAdd(actor.Name, LintText.TraitKey(info));
				}
			}

			foreach (var (owner, traitKeys) in givers)
			{
				var (actor, traitKey) = traitKeys.First();
				var others = traitKeys.Count > 1 ? $" and {traitKeys.Count - 1} more" : string.Empty;
				emitError($"The map has no player named {owner}, the FallbackOwner of {actor}'s {traitKey}{others}.");
			}
		}
	}
}
