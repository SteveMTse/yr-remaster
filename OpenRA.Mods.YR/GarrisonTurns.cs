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

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// Whose turn it is to fire in a garrison. Its soldiers fire one after another, so that a garrison of three fires
	/// three times as often as one soldier. All of it is the simulation's.
	/// </summary>
	public sealed class GarrisonTurns
	{
		/// <summary>The place, counted from 0, of the soldier who fires next.</summary>
		public int Next { get; private set; }

		/// <summary>Ticks until the next shot.</summary>
		public int Wait { get; private set; }

		public void Tick()
		{
			if (Wait > 0)
				Wait--;
		}

		/// <summary>
		/// The soldier in <paramref name="place"/> has fired, and his weapon fires again after <paramref name="fireDelay"/>
		/// ticks. In the middle of a burst the garrison waits for him; after it, the next one's turn comes in his share of
		/// the reload.
		/// </summary>
		public void Fired(int place, int garrison, int fireDelay, bool endsBurst)
		{
			Next = endsBurst ? (place + 1) % garrison : place;
			Wait = endsBurst ? Math.Max(1, fireDelay / garrison) : fireDelay;
		}

		/// <summary>The soldier in <paramref name="place"/> has left, and those behind him move up.</summary>
		public void Left(int place, int garrison)
		{
			if (place < Next)
				Next--;

			if (Next >= garrison)
				Next = 0;
		}
	}
}
