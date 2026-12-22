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
	/// <summary>What a mission's map says of a building that it places, beside what every map says.</summary>
	public sealed class MissionBuildingInit : CompositeActorInit, ISingleInstanceInit
	{
		[Desc("Whether the computer may repair it.")]
		public readonly bool IsRepaired = true;

		[Desc("Whether the computer may sell it.")]
		public readonly bool IsSold = true;
	}
}
