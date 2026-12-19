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
using System.Collections.Generic;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The holds that several firers have on one target, in the order they took it. A hit holds the target for its firer
	/// until the window the hit gives ends.
	/// </summary>
	/// <typeparam name="TFirer">What tells one hold from another: the actor that fires it, or a value that stands for it
	/// as long as it may hold the target.</typeparam>
	/// <typeparam name="TState">What is kept with each hold: the type's default until it is set.</typeparam>
	public sealed class TimedHolds<TFirer, TState>
	{
		/// <summary>One firer's hold on the target.</summary>
		public sealed class Hold
		{
			internal Hold(TFirer firer) { Firer = firer; }

			/// <summary>Whose hold it is.</summary>
			public TFirer Firer { get; }

			/// <summary>What is kept with the hold for as long as it lasts.</summary>
			public TState State { get; set; }

			internal int WindowEnd { get; set; }
		}

		// A list rather than a set, so that every machine goes through the holds in the same order.
		readonly List<Hold> holds = new();

		/// <summary>How many firers hold the target.</summary>
		public int Count => holds.Count;

		/// <summary>The holds, in the order their firers took the target.</summary>
		public Hold this[int index] => holds[index];

		/// <summary>
		/// Holds the target for <paramref name="firer"/> until <paramref name="windowEnd"/>, unless
		/// <paramref name="canHold"/> says the firer can no longer hold it. A firer that already holds the target keeps its
		/// place among the others and its state, and takes the new window; one that holds it anew, or again after letting
		/// go, comes after them.
		/// </summary>
		/// <param name="firer">The actor that fires.</param>
		/// <param name="windowEnd">The first tick on which the firer no longer holds the target.</param>
		/// <param name="canHold">Whether a firer can still hold the target: false for one that has died since it fired, for
		/// example.</param>
		/// <returns>The firer's hold, or null if it can't hold the target.</returns>
		public Hold Take(TFirer firer, int windowEnd, Func<TFirer, bool> canHold)
		{
			if (firer == null)
				throw new ArgumentNullException(nameof(firer));

			if (!canHold(firer))
				return null;

			var hold = Find(firer);
			if (hold == null)
			{
				hold = new Hold(firer);
				holds.Add(hold);
			}

			hold.WindowEnd = windowEnd;
			return hold;
		}

		/// <summary>
		/// Lets go of the holds whose window ends by <paramref name="tick"/>, and of those whose firer
		/// <paramref name="canHold"/> says can no longer hold the target. The others keep their order.
		/// </summary>
		/// <param name="tick">The current tick.</param>
		/// <param name="canHold">Whether a firer can still hold the target.</param>
		public void LetGoOfEnded(int tick, Func<TFirer, bool> canHold)
		{
			var kept = 0;
			for (var i = 0; i < holds.Count; i++)
				if (holds[i].WindowEnd > tick && canHold(holds[i].Firer))
					holds[kept++] = holds[i];

			holds.RemoveRange(kept, holds.Count - kept);
		}

		/// <summary>Lets go of every hold.</summary>
		public void LetGo()
		{
			holds.Clear();
		}

		Hold Find(TFirer firer)
		{
			foreach (var hold in holds)
				if (EqualityComparer<TFirer>.Default.Equals(hold.Firer, firer))
					return hold;

			return null;
		}
	}
}
