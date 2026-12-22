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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>What a unit of a mission does while nobody orders it about.</summary>
	public enum Posture
	{
		/// <summary>It fires at what comes into its range, and stays.</summary>
		Guard,

		/// <summary>As <see cref="Guard"/>, at a place that is not to be left.</summary>
		Sticky,

		/// <summary>It goes for the enemies that come near its post, and back to that once it is too far away.</summary>
		AreaGuard,

		/// <summary>It looks for enemies wherever they are.</summary>
		Hunt,

		/// <summary>It does nothing, even under fire.</summary>
		Sleep,

		/// <summary>As <see cref="Sleep"/>, and no enemy fires at it of its own accord.</summary>
		Harmless
	}
}
