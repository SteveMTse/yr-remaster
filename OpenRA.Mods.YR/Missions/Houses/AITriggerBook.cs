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
using OpenRA.Support;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// How likely a computer's house is to draw each of a mission's AI triggers, and which one it draws. A trigger grows
	/// likelier as its teams succeed, and less likely as they fail.
	/// </summary>
	public sealed class AITriggerBook
	{
		/// <summary>The weight from which on a trigger goes before all others.</summary>
		const int UrgentWeight = 5000;

		readonly int successDelta;
		readonly int failureDelta;
		readonly int recordPercent;

		// In the order of the rules, for the same draws in every game with the same random numbers.
		readonly List<Entry> entries;

		/// <summary>The book of a mission that begins.</summary>
		/// <param name="triggers">The mission's AI triggers, in the order of its rules.</param>
		/// <param name="successDelta">What a success adds to a trigger's weight.</param>
		/// <param name="failureDelta">What a failure adds to it; below zero, as the original's rules have it.</param>
		/// <param name="recordPercent">How much a bad record counts for a failure, of a hundred.</param>
		public AITriggerBook(
			IEnumerable<MissionAITriggerInfo> triggers, int successDelta, int failureDelta, int recordPercent)
		{
			this.successDelta = successDelta;
			this.failureDelta = failureDelta;
			this.recordPercent = recordPercent;
			entries = triggers.Select(t => new Entry(t)).ToList();
		}

		/// <summary>How likely a trigger is now, beside the others.</summary>
		public int WeightOf(MissionAITriggerInfo trigger)
		{
			return entries.First(e => e.Trigger == trigger).Weight;
		}

		/// <summary>Draws one of the triggers that hold, by their weights; null if there is none to draw.</summary>
		public MissionAITriggerInfo Draw(Func<MissionAITriggerInfo, bool> holds, MersenneTwister random)
		{
			var holding = entries.Where(e => e.Weight > 0 && holds(e.Trigger)).ToList();
			var drawn = holding.FirstOrDefault(e => e.Weight >= UrgentWeight);
			if (drawn == null && holding.Count > 0)
			{
				var lot = random.Next(0, holding.Sum(e => e.Weight));
				drawn = holding.First(e => (lot -= e.Weight) < 0);
			}

			return drawn?.Trigger;
		}

		/// <summary>Takes note of how a team of a trigger's ended.</summary>
		public void Report(MissionAITriggerInfo trigger, bool hasSucceeded)
		{
			var entry = entries.First(e => e.Trigger == trigger);
			entry.Tries++;
			if (hasSucceeded)
				entry.Successes++;

			// A record above half helps a success, and one below makes a failure worse.
			var record = entry.Successes * (2 * entry.Successes - entry.Tries);
			var change = hasSucceeded
				? Math.Max(0, record / (2 * entry.Tries)) + successDelta
				: Math.Min(0, record * recordPercent / (200 * entry.Tries)) + failureDelta;

			entry.Weight = (entry.Weight + change).Clamp(trigger.LeastWeight, trigger.MostWeight);
		}

		sealed class Entry
		{
			public readonly MissionAITriggerInfo Trigger;
			public int Weight;
			public int Tries;
			public int Successes;

			public Entry(MissionAITriggerInfo trigger)
			{
				Trigger = trigger;
				Weight = trigger.Weight;
			}
		}
	}
}
