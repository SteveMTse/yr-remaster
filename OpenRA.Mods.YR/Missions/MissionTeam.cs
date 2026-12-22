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
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// One team as a game plays it: who is in it, whom it still lacks, and how far it has come in its script. It starts once
	/// it is full, takes the steps one after the other, and is over after the last, or when nobody is left in it.
	/// </summary>
	public sealed class MissionTeam
	{
		public readonly MissionTeamInfo Info;

		/// <summary>The mission's time and variables.</summary>
		public readonly MissionState State;

		/// <summary>What ties the team to the world; null in a unit test.</summary>
		public readonly MissionTeams Teams;

		/// <summary>The mission's tick in which the team was made.</summary>
		public readonly int MadeAt;

		/// <summary>The tag that the members carry, or null.</summary>
		public readonly MissionTag Tag;

		readonly bool startsWhenFull;
		readonly List<Actor> members = new();
		readonly List<string> lacking;

		// What each member was taken as, null for one beside those that the type asks for. It may be something else by now.
		readonly Dictionary<Actor, string> types = new();

		IReadOnlyList<MissionStep> steps;
		MissionStep step;
		int next;

		/// <summary>
		/// A team without members. It starts by itself once it is full unless <paramref name="startsWhenFull"/> is false: a
		/// team that is brought in has to arrive first.
		/// </summary>
		public MissionTeam(MissionTeamInfo info, MissionScriptInfo script, MissionState state, Player owner, MissionTeams teams,
			bool startsWhenFull = true)
		{
			Info = info;
			State = state;
			Owner = owner;
			Teams = teams;
			MadeAt = state.Now;
			Tag = info.Tag != null ? state.TagForTeam(info.Tag) : null;
			this.startsWhenFull = startsWhenFull;
			steps = script?.Steps ?? Array.Empty<MissionStep>();
			lacking = new List<string>(info.Members);
		}

		/// <summary>The house that the team belongs to; null in a unit test.</summary>
		public Player Owner { get; private set; }

		/// <summary>The members, in the order in which they joined.</summary>
		public IReadOnlyList<Actor> Members => members;

		/// <summary>The types that the team is still to be given, one for each member that it lacks.</summary>
		public IReadOnlyList<string> Lacking => lacking;

		/// <summary>Whether the team has begun its script.</summary>
		public bool HasStarted { get; private set; }

		/// <summary>Whether the team is to break up.</summary>
		public bool IsOver { get; private set; }

		/// <summary>Whether the script said that the team did what it was made for.</summary>
		public bool HasSucceeded { get; private set; }

		/// <summary>Whether an order that a member is given now is the team's own, and no person's.</summary>
		public bool IsCommanding { get; private set; }

		/// <summary>
		/// Takes <paramref name="member"/> in as one of <paramref name="type"/>, or as one beside those that the team's type
		/// asks for if that is null.
		/// </summary>
		public void Join(Actor member, string type)
		{
			lacking.Remove(type);
			members.Add(member);
			types.Add(member, type);
			SetToWork(member);
		}

		/// <summary>Has a member begin its part of the step that the team is at, as if it had just come to it.</summary>
		public void SetToWork(Actor member)
		{
			if (IsOver)
				return;

			IsCommanding = true;
			step?.OnJoined(this, member);
			IsCommanding = false;
		}

		/// <summary>Lets a member go that died, changed hands or was taken by another team.</summary>
		public void Leave(Actor member)
		{
			if (!types.Remove(member, out var type))
				return;

			members.Remove(member);
			if (type != null && (!HasStarted || Info.ReplacesLosses))
				lacking.Add(type);
		}

		/// <summary>Puts what a member turned into in its place.</summary>
		public void Replace(Actor member, Actor successor)
		{
			types.Remove(member, out var type);
			types.Add(successor, type);
			members[members.IndexOf(member)] = successor;
		}

		/// <summary>Has the team begin its script with the members that it has.</summary>
		public void Start()
		{
			HasStarted = true;
		}

		/// <summary>Has the team go on at another line of its script, numbered from 0.</summary>
		public void JumpTo(int line)
		{
			next = line;
		}

		/// <summary>Has the team leave its script and go on with another, with the members that it has.</summary>
		public void Follow(MissionScriptInfo script)
		{
			steps = script.Steps;
			next = 0;
		}

		/// <summary>Has the team go over to another house with all its members, and on with its script as that house's.</summary>
		public void GoOverTo(Player house)
		{
			Owner = house;
			foreach (var member in members)
				member.Trait<MissionActor>().GiveTo(house);
		}

		/// <summary>Counts what the team does as a success, for the AI trigger that had it made.</summary>
		public void Succeed()
		{
			HasSucceeded = true;
		}

		/// <summary>Has the team break up.</summary>
		public void End()
		{
			IsOver = true;
		}

		/// <summary>Tells the team that someone who is no friend of its house's hit one of its members.</summary>
		public void OnAttacked(Actor member, Actor attacker)
		{
			if (Info.IgnoresAttacks)
				return;

			IsCommanding = true;
			step?.OnAttacked(this, member, attacker);
			IsCommanding = false;
		}

		/// <summary>Lets a tick go by. A team comes to one step in a tick at most, so a script may jump in circles.</summary>
		public void Tick()
		{
			if (IsOver)
				return;

			if (!HasStarted && startsWhenFull && lacking.Count == 0)
				Start();

			if (!HasStarted)
				return;

			IsCommanding = true;
			if (step == null || members.Count == 0 || step.IsDone(this))
				GoOn();

			IsCommanding = false;
		}

		void GoOn()
		{
			if (members.Count == 0 || next >= steps.Count)
			{
				End();
				return;
			}

			step = steps[next++].Copy();
			step.Begin(this);
		}
	}
}
