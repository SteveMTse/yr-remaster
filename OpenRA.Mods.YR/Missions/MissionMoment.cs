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
	/// Why a tag is looked at: for something that just happened, or, as the default, because a tick went by.
	/// </summary>
	public readonly struct MissionMoment
	{
		public readonly Occurrence Occurrence;

		/// <summary>What carries the tag and had it happen; null where that is a cell, or the mission as a whole.</summary>
		public readonly Actor Carrier;

		/// <summary>Who did it, or null.</summary>
		public readonly Actor Source;

		/// <summary>Whose the source was when it did it: by the time a trigger looks it may be dead, or another's.</summary>
		public readonly Player SourceOwner;

		public MissionMoment(Occurrence occurrence, Actor carrier = null, Actor source = null, Player sourceOwner = null)
		{
			Occurrence = occurrence;
			Carrier = carrier;
			Source = source;
			SourceOwner = sourceOwner;
		}
	}
}
