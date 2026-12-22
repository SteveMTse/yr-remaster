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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The mission's on-and-off variables, by number. One that nothing ever set is off.</summary>
	public sealed class MissionVariables
	{
		readonly HashSet<int> set;

		public MissionVariables(IEnumerable<int> setAtFirst)
		{
			set = new HashSet<int>(setAtFirst);
		}

		/// <summary>Differs, for the sync hash, between games whose variables didn't change in the same order.</summary>
		public int History { get; private set; }

		public bool this[int number]
		{
			get => set.Contains(number);
			set
			{
				if (value ? !set.Add(number) : !set.Remove(number))
					return;

				History = History * 31 + (value ? 2 * number + 1 : 2 * number + 2);
			}
		}
	}
}
