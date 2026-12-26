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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a random choice in the lobby can deal each country a player can pick, as the original's Random deals
	/// any (D-409): a country left out of every random choice would never come to a player who leaves it to chance.
	/// </summary>
	public class CheckRandomFactions : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors[SystemActors.World].TraitInfos<FactionInfo>());
		}

		/// <summary>
		/// Reports each selectable faction without members of its own that no selectable random faction reaches, through
		/// members that may themselves be random, once, in ordinal order.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<FactionInfo> factions)
		{
			var all = factions.ToList();
			var byName = new Dictionary<string, FactionInfo>();
			foreach (var faction in all)
				byName.TryAdd(faction.InternalName, faction);

			var reached = new HashSet<string>();
			var pending = new Stack<string>(all
				.Where(faction => faction.Selectable && faction.RandomFactionMembers.Count > 0)
				.SelectMany(faction => faction.RandomFactionMembers));

			while (pending.Count > 0)
			{
				var name = pending.Pop();
				if (!reached.Add(name) || !byName.TryGetValue(name, out var member))
					continue;

				foreach (var next in member.RandomFactionMembers)
					pending.Push(next);
			}

			var countries = all
				.Where(faction => faction.Selectable && faction.RandomFactionMembers.Count == 0)
				.Select(faction => faction.InternalName)
				.Distinct()
				.OrderBy(name => name, StringComparer.Ordinal);

			foreach (var country in countries)
				if (!reached.Contains(country))
					emitError($"Faction `{country}` can be picked in the lobby, but no random choice deals it.");
		}
	}
}
