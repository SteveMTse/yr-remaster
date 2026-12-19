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

using OpenRA.GameRules;
using OpenRA.Mods.Common.Warheads;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	[Desc("Holds the vehicle it hits with its firer's beam, for that vehicle's Tractable trait, which lifts it and",
		"draws it towards the firer until the beam lets go. Each hit holds it for twice the delay the firer's armament",
		"waits between its shots, with the firer's reload modifiers, so a beam that keeps firing holds it without a",
		"break. Only the actor the weapon is aimed at is hit, and only by a weapon with a firer.")]
	public class TractorBeamWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			BeamHold.CheckReloadDelay(nameof(TractorBeamWarhead), info);
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (!BeamHold.TryGetHeld(target, args, out var firer, out var held) || !IsValidAgainst(held, firer))
				return;

			var window = BeamHold.Window(firer, args.Weapon);
			held.TraitOrDefault<Tractable>()?.Hold(held, firer, args.Weapon.MinRange, window);
		}
	}
}
