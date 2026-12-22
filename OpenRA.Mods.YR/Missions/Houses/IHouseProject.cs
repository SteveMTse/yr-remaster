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
	/// <summary>The work on a building that a computer's house puts up for its base plan.</summary>
	public interface IHouseProject
	{
		/// <summary>Whether the building is ready to be put up.</summary>
		bool IsDone { get; }

		/// <summary>
		/// Lets a tick go by. Returns false once the house can't build it any more, and has its money back.
		/// </summary>
		bool Tick();

		/// <summary>Has the work stand still while the factory for it does.</summary>
		void Look();

		/// <summary>Gives the house back what it paid.</summary>
		void Cancel();
	}
}
