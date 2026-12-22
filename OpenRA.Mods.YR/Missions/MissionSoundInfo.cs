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
	/// <summary>One of the sounds that a mission's triggers name.</summary>
	public sealed class MissionSoundInfo
	{
		[FieldLoader.Ignore]
		public readonly string Id;

		[FieldLoader.Require]
		[Desc("Its files, of which one is picked each time.")]
		public readonly string[] Files = Array.Empty<string>();

		[Desc("How loud it is, in percent.")]
		public readonly int Volume = 100;

		[Desc("Whether it goes on where it is played at a place, file after file, until a trigger stops it there.")]
		public readonly bool IsLooped = false;

		[Desc("For how many ticks it pauses between two files then: so many, or drawn from the first number up to the second.")]
		public readonly int[] Pause = { 0 };

		[Desc("Whether it is as loud wherever the player looks, even if it is played at a place.")]
		public readonly bool IsHeardEverywhere = false;

		public MissionSoundInfo(string id)
		{
			Id = id;
		}
	}
}
