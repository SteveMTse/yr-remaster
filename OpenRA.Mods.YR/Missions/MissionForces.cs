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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>What a mission's triggers count a house's units and buildings as.</summary>
	[Flags]
	public enum MissionForces
	{
		/// <summary>What nothing counts, such as a lamp.</summary>
		None = 0,

		Infantry = 1 << 0,
		Vehicles = 1 << 1,
		Ships = 1 << 2,
		Aircraft = 1 << 3,
		Units = Infantry | Vehicles | Ships | Aircraft,
		Buildings = 1 << 4,

		/// <summary>The buildings that make units, each of which is one of <see cref="Buildings"/> as well.</summary>
		Factories = 1 << 5,
		All = Units | Buildings | Factories
	}
}
