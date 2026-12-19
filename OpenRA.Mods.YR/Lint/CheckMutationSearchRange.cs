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
using OpenRA.Mods.Common.Lint;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that a mutation searches no further for a place for its new actor than the map grid lets a search reach.
	/// The search runs when a soldier mutates, so a range past the grid's limit would load and then throw in the middle
	/// of a game; the rules can't see the grid as they load, but this check can.
	/// </summary>
	public class CheckMutationSearchRange : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values, modData.Manifest.Get<MapGrid>().MaximumTileSearchRange);
		}

		/// <summary>
		/// Reports each <c>MutatesOnDeath</c> of the <paramref name="actors"/> whose <c>SearchRange</c> is more than
		/// <paramref name="maximumSearchRange"/>, naming the actor, its range and the maximum.
		/// </summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors, int maximumSearchRange)
		{
			foreach (var actor in actors)
				foreach (var mutation in actor.TraitInfos<MutatesOnDeathInfo>())
					if (mutation.SearchRange > maximumSearchRange)
						emitError($"Actor type `{actor.Name}` searches {mutation.SearchRange} cells for a place for its mutation, "
							+ $"more than the map grid's MaximumTileSearchRange of {maximumSearchRange}.");
		}
	}
}
