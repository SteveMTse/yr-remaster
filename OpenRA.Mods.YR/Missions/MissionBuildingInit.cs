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
	/// <summary>
	/// What a mission's map says of a building that it places, beside what every map says. As with
	/// <see cref="MissionUnitInit"/>, a field that the map leaves out is null.
	/// </summary>
	public sealed class MissionBuildingInit : CompositeActorInit, ISingleInstanceInit
	{
		[Desc("Whether the computer may repair it; it may if the map doesn't say.")]
		public readonly bool? IsRepaired = null;

		[Desc("Whether the computer may sell it; it may if the map doesn't say.")]
		public readonly bool? IsSold = null;
	}
}
