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
	/// A gattling's rate of fire as the original keeps it: a whole number that rises by one amount in each tick
	/// in which the gattling aims at a target and falls by another in each tick in which it doesn't, from zero up
	/// to the end of its last stage. Its stage is the number of stage ends the rate has reached, not counting the
	/// last, which is only the most the rate reaches: zero for the first stage.
	/// </summary>
	public sealed class GattlingRate
	{
		readonly int rateUp;
		readonly int rateDown;
		int[] stageEnds;

		/// <summary>Starts at zero, in the first stage.</summary>
		/// <param name="rateUp">How much the rate rises in a tick in which the gattling aims: at least 0.</param>
		/// <param name="rateDown">How much it falls in a tick in which it doesn't: at least 0.</param>
		/// <param name="stageEnds">
		/// The rate at which each stage ends, as <see cref="CheckStageEnds"/> accepts them.
		/// </param>
		public GattlingRate(int rateUp, int rateDown, int[] stageEnds)
		{
			if (rateUp < 0)
				throw new ArgumentOutOfRangeException(nameof(rateUp));

			if (rateDown < 0)
				throw new ArgumentOutOfRangeException(nameof(rateDown));

			this.rateUp = rateUp;
			this.rateDown = rateDown;
			this.stageEnds = CopyOf(stageEnds);
		}

		/// <summary>The rate, from zero to the last stage's end.</summary>
		public int Value { get; private set; }

		/// <summary>How many stage ends the rate has reached, not counting the last: zero in the first stage.</summary>
		public int Stage { get; private set; }

		/// <summary>
		/// Why <paramref name="stageEnds"/> can't be a gattling's stage ends, or null if they can: there must be
		/// at least one, each above zero and above the one before it.
		/// </summary>
		public static string CheckStageEnds(int[] stageEnds)
		{
			if (stageEnds == null || stageEnds.Length == 0)
				return "there are none.";

			for (var i = 0; i < stageEnds.Length; i++)
			{
				if (stageEnds[i] <= 0)
					return $"{stageEnds[i]} isn't above zero.";

				if (i > 0 && stageEnds[i] <= stageEnds[i - 1])
					return $"{stageEnds[i]} isn't above {stageEnds[i - 1]}, the one before it.";
			}

			return null;
		}

		/// <summary>Rises or falls for one tick, and says whether the stage changed.</summary>
		/// <param name="aiming">Whether the gattling aims at a target in this tick.</param>
		public bool Tick(bool aiming)
		{
			if (aiming)
				Value = Math.Min(Value + rateUp, stageEnds[^1]);
			else
				Value = Math.Max(Value - rateDown, 0);

			return UpdateStage();
		}

		/// <summary>
		/// Takes other stage ends, as a gattling promoted to elite does, and says whether the stage changed. The
		/// rate stays what it was, but no higher than the new last stage's end.
		/// </summary>
		/// <param name="stageEnds">The new stage ends, as <see cref="CheckStageEnds"/> accepts them.</param>
		public bool UseStageEnds(int[] stageEnds)
		{
			this.stageEnds = CopyOf(stageEnds);
			Value = Math.Min(Value, this.stageEnds[^1]);
			return UpdateStage();
		}

		/// <summary>Goes back to zero, in the first stage, and says whether the stage changed.</summary>
		public bool Reset()
		{
			Value = 0;
			return UpdateStage();
		}

		// Both the constructor and promotion refuse ends that could never be reached in order, and keep a copy so that
		// the caller's array can't change them later.
		static int[] CopyOf(int[] stageEnds)
		{
			var reason = CheckStageEnds(stageEnds);
			if (reason != null)
				throw new ArgumentException(reason, nameof(stageEnds));

			return (int[])stageEnds.Clone();
		}

		bool UpdateStage()
		{
			var stage = 0;

			// The last end is only the most the rate reaches: reaching it starts no further stage.
			for (var i = 0; i < stageEnds.Length - 1; i++)
				if (Value >= stageEnds[i])
					stage++;

			var changed = stage != Stage;
			Stage = stage;
			return changed;
		}
	}
}
