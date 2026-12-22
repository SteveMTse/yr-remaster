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

namespace OpenRA.Mods.YR
{
	/// <summary>How far a soldier fires from inside a building.</summary>
	public static class GarrisonReach
	{
		/// <summary>
		/// The percentage of a weapon's own range that reaches <paramref name="reach"/> beyond the walls of a building the
		/// size given, measured from its centre: a garrison reaches equally far with any weapon. The walls stand half the
		/// mean of the building's width and height from there. Rounded up, so that rounding never shortens the reach.
		/// </summary>
		public static int PercentOf(WDist weaponRange, WDist reach, CVec dimensions)
		{
			if (weaponRange.Length <= 0)
				return 100;

			var fromCentre = reach.Length + (dimensions.X + dimensions.Y) * WDist.FromCells(1).Length / 4;
			return PercentToAdd(weaponRange.Length, new WDist(fromCentre));
		}

		/// <summary>The percentage of a weapon's own range that is at least this distance.</summary>
		public static int PercentToAdd(int weaponRange, WDist distance)
		{
			return weaponRange <= 0 ? 0 : (100 * distance.Length + weaponRange - 1) / weaponRange;
		}
	}
}
