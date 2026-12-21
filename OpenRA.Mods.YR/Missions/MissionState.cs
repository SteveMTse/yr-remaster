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
using OpenRA.Support;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A mission as a game plays it, apart from the world: its time, its variables, the countdown, its tags and what
	/// happened to them since the last tick.
	/// </summary>
	public sealed class MissionState
	{
		/// <summary>The difficulty that the mission is played at.</summary>
		public readonly string Difficulty;

		/// <summary>The world's own generator, so that every machine draws the same.</summary>
		public readonly MersenneTwister Random;

		/// <summary>The variables of this mission, which its map names.</summary>
		public readonly MissionVariables Locals;

		/// <summary>The variables that the missions of a campaign share.</summary>
		public readonly MissionVariables Globals;

		public readonly MissionCountdown Countdown = new();

		readonly MissionTag[] tags;
		readonly Dictionary<string, MissionTag> tagsById;
		readonly Dictionary<string, MissionTrigger> triggersById;
		readonly List<string> notPlayed = new();

		List<(MissionTag Tag, MissionMoment Moment)> raised = new();
		List<(MissionTag Tag, MissionMoment Moment)> looking = new();

		/// <summary>The mission at its start: every variable at its first value, every tag without carriers yet.</summary>
		/// <param name="info">The mission's data.</param>
		/// <param name="difficulty">The difficulty it is played at, which some of its triggers don't have.</param>
		/// <param name="random">The world's own generator.</param>
		/// <param name="mission">What ties the mission to the world, which its triggers find it through.</param>
		public MissionState(MissionTriggersInfo info, string difficulty, MersenneTwister random, MissionTriggers mission)
		{
			Difficulty = difficulty;
			Random = random;
			Locals = new MissionVariables(info.Locals);
			Globals = new MissionVariables(info.Globals);

			tags = info.Tags.Select(t => new MissionTag(t, difficulty, this, mission)).ToArray();
			tagsById = tags.ToDictionary(t => t.Info.Id);
			triggersById = tags.SelectMany(t => t.Triggers).ToDictionary(t => t.Info.Id);
		}

		/// <summary>Raised as a trigger springs, before its actions run.</summary>
		public event Action<MissionTrigger> Sprung = _ => { };

		/// <summary>The ticks that the mission has lasted.</summary>
		public int Now { get; private set; }

		/// <summary>Whether the mission is won or lost. Nothing springs from then on.</summary>
		public bool IsOver { get; private set; }

		/// <summary>How many times one of the triggers sprang.</summary>
		public int Springs { get; private set; }

		public IReadOnlyList<MissionTag> Tags => tags;

		/// <summary>The events, actions and steps that came up so far and that nothing plays, each once.</summary>
		public IReadOnlyList<string> NotPlayed => notPlayed;

		public MissionTag Tag(string id)
		{
			return tagsById[id];
		}

		/// <summary>
		/// The tag with this ID for a team that is made now. One that has sprung for the last time is made anew and takes the
		/// place of the old one, which stays with those who carry it and does nothing any more.
		/// </summary>
		public MissionTag TagForTeam(string id)
		{
			var tag = tagsById[id];
			if (!tag.IsSpent)
				return tag;

			var anew = new MissionTag(tag);
			tags[Array.IndexOf(tags, tag)] = anew;
			tagsById[id] = anew;
			foreach (var trigger in anew.Triggers)
				triggersById[trigger.Info.Id] = trigger;

			return anew;
		}

		/// <summary>The trigger with this ID, or null if the mission's difficulty doesn't have it.</summary>
		public MissionTrigger Trigger(string id)
		{
			return triggersById.GetValueOrDefault(id);
		}

		/// <summary>Has the tag's triggers look at something that happened, on the next tick. Nothing does once it is over.</summary>
		public void Raise(MissionTag tag, in MissionMoment moment)
		{
			if (!IsOver)
				raised.Add((tag, moment));
		}

		/// <summary>Raises something that happened to nobody in particular with every tag that listens for it.</summary>
		public void RaiseWithAll(in MissionMoment moment)
		{
			foreach (var tag in tags)
				if ((tag.ListensTo & moment.Occurrence) != Occurrence.None)
					Raise(tag, moment);
		}

		/// <summary>Raises something that happened on these cells with every tag on one of them that listens for it.</summary>
		public void RaiseAt(IReadOnlyCollection<CPos> cells, in MissionMoment moment)
		{
			foreach (var tag in tags)
				if ((tag.ListensTo & moment.Occurrence) != Occurrence.None && tag.Info.Cells.Any(cells.Contains))
					Raise(tag, moment);
		}

		/// <summary>Ends the mission. The trigger whose actions run meanwhile still goes through the rest of them.</summary>
		public void End()
		{
			IsOver = true;
		}

		/// <summary>
		/// Lets a tick go by. The triggers look at each thing that happened since the last one, in its order, and then at how
		/// things stand.
		/// </summary>
		public void Tick()
		{
			if (IsOver)
				return;

			Now++;
			if (Countdown.Tick())
				RaiseWithAll(new MissionMoment(Occurrence.CountdownOver));

			// What the triggers raise by what they do is for the next tick.
			(raised, looking) = (looking, raised);
			foreach (var (tag, moment) in looking)
			{
				tag.Look(moment);
				if (moment.Occurrence is Occurrence.Destroyed or Occurrence.UsedUp)
					tag.Detach(moment.Carrier);
			}

			looking.Clear();
			foreach (var tag in tags)
				tag.Look(default);
		}

		/// <summary>Notes that an event, action or step came up that nothing plays.</summary>
		public void ReportNotPlayed(string name)
		{
			if (!notPlayed.Contains(name))
				notPlayed.Add(name);
		}

		/// <summary>Counts a trigger that springs, and tells whoever waits for it.</summary>
		public void ReportSprung(MissionTrigger trigger)
		{
			Springs++;
			Sprung(trigger);
		}
	}
}
