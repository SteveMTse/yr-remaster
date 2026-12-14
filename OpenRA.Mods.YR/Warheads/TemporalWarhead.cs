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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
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

			if (info.ReloadDelay < 1)
				throw new YamlException($"{nameof(TemporalWarhead)}: the weapon's {nameof(WeaponInfo.ReloadDelay)} must be at least 1, "
					+ $"since each hit holds the target for twice that, but was {info.ReloadDelay}.");
		}

		public override void DoImpact(in Target target, WarheadArgs args)
		{
			// A beam such as RadBeam reports the point it reached, so what it holds is the actor the weapon was aimed at:
			// a target that stays valid only while that actor is alive and in the world, and hasn't changed hands.
			var aimedAt = target.Type == TargetType.Actor ? target : args.WeaponTarget;
			var firer = args.SourceActor;
			if (firer == null || aimedAt.Type != TargetType.Actor)
				return;

			var victim = aimedAt.Actor;
			if (!IsValidAgainst(victim, firer))
				return;

			var erasable = victim.TraitOrDefault<Erasable>();
			if (erasable == null)
				return;

			var reloadModifiers = firer.TraitsImplementing<IReloadModifier>().Select(m => m.GetReloadModifier());
			var window = 2 * Util.ApplyPercentageModifiers(args.Weapon.ReloadDelay, reloadModifiers);
			erasable.Hold(victim, firer, ErasePerTick, window);
		}
	}
}
