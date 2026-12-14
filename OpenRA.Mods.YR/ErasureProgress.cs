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
	/// What the temporal beams that hold one target have added towards erasing it. A hit holds the target with its
	/// firer's beam until the window the hit gives ends. On each tick, every beam that still holds the target adds its
	/// rate, and the target is erased once the sum reaches <see cref="Required"/>. Once no beam holds the target, the
	/// sum goes back to zero, so a target that is let go comes back unharmed.
	/// </summary>
	/// <typeparam name="TFirer">What tells one beam from another: the actor that fires it, or a value that stands for it
	/// as long as it may hold the target.</typeparam>
	public sealed class ErasureProgress<TFirer>
	{
		// In the order they first held the target, so that every machine credits the same firer.
		readonly List<Beam> beams = new();

		/// <summary>Starts with no beam holding the target.</summary>
		/// <param name="required">The sum that erases the target: at least 1.</param>
		public ErasureProgress(int required)
		{
			if (required < 1)
				throw new ArgumentOutOfRangeException(nameof(required), required, "The sum that erases must be at least 1.");

			Required = required;
		}

		/// <summary>The sum that erases the target.</summary>
		public int Required { get; }

		/// <summary>What the beams have added since the target was last free, never more than <see cref="Required"/>.</summary>
		public int Progress { get; private set; }

		/// <summary>Whether any beam holds the target.</summary>
		public bool IsHeld => beams.Count > 0;

		/// <summary>The firer of the beam that has held the target longest, or the default while no beam holds it.</summary>
		public TFirer LongestHolder => beams.Count > 0 ? beams[0].Firer : default;

		/// <summary>
		/// Holds the target with <paramref name="firer"/>'s beam, which adds <paramref name="erasePerTick"/> on each tick
		/// before <paramref name="windowEnd"/>, unless <paramref name="canHold"/> says the firer can no longer hold it. A
		/// beam that already holds the target keeps its place among the others and takes the new rate and window; a beam
		/// that holds it anew, or again after letting go, comes after them.
		/// </summary>
		/// <param name="firer">The actor that fires the beam.</param>
		/// <param name="erasePerTick">What the beam adds on each tick: at least 1.</param>
		/// <param name="windowEnd">The first tick on which the beam no longer holds the target.</param>
		/// <param name="canHold">Whether a firer can still hold the target: false for one that has died since it fired, for
		/// example.</param>
		public void Hold(TFirer firer, int erasePerTick, int windowEnd, Func<TFirer, bool> canHold)
		{
			if (firer == null)
				throw new ArgumentNullException(nameof(firer));

			if (erasePerTick < 1)
				throw new ArgumentOutOfRangeException(nameof(erasePerTick), erasePerTick, "A beam must add at least 1.");

			if (!canHold(firer))
				return;

			var beam = new Beam(firer, erasePerTick, windowEnd);
			for (var i = 0; i < beams.Count; i++)
			{
				if (EqualityComparer<TFirer>.Default.Equals(beams[i].Firer, firer))
				{
					beams[i] = beam;
					return;
				}
			}

			beams.Add(beam);
		}

		/// <summary>Lets go of every beam and sets the progress back to zero, as the last beam to let go does.</summary>
		public void LetGo()
		{
			beams.Clear();
			Progress = 0;
		}

		/// <summary>
		/// Lets go of the beams whose window ends by <paramref name="tick"/>, and of those whose firer
		/// <paramref name="canHold"/> says can no longer hold the target, then adds the rates of those that still hold
		/// it, or, if none does, sets the progress back to zero.
		/// </summary>
		/// <param name="tick">The current tick.</param>
		/// <param name="canHold">Whether a firer can still hold the target: false for one that has died, for example.</param>
		/// <returns>Whether the target is erased.</returns>
		public bool Tick(int tick, Func<TFirer, bool> canHold)
		{
			var kept = 0;
			for (var i = 0; i < beams.Count; i++)
				if (beams[i].WindowEnd > tick && canHold(beams[i].Firer))
					beams[kept++] = beams[i];

			beams.RemoveRange(kept, beams.Count - kept);
			if (beams.Count == 0)
			{
				Progress = 0;
				return false;
			}

			// Adds no more than the room left, so that a rate as high as an int allows can't overflow the sum.
			foreach (var beam in beams)
				Progress += Math.Min(beam.ErasePerTick, Required - Progress);

			return Progress == Required;
		}

		readonly struct Beam
		{
			public readonly TFirer Firer;
			public readonly int ErasePerTick;
			public readonly int WindowEnd;

			public Beam(TFirer firer, int erasePerTick, int windowEnd)
			{
				Firer = firer;
				ErasePerTick = erasePerTick;
				WindowEnd = windowEnd;
			}
		}
	}
}
