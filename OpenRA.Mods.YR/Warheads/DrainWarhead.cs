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

using System.Linq;
using OpenRA.GameRules;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Drains the building the weapon was aimed at, for its Drainable trait, while the firer is over a cell of the",
		"building's footprint. Each hit holds the building for twice the delay the firer's armament waits between its shots, with the",
		"firer's reload modifiers, so a drain that keeps firing holds it without a break, and grants the firer",
		"FirerCondition for as long. Only a weapon with a firer drains.")]
	public class DrainWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		[Desc("Condition granted to the firer, through its ExternalCondition, for each hit's window. None if empty.")]
		public readonly string FirerCondition = null;

		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			BeamHold.CheckReloadDelay(nameof(DrainWarhead), info);
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (!BeamHold.TryGetHeld(target, args, out var firer, out var victim) || firer.IsDead || !IsValidAgainst(victim, firer))
				return;

			var drainable = victim.TraitOrDefault<Drainable>();
			if (drainable == null || !IsOver(firer, victim))
				return;

			var window = BeamHold.Window(firer, args.Weapon);
			drainable.Drain(victim, firer, window);

			if (string.IsNullOrEmpty(FirerCondition))
				return;

			var condition = firer.TraitsImplementing<ExternalCondition>()
				.FirstOrDefault(c => c.Info.Condition == FirerCondition && c.CanGrantCondition(victim));
			condition?.GrantCondition(firer, victim, window);
		}

		// The original drains only while the disc hovers over the building's foundation, which takes in the cells that
		// units may cross and the building doesn't occupy (D-124).
		static bool IsOver(Actor firer, Actor building)
		{
			var cell = firer.World.Map.CellContaining(firer.CenterPosition);
			return building.Info.TraitInfo<BuildingInfo>().Tiles(building.Location).Contains(cell);
		}
	}
}
