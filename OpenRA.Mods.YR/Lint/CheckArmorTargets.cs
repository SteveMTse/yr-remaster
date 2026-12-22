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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Lint
{
	/// <summary>
	/// Checks that each actor with armor has a <c>TargetableByArmor</c>. The rules import names in a weapon's
	/// <c>InvalidTargets</c> the armors that the weapon can't harm, and without the trait every unit would still fire such
	/// a weapon at the actor, for nothing.
	/// </summary>
	public class CheckArmorTargets : ILintRulesPass
	{
		void ILintRulesPass.Run(Action<string> emitError, Action<string> emitWarning, ModData modData, Ruleset rules)
		{
			Check(emitError, rules.Actors.Values);
		}

		/// <summary>Reports each of <paramref name="actors"/> that has a type of armor and no <c>TargetableByArmor</c>.</summary>
		public static void Check(Action<string> emitError, IEnumerable<ActorInfo> actors)
		{
			foreach (var actor in actors)
			{
				if (actor.HasTraitInfo<TargetableByArmorInfo>())
					continue;

				foreach (var armor in actor.TraitInfos<ArmorInfo>())
					if (armor.Type != null)
						emitError($"{actor.Name}: it has the armor {armor.Type} but no TargetableByArmor, so weapons that can't "
							+ "harm that armor are fired at it.");
			}
		}
	}
}
