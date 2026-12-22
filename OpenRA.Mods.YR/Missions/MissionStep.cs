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
		/// <summary>What a member was given to do last.</summary>
		sealed class Part
		{
			/// <summary>Whether the member only packs up as yet, for a part that it has to move for.</summary>
			public readonly bool IsPackingUp;

			// The member is at its part while this is in its queue: one that gets dropped from a queue never ends by itself.
			readonly Activity last;

			readonly Standstill standstill = new();

			public Part(Activity last, bool isPackingUp)
			{
				this.last = last;
				IsPackingUp = isPackingUp;
			}

			public bool HasMember(Actor member)
			{
				for (var activity = member.CurrentActivity; activity != null; activity = activity.NextActivity)
					if (activity == last)
						return true;

				return false;
			}

			/// <summary>Takes a look at how the member gets on, and returns whether it doesn't.</summary>
			public bool IsStuck(Actor member)
			{
				return TeamOrders.IsStuck(member, standstill);
			}
		}

		Dictionary<Actor, Part> parts;
		int lookTicks;

		/// <summary>Has <paramref name="member"/> do its part. It has none if it begins nothing new.</summary>
		protected abstract void Act(MissionTeam team, Actor member);

		/// <summary>Whether a member has to leave its place for its part. One that is deployed packs up first then.</summary>
		protected virtual bool HasToMove(MissionTeam team, Actor member)
		{
			return false;
		}

		/// <summary>Whether the team needn't wait for a member although it is still at its part.</summary>
		protected virtual bool IsCloseEnough(MissionTeam team, Actor member)
		{
			return false;
		}

		/// <summary>Whether a member that is no longer at its part did it. One that didn't begins it again.</summary>
		protected virtual bool IsThrough(MissionTeam team, Actor member)
		{
			return true;
		}

		/// <summary>Whether a member goes on with its part however long it gets nowhere with it.</summary>
		protected virtual bool IsPatient => false;

		/// <summary>Whether a member can't do its part any more.</summary>
		protected virtual bool HasToGiveUp(Actor member)
		{
			return false;
		}

		public override void Begin(MissionTeam team)
		{
			parts = new Dictionary<Actor, Part>();
			lookTicks = TeamOrders.LookInterval;

			// Whoever dies or changes hands over its part leaves the team.
			foreach (var member in team.Members.ToArray())
				SetToWork(team, member);
		}

		public override bool IsDone(MissionTeam team)
		{
			var looks = --lookTicks <= 0;
			if (looks)
				lookTicks = TeamOrders.LookInterval;

			var isDone = true;
			for (var i = 0; i < team.Members.Count; i++)
				isDone &= IsDoneBy(team, team.Members[i], looks);

			return isDone;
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
			if (!member.IsInWorld)
				return;

			var before = LastActivity(member);
			var packsUp = HasToMove(team, member) && TeamOrders.PackUp(member);
			if (!packsUp)
				Act(team, member);

			var last = LastActivity(member);
			if (last != null && last != before)
				parts.Add(member, new Part(last, packsUp));
		}

		/// <summary>Whether a member still does what it was given to do.</summary>
		protected bool IsAtWork(Actor member)
		{
			return parts.TryGetValue(member, out var part) && part.HasMember(member);
		}

		/// <summary>Takes a member off its part, whether it did it or not.</summary>
		protected void Release(Actor member)
		{
			parts.Remove(member);
			TeamOrders.Stop(member);
		}

		bool IsDoneBy(MissionTeam team, Actor member, bool looks)
		{
			if (!parts.TryGetValue(member, out var part))
				return true;

			if (part.HasMember(member))
			{
				if (!looks || IsPatient || !(part.IsStuck(member) || HasToGiveUp(member)))
					return IsCloseEnough(team, member);

				Release(member);
				return true;
			}

			if (!part.IsPackingUp && IsThrough(team, member))
				return true;

			if (part.IsPackingUp || looks)
				SetToWork(team, member);

			return !parts.ContainsKey(member);
		}

		static Activity LastActivity(Actor member)
		{
			var last = member.CurrentActivity;
			while (last?.NextActivity != null)
				last = last.NextActivity;

			return last;
		}
	}
}
