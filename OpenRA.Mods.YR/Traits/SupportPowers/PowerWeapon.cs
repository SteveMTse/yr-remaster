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

namespace OpenRA.Mods.YR.Traits
{
	/// <summary>Looks up the weapon a support power fires as its rules load, so that a name the weapons lack fails then.</summary>
	static class PowerWeapon
	{
		/// <summary>The weapon <paramref name="weapon"/> names, whatever the case of its name.</summary>
		/// <exception cref="YamlException">The weapons have no entry of that name.</exception>
		public static WeaponInfo Find(Ruleset rules, ActorInfo ai, string weapon)
		{
			var key = weapon.ToLowerInvariant();
			if (!rules.Weapons.TryGetValue(key, out var info))
				throw new YamlException($"{ai.Name}: the weapons have no entry '{key}'.");

			return info;
		}
	}
}
