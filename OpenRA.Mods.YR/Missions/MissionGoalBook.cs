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

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// Which of a mission's goals the player has, and which of them are reached, as its triggers spring. The engine ends
	/// the game with the last required goal, and a mission ends when its triggers say so: until then that one is held
	/// back.
	/// </summary>
	public sealed class MissionGoalBook
	{
		readonly IReadOnlyList<MissionGoalInfo> goals;
		readonly Action<MissionGoalInfo> onGiven;
		readonly Action<MissionGoalInfo> onReached;

		readonly HashSet<MissionGoalInfo> given = new();
		readonly HashSet<MissionGoalInfo> shownToBeReached = new();
		readonly HashSet<MissionGoalInfo> reached = new();

		/// <summary>The book of a mission that begins, with the goals that are there from the start.</summary>
		/// <param name="goals">Every goal of the mission.</param>
		/// <param name="onGiven">Told of each goal that the player gets.</param>
		/// <param name="onReached">Told of each goal that the player has reached.</param>
		public MissionGoalBook(
			IReadOnlyList<MissionGoalInfo> goals, Action<MissionGoalInfo> onGiven, Action<MissionGoalInfo> onReached)
		{
			this.goals = goals;
			this.onGiven = onGiven;
			this.onReached = onReached;

			foreach (var goal in goals)
				if (goal.GivenBy.Length == 0)
					Give(goal);
		}

		/// <summary>The first required goal that the player has and hasn't reached: the one that a defeat fails.</summary>
		public MissionGoalInfo FirstOpen => goals.First(IsOpenAndRequired);

		/// <summary>Gives the player the goals that a trigger brings, then closes those that it shows to be reached.</summary>
		public void Note(string trigger)
		{
			foreach (var goal in goals)
			{
				if (goal.GivenBy.Contains(trigger))
					Give(goal);

				if (goal.ReachedBy.Contains(trigger))
					shownToBeReached.Add(goal);
			}

			foreach (var goal in goals)
				if (shownToBeReached.Contains(goal) && !IsHeldBack(goal))
					Reach(goal);
		}

		/// <summary>Closes every goal that the player has, but for an optional one that no trigger showed to be reached.</summary>
		public void Win()
		{
			foreach (var goal in goals)
				if (goal.IsRequired || goal.ReachedBy.Length == 0)
					Reach(goal);
		}

		void Give(MissionGoalInfo goal)
		{
			if (given.Add(goal))
				onGiven(goal);
		}

		void Reach(MissionGoalInfo goal)
		{
			if (given.Contains(goal) && reached.Add(goal))
				onReached(goal);
		}

		bool IsHeldBack(MissionGoalInfo goal)
		{
			return goal.IsRequired && !goals.Any(other => other != goal && IsOpenAndRequired(other));
		}

		bool IsOpenAndRequired(MissionGoalInfo goal)
		{
			return goal.IsRequired && given.Contains(goal) && !reached.Contains(goal);
		}
	}
}
