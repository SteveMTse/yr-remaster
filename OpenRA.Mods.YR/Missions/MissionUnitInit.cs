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
	/// <summary>What a mission's map says of a unit that it places, beside what every map says.</summary>
	public sealed class MissionUnitInit : CompositeActorInit, ISingleInstanceInit
	{
		[Desc("What the unit does at first; its house's habit if the map doesn't say.")]
		public readonly Posture? Posture = null;

		[Desc("The group that the unit is of, which a team may ask for.")]
		public readonly int Group = -1;

		[Desc("Whether a team may take the unit.")]
		public readonly bool IsRecruited = true;
	}
}
