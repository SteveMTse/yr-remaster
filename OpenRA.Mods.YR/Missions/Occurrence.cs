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
	/// <summary>
	/// What happens in a moment, so that a trigger has to be told of it: to a carrier of its tag, on a cell with it or, for
	/// the last two, in the mission as a whole, which every tag is told that listens for it.
	/// </summary>
	[Flags]
	public enum Occurrence
	{
		/// <summary>Nothing: the look at every tag that each tick takes.</summary>
		None = 0,

		/// <summary>A unit came onto a cell with the tag, or into a carrier: as captor, spy or passenger.</summary>
		Entered = 1 << 0,

		/// <summary>An aircraft came over a cell with the tag.</summary>
		Overflown = 1 << 1,

		/// <summary>A unit came onto a row of cells that holds one with the tag.</summary>
		RowCrossed = 1 << 2,

		/// <summary>A unit came onto a column of cells that holds one with the tag.</summary>
		ColumnCrossed = 1 << 3,

		/// <summary>The player saw the carrier for the first time.</summary>
		Discovered = 1 << 4,

		/// <summary>The player selected the carrier.</summary>
		Selected = 1 << 5,

		/// <summary>A spy got into the carrier.</summary>
		SpiedOn = 1 << 6,

		/// <summary>The carrier was hit.</summary>
		Attacked = 1 << 7,

		/// <summary>The carrier is gone for good: killed, with who did it as the source, or sold, without one.</summary>
		Destroyed = 1 << 8,

		/// <summary>Another side took the carrier: by an engineer, by mind control or by a superweapon.</summary>
		Taken = 1 << 9,

		/// <summary>The carrier went into a building for good, as an engineer or a spy does.</summary>
		UsedUp = 1 << 10,

		/// <summary>The bridge over a cell with the tag fell.</summary>
		BridgeDestroyed = 1 << 11,

		/// <summary>The source's owner has finished building or training the source.</summary>
		Built = 1 << 12,

		/// <summary>The countdown ran out.</summary>
		CountdownOver = 1 << 13,

		/// <summary>A controller took the carrier over: in the original by a shot that does no harm (D-228).</summary>
		Controlled = 1 << 14
	}
}
