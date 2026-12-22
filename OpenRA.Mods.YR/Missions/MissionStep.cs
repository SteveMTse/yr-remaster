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
using OpenRA.Activities;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// One thing that a script has its team do. Its fields are loaded from the mission's rules, and a team that comes to it
	/// gets a copy of its own, which may keep what it likes from <see cref="Begin"/> on: teams share their scripts.
	/// </summary>
	public abstract class MissionStep
	{
		/// <summary>Has the team begin, as it comes to the step.</summary>
		public virtual void Begin(MissionTeam team) { }

		/// <summary>Whether the team goes on to the next step, asked on each tick after the one that it began in.</summary>
		public virtual bool IsDone(MissionTeam team)
		{
			return true;
		}

		/// <summary>Tells the step of a member that joined after it began.</summary>
		public virtual void OnJoined(MissionTeam team, Actor member) { }

		/// <summary>Tells the step that someone who is no friend of the team's hit one of its members.</summary>
		public virtual void OnAttacked(MissionTeam team, Actor member, Actor attacker) { }

		/// <summary>A copy for one team's way through its script.</summary>
		public MissionStep Copy()
		{
			return (MissionStep)MemberwiseClone();
		}
	}

	/// <summary>A step in which each member does a part of its own, and which is done once nobody is at one any more.</summary>
	public abstract class MemberStep : MissionStep
	{
		// The last activity that each member was given for its part. It is at its part while that is in its queue: one that
		// gets dropped from a queue never ends by itself.
		Dictionary<Actor, Activity> parts;

		/// <summary>Has <paramref name="member"/> do its part, and returns whether it has one.</summary>
		protected abstract bool Act(MissionTeam team, Actor member);

		/// <summary>Whether the team needn't wait for a member although it is still at its part.</summary>
		protected virtual bool IsCloseEnough(MissionTeam team, Actor member)
		{
			return false;
		}

		public override void Begin(MissionTeam team)
		{
			parts = new Dictionary<Actor, Activity>();

			// Whoever dies or changes hands over its part leaves the team.
			foreach (var member in team.Members.ToArray())
				SetToWork(team, member);
		}

		public override bool IsDone(MissionTeam team)
		{
			foreach (var member in team.Members)
				if (IsAtWork(member) && !IsCloseEnough(team, member))
					return false;

			return true;
		}

		public override void OnJoined(MissionTeam team, Actor member)
		{
			SetToWork(team, member);
		}

		/// <summary>Gives a member its part, in place of what it was doing.</summary>
		protected void SetToWork(MissionTeam team, Actor member)
		{
			parts.Remove(member);

			// Who rides in a transport goes where that goes.
			if (!member.IsInWorld || !Act(team, member))
				return;

			var part = member.CurrentActivity;
			while (part?.NextActivity != null)
				part = part.NextActivity;

			if (part != null)
				parts.Add(member, part);
		}

		/// <summary>Whether a member still does what it was given to do.</summary>
		protected bool IsAtWork(Actor member)
		{
			if (!parts.TryGetValue(member, out var part))
				return false;

			for (var activity = member.CurrentActivity; activity != null; activity = activity.NextActivity)
				if (activity == part)
					return true;

			return false;
		}
	}
}
