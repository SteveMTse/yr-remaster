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
	/// The drains that hold one building. A hit holds the building with its firer's drain until the window the hit gives
	/// ends. Every <see cref="CashInterval"/> ticks that a drain holds the building, counted from when it began to hold
	/// it, the building's owner pays the drain's owner.
	/// </summary>
	/// <typeparam name="TFirer">What tells one drain from another: the actor that fires it, or a value that stands for
	/// it as long as it may hold the building.</typeparam>
	public sealed class DrainHolds<TFirer>
	{
		// What is kept with a drain's hold is the ticks it has counted towards its next payment. The holds keep their order,
		// so that every machine pays the drains in the same one.
		readonly TimedHolds<TFirer, int> drains = new();

		/// <summary>Starts with no drain holding the building.</summary>
		/// <param name="cashInterval">Ticks between payments: at least 1, or 0 for a building that pays nothing.</param>
		public DrainHolds(int cashInterval)
		{
			if (cashInterval < 0)
				throw new ArgumentOutOfRangeException(nameof(cashInterval), cashInterval, "A cash interval can't be below 0.");

			CashInterval = cashInterval;
		}

		/// <summary>Ticks between payments, or 0 if the building pays nothing.</summary>
		public int CashInterval { get; }

		/// <summary>Whether any drain holds the building.</summary>
		public bool IsHeld => drains.Count > 0;

		/// <summary>How many drains hold the building.</summary>
		public int Count => drains.Count;

		/// <summary>
		/// Holds the building with <paramref name="firer"/>'s drain until <paramref name="windowEnd"/>, unless
		/// <paramref name="canHold"/> says the firer can no longer hold it. A drain that already holds the building keeps
		/// its place among the others and its count towards its next payment, and takes the new window; a drain that
		/// holds it anew, or again after letting go, comes after them, its first payment due
		/// <see cref="CashInterval"/> ticks later.
		/// </summary>
		/// <param name="firer">The actor that fires the drain.</param>
		/// <param name="windowEnd">The first tick on which the drain no longer holds the building.</param>
		/// <param name="canHold">Whether a firer can still hold the building: false for one that has died since it fired,
		/// for example.</param>
		public void Hold(TFirer firer, int windowEnd, Func<TFirer, bool> canHold)
		{
			drains.Take(firer, windowEnd, canHold);
		}

		/// <summary>Lets go of every drain.</summary>
		public void LetGo()
		{
			drains.LetGo();
		}

		/// <summary>
		/// Lets go of the drains whose window ends by <paramref name="tick"/>, and of those whose firer
		/// <paramref name="canHold"/> says can no longer hold the building, then counts a tick for each drain that still
		/// holds it and calls <paramref name="pay"/> for each whose payment falls due, in the order they first held it.
		/// </summary>
		/// <param name="tick">The current tick.</param>
		/// <param name="canHold">Whether a firer can still hold the building.</param>
		/// <param name="pay">Pays the owner of the firer it is given.</param>
		public void Tick(int tick, Func<TFirer, bool> canHold, Action<TFirer> pay)
		{
			drains.LetGoOfEnded(tick, canHold);
			if (CashInterval == 0)
				return;

			for (var i = 0; i < drains.Count; i++)
			{
				var drain = drains[i];
				if (++drain.State < CashInterval)
					continue;

				drain.State = 0;
				pay(drain.Firer);
			}
		}
	}
}
