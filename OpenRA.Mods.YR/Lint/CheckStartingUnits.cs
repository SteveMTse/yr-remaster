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
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each faction a player may pick in the lobby has starting units of every class a game may give. As a
	/// game starts, the game gives each player a group of starting units of the class that the lobby set, among those
	/// for the player's faction, and crashes where there is none, which only a game with that faction and class reaches.
	/// </summary>
	public class CheckStartingUnits : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			var world = rules.Actors[SystemActors.World];
			var spawner = world.TraitInfoOrDefault<SpawnStartingUnitsInfo>();
			if (spawner == null)
				return;

			Check(emitError, world.TraitInfos<FactionInfo>(), world.TraitInfos<StartingUnitsInfo>(), spawner.StartingUnitsClass);
		}

		/// <summary>
		/// Reports each faction among <paramref name="factions"/> that a player may pick and that lacks a group among
		/// <paramref name="groups"/> of some class: the class of any group, or <paramref name="defaultClass"/>, which a
		/// game gives where the lobby sets none. A player may pick a faction that is selectable and picks no other at
		/// random; a random one gives a player one of its members, which the game requires to be selectable. A group is
		/// for each faction whose internal name its <c>Factions</c> list, as the game matches them, so a group that lists
		/// none is for no faction. Factions are reported in ordinal order of their internal names, each once, naming the
		/// classes it lacks in ordinal order.
		/// </summary>
		public static void Check(
			Action<string> emitError, IEnumerable<FactionInfo> factions, IEnumerable<StartingUnitsInfo> groups, string defaultClass)
		{
			var groupList = groups.ToList();
			var classes = new SortedSet<string>(StringComparer.Ordinal) { defaultClass };
			classes.UnionWith(groupList.Select(g => g.Class));

			var pickable = factions
				.Where(f => f.Selectable && f.RandomFactionMembers.Count == 0)
				.OrderBy(f => f.InternalName, StringComparer.Ordinal);

			foreach (var faction in pickable)
			{
				var missing = classes
					.Where(c => !groupList.Any(g => g.Class == c && g.Factions != null && g.Factions.Contains(faction.InternalName)))
					.ToList();

				if (missing.Count == 0)
					continue;

				var kind = missing.Count == 1 ? "class" : "classes";
				emitError($"Faction {faction.InternalName} has no starting units of {kind} {string.Join(", ", missing)}.");
			}
		}
	}
}
