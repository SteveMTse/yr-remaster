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
using System.Linq;

namespace OpenRA.Mods.YR
{
	/// <summary>
	/// The mod's game speeds as the steps of a slider, slowest first, which a single player may move through while playing,
	/// as the original's speed slider (D-417).
	/// </summary>
	public sealed class GameSpeedSteps
	{
		/// <summary>The speeds, slowest first: those with longer ticks come earlier.</summary>
		public readonly IReadOnlyList<KeyValuePair<string, GameSpeed>> Steps;

		public GameSpeedSteps(IReadOnlyDictionary<string, GameSpeed> speeds)
		{
			if (speeds.Count == 0)
				throw new ArgumentException("A slider needs at least one speed.", nameof(speeds));

			Steps = speeds
				.OrderByDescending(s => s.Value.Timestep)
				.ThenBy(s => s.Key, StringComparer.Ordinal)
				.ToList();
		}

		/// <summary>The step whose ticks are nearest in length to <paramref name="timestep"/>; the faster of two as near.</summary>
		public int StepOf(int timestep)
		{
			var best = 0;
			for (var i = 1; i < Steps.Count; i++)
				if (Math.Abs(Steps[i].Value.Timestep - timestep) <= Math.Abs(Steps[best].Value.Timestep - timestep))
					best = i;

			return best;
		}

		/// <summary>The step that a slider's value stands nearest, within the steps there are.</summary>
		public int StepAt(float value)
		{
			return Math.Clamp((int)MathF.Round(value, MidpointRounding.AwayFromZero), 0, Steps.Count - 1);
		}
	}
}
