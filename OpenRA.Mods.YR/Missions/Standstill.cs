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
	/// <summary>Counts for how long a unit has got nowhere, as one does that neither leaves its cell nor fires.</summary>
	public sealed class Standstill
	{
		CPos cell;
		int salvos;

		// The first look only notes how the unit is, even at the cell and the count that the fields begin with.
		int looks = -1;

		/// <summary>
		/// Takes a look at where the unit is and how often it has fired by now, and returns how many looks before this one in a
		/// row found it just so.
		/// </summary>
		public int Look(CPos cell, int salvos)
		{
			looks = cell == this.cell && salvos == this.salvos ? looks + 1 : 0;
			this.cell = cell;
			this.salvos = salvos;
			return looks;
		}
	}
}
