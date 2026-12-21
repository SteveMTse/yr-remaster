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

using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR
{
	public static class UnitExts
	{
		/// <summary>
		/// Ends what the unit is doing, and its attack with it. An attack that is only cancelled leaves a turret firing on
		/// its target, still forced, for as long as that stays in range, which a stop order clears.
		/// </summary>
		public static void StopActing(this Actor unit)
		{
			foreach (var attack in unit.TraitsImplementing<AttackBase>())
				attack.OnStopOrder(unit);

			unit.CancelActivity();
		}
	}
}
