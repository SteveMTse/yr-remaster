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

using System.Collections.Generic;
using OpenRA.Mods.Common;

namespace OpenRA.Mods.YR
{
	/// <summary>What a grinder pays for a unit it takes in (docs/design/grinder.md).</summary>
	public static class GrinderPayment
	{
		/// <summary>
		/// The money for one unit. A unit whose rules give it a value of its own is paid exactly that. Any other is worth its
		/// cost under the cost multipliers in force, of which a human player is paid <paramref name="refundPercent"/> and a
		/// computer player the whole. The unit's health plays no part.
		/// </summary>
		/// <param name="ownValue">The unit's own value, or 0 when its rules give none: never negative.</param>
		/// <param name="cost">The unit's cost: never negative.</param>
		/// <param name="costMultipliers">The cost multipliers in force, as percentages, applied as production applies them.</param>
		/// <param name="refundPercent">The share of its worth a human player is paid: never negative.</param>
		/// <param name="ownerIsBot">Whether the grinder's owner is a computer player.</param>
		public static int Value(int ownValue, int cost, IEnumerable<int> costMultipliers, int refundPercent, bool ownerIsBot)
		{
			if (ownValue > 0)
				return ownValue;

			var worth = Util.ApplyPercentageModifiers(cost, costMultipliers);
			return ownerIsBot ? worth : (int)((long)worth * refundPercent / 100);
		}
	}
}
