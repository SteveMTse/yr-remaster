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

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each decision of a <c>SupportPowerBotModule</c> names the order of a support power that some actor has.
	/// The engine looks a power's decision up by that name and fires nothing, without a word, when they differ.
	/// </summary>
	public class CheckBotPowers : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values);
		}

		/// <summary>Reports each decision of <paramref name="actors"/>' bots for an order that none of them gives.</summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors)
		{
			var orders = actors.SelectMany(a => a.TraitInfos<SupportPowerInfo>()).Select(p => p.OrderName).ToHashSet();
			foreach (var actor in actors)
				foreach (var module in actor.TraitInfos<SupportPowerBotModuleInfo>())
					foreach (var decision in module.Decisions)
						if (!orders.Contains(decision.OrderName))
							emitError($"{actor.Name}: SupportPowerBotModule decides on the order '{decision.OrderName}', which no "
								+ "support power has.");
		}
	}
}
