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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// One trigger as a game plays it. It looks at its events while it is enabled, and remembers those that passed in a
	/// moment until it starts over. While a variable it asks for isn't as it wants, nothing counts and its clock waits.
	/// </summary>
	public sealed class MissionTrigger
	{
		public readonly MissionTriggerInfo Info;
		public readonly MissionTag Tag;

		/// <summary>The mission's time, variables and other triggers.</summary>
		public readonly MissionState State;

		/// <summary>The world that the mission is played in, with its houses; null in a unit test.</summary>
		public readonly MissionTriggers Mission;

		readonly MissionEvent[] conditions;
		readonly MissionEvent[] events;
		readonly bool[] remembered;

		// The carriers that had each of the events happen to them, where the tag is for all of its carriers.
		readonly HashSet<Actor>[] met;
		int enabledAt;
		bool isHeld;

		// As the map has it, and then as the last action did that was about it, also once its tag is over.
		bool isEnabled;
		bool isDestroyed;

		public MissionTrigger(MissionTriggerInfo info, MissionTag tag, MissionState state, MissionTriggers mission)
			: this(info, tag, state, mission, info.Enabled) { }

		/// <summary>
		/// Makes a trigger anew with its tag. What actions did to the one before still holds: a mission ends a row of teams by
		/// taking away the trigger that brings the next, whether or not one of them is there just then.
		/// </summary>
		public MissionTrigger(MissionTrigger before, MissionTag tag)
			: this(before.Info, tag, before.State, before.Mission, before.isEnabled)
		{
			isDestroyed = before.isDestroyed;
		}

		MissionTrigger(MissionTriggerInfo info, MissionTag tag, MissionState state, MissionTriggers mission, bool startsEnabled)
		{
			Info = info;
			Tag = tag;
			State = state;
			Mission = mission;

			var copies = info.Events.Select(e => e.Copy()).ToArray();
			conditions = copies.Where(e => e.IsCondition).ToArray();
			events = copies.Where(e => !e.IsCondition).ToArray();
			remembered = new bool[events.Length];
			met = events.Select(_ => new HashSet<Actor>()).ToArray();

			ListensTo = events.Aggregate(Occurrence.None, (all, e) => all | e.ListensTo);
			if (startsEnabled)
				Enable();
		}

		/// <summary>The house that the trigger acts for; null if it acts for nobody.</summary>
		public Player House => Info.House == null ? null : Mission.House(Info.House);

		/// <summary>Everything that one of its events listens for.</summary>
		public Occurrence ListensTo { get; }

		/// <summary>Whether the trigger looks at its events.</summary>
		public bool IsEnabled => isEnabled && !IsGone;

		/// <summary>Whether the trigger is out of the game, so that nothing can enable it again.</summary>
		public bool IsGone => isDestroyed || Tag.IsOver;

		/// <summary>Whether its actions are running.</summary>
		public bool IsRunning { get; private set; }

		/// <summary>
		/// Called once for each trigger of the map as the game begins, whether or not it is enabled then; not for one that its
		/// tag makes anew.
		/// </summary>
		public void WatchFromStart()
		{
			foreach (var e in conditions)
				e.WatchFromStart(this);

			foreach (var e in events)
				e.WatchFromStart(this);
		}

		/// <summary>
		/// Has the trigger look at its events from the next tick on, as everything that this one looks at happened before;
		/// nothing if it is enabled already.
		/// </summary>
		public void Enable()
		{
			if (isEnabled || isDestroyed)
				return;

			isEnabled = true;
			enabledAt = State.Now;
			StartOver();
		}

		public void Disable()
		{
			isEnabled = false;
		}

		public void Destroy()
		{
			isDestroyed = true;
		}

		/// <summary>Forgets what happened so far and starts the clock again.</summary>
		public void StartOver()
		{
			isHeld = false;
			Array.Clear(remembered, 0, remembered.Length);
			foreach (var carriers in met)
				carriers.Clear();

			foreach (var e in events)
				e.StartClock(State);
		}

		/// <summary>
		/// Looks at each event that isn't remembered, and returns whether the trigger springs. Something that happened is
		/// only for a trigger that listens for it. One without events waits for something to force it.
		/// </summary>
		public bool Look(in MissionMoment moment)
		{
			if (!IsEnabled || enabledAt == State.Now || Info.Events.Count == 0)
				return false;

			if (moment.Occurrence != Occurrence.None && (ListensTo & moment.Occurrence) == Occurrence.None)
				return false;

			foreach (var condition in conditions)
			{
				if (condition.IsMet(this, moment))
					continue;

				isHeld = true;
				return false;
			}

			if (isHeld)
				StartOver();

			var isMet = true;
			for (var i = 0; i < events.Length; i++)
				isMet &= (remembered[i] && IsMetForAll(met[i])) || IsMetNow(i, moment);

			return isMet;
		}

		/// <summary>Runs the actions in their order.</summary>
		public void Run()
		{
			IsRunning = true;
			foreach (var action in Info.Actions)
				action.Run(this);

			IsRunning = false;
		}

		bool IsMetNow(int number, in MissionMoment moment)
		{
			var e = events[number];
			if (e.ListensTo == Occurrence.None)
				return e.IsMet(this, moment);

			remembered[number] = false;
			if ((e.ListensTo & moment.Occurrence) == Occurrence.None || !e.IsMet(this, moment))
				return false;

			if (moment.Carrier == null)
				met[number].Clear();
			else if (Tag.Info.Repeat == MissionRepeat.OnceAll)
				met[number].Add(moment.Carrier);

			return remembered[number] = IsMetForAll(met[number]);
		}

		// A tag for all of its carriers waits until each of those that carry it by now has had the event happen to it. What
		// happened to none of them goes for all.
		bool IsMetForAll(HashSet<Actor> carriers)
		{
			return carriers.Count == 0 || Tag.Carriers.All(carriers.Contains);
		}
	}
}
