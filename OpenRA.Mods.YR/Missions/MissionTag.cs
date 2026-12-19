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

using System.Collections.Generic;
using System.Linq;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>One tag as a game plays it: what carries it now, and what becomes of its triggers when one springs.</summary>
	public sealed class MissionTag
	{
		public readonly MissionTagInfo Info;

		readonly MissionState state;
		readonly MissionTrigger[] triggers;
		readonly List<Actor> carriers = new();

		/// <summary>Makes the tag with those of its triggers that the mission's <paramref name="difficulty"/> has.</summary>
		public MissionTag(MissionTagInfo info, string difficulty, MissionState state, MissionTriggers mission)
		{
			Info = info;
			this.state = state;
			triggers = info.Triggers
				.Where(t => t.Difficulties.Count == 0 || t.Difficulties.Contains(difficulty))
				.Select(t => new MissionTrigger(t, this, state, mission))
				.ToArray();

			ListensTo = triggers.Aggregate(Occurrence.None, (all, t) => all | t.ListensTo);
		}

		public IReadOnlyList<MissionTrigger> Triggers => triggers;

		/// <summary>Everything that one of its triggers listens for.</summary>
		public Occurrence ListensTo { get; }

		/// <summary>The actors that carry the tag now, in the order they came to it.</summary>
		public IReadOnlyList<Actor> Carriers => carriers;

		public void Attach(Actor carrier)
		{
			carriers.Add(carrier);
		}

		public void Detach(Actor carrier)
		{
			carriers.Remove(carrier);
		}

		/// <summary>Takes the tag's triggers out of the game.</summary>
		public void Destroy()
		{
			foreach (var trigger in triggers)
				trigger.Destroy();
		}

		/// <summary>
		/// Has each trigger look, and runs those that spring. They look one after the other, so more than one may spring
		/// before a tag that does so only once goes.
		/// </summary>
		public void Look(in MissionMoment moment)
		{
			var sprang = false;
			foreach (var trigger in triggers)
			{
				if (!trigger.Look(moment))
					continue;

				if (Info.Repeat == MissionRepeat.OnceAll && IsCarriedOnAfter(moment.Carrier))
				{
					trigger.StartOver();
					continue;
				}

				sprang = true;
				Spring(trigger, moment);
			}

			if (sprang && Info.Repeat != MissionRepeat.Always)
				Destroy();
		}

		/// <summary>
		/// Springs a trigger of the tag, whatever its events say and whether it is enabled or not; nothing if it is gone, or
		/// if one of its own actions led back here.
		/// </summary>
		public void Force(MissionTrigger trigger, in MissionMoment moment)
		{
			if (trigger.IsGone || trigger.IsRunning)
				return;

			Spring(trigger, moment);
			if (Info.Repeat != MissionRepeat.Always)
				Destroy();
		}

		void Spring(MissionTrigger trigger, in MissionMoment moment)
		{
			if (state.IsOver)
				return;

			state.ReportSprung(trigger);
			trigger.Run(moment);
			trigger.StartOver();
		}

		// The carrier that met the events has had its turn, and lets go of the tag.
		bool IsCarriedOnAfter(Actor carrier)
		{
			if (carrier == null)
				return false;

			carriers.Remove(carrier);
			return carriers.Count > 0;
		}
	}
}
