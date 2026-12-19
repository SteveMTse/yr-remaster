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
using System.Linq;
using OpenRA.GameRules;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Warheads
{
	/// <summary>
	/// What every beam that holds its target shares: the one actor a hit holds, and for how long. A beam holds the actor
	/// its weapon was aimed at, also through a projectile that reports where it landed rather than what it hit, as a
	/// beam does, and only when the weapon has a firer.
	/// </summary>
	public static class BeamHold
	{
		/// <summary>The beam's firer and the actor its hit holds, when there are both.</summary>
		public static bool TryGetHeld(in Target target, WarheadArgs args, out Actor firer, out Actor held)
		{
			// A beam such as RadBeam reports the point it reached, so what it holds is the actor the weapon was aimed at:
			// a target that stays valid only while that actor is alive and in the world, and hasn't changed hands.
			var aimedAt = target.Type == TargetType.Actor ? target : args.WeaponTarget;
			firer = args.SourceActor;
			held = aimedAt.Type == TargetType.Actor ? aimedAt.Actor : null;
			return firer != null && held != null;
		}

		/// <summary>
		/// How many ticks a hit holds its target: twice the delay the firer's armament waits between its shots, with the
		/// firer's reload modifiers, so that a beam that keeps firing holds it without a break. An armament fires at most
		/// once a tick, so a delay that the modifiers round down to nothing counts as one.
		/// </summary>
		public static int Window(Actor firer, WeaponInfo weapon)
		{
			var reloadModifiers = firer.TraitsImplementing<IReloadModifier>().Select(m => m.GetReloadModifier());
			return 2 * Math.Max(1, Util.ApplyPercentageModifiers(weapon.ReloadDelay, reloadModifiers));
		}

		/// <summary>Refuses a weapon whose hits would hold their target for no time.</summary>
		/// <param name="warhead">The warhead's type, for the message.</param>
		/// <param name="weapon">The weapon that carries the warhead.</param>
		public static void CheckReloadDelay(string warhead, WeaponInfo weapon)
		{
			if (weapon.ReloadDelay < 1)
				throw new YamlException($"{warhead}: the weapon's {nameof(WeaponInfo.ReloadDelay)} must be at least 1, "
					+ $"since each hit holds the target for twice that, but was {weapon.ReloadDelay}.");
		}
	}
}
