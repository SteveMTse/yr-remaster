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
	[Desc("Holds the actor it hits with its firer's beam, for that actor's Erasable trait: frozen while any beam holds it, and",
		"erased once the beams' rates have added up to its ErasureFactor times its maximum health. Each hit holds the actor",
		"for twice the delay the firer's armament waits between its shots, with the firer's reload modifiers, so a beam",
		"that keeps firing holds it without a break. Only the actor the weapon is aimed at is hit, also through a projectile",
		"that reports where it landed rather than what it hit, as a beam does, and only by a weapon with a firer.")]
	public class TemporalWarhead : Warhead, IRulesetLoaded<WeaponInfo>
	{
		[FieldLoader.Require]
		[Desc("What the beam adds towards erasing the actor on each tick it holds it. Damage modifiers and armor don't change it.")]
		public readonly int ErasePerTick = 0;

		void IRulesetLoaded<WeaponInfo>.RulesetLoaded(Ruleset rules, WeaponInfo info)
		{
			if (ErasePerTick < 1)
				throw new YamlException($"{nameof(TemporalWarhead)}: {nameof(ErasePerTick)} must be at least 1, but was {ErasePerTick}.");

			BeamHold.CheckReloadDelay(nameof(TemporalWarhead), info);
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			if (!BeamHold.TryGetHeld(target, args, out var firer, out var victim) || !IsValidAgainst(victim, firer))
				return;

			victim.TraitOrDefault<Erasable>()?.Hold(victim, firer, ErasePerTick, BeamHold.Window(firer, args.Weapon));
		}
	}
}
