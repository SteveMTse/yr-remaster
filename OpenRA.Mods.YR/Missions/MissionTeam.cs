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

		/// <summary>The house that the team belongs to; null in a unit test.</summary>
		public readonly Player Owner;

		/// <summary>The mission's time and variables.</summary>
		public readonly MissionState State;

		/// <summary>What ties the team to the world; null in a unit test.</summary>
		public readonly MissionTeams Teams;

		readonly IReadOnlyList<MissionStep> steps;
		readonly List<Actor> members = new();
		readonly List<string> lacking;

		// What each member was taken as: it may have become something else since.
		readonly Dictionary<Actor, string> types = new();

		MissionStep step;
		int next;

		public MissionTeam(MissionTeamInfo info, MissionScriptInfo script, MissionState state, Player owner, MissionTeams teams)
		{
			Info = info;
			State = state;
			Owner = owner;
			Teams = teams;
			steps = script?.Steps ?? Array.Empty<MissionStep>();
			lacking = new List<string>(info.Members);
		}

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

		/// <summary>Takes <paramref name="member"/> in as one of <paramref name="type"/>.</summary>
		public void Join(Actor member, string type)
		{
			lacking.Remove(type);
			members.Add(member);
			types.Add(member, type);
			step?.OnJoined(this, member);
		}

		/// <summary>Lets a member go that died, changed hands or was taken by another team.</summary>
		public void Leave(Actor member)
		{
			if (!types.Remove(member, out var type))
				return;

			members.Remove(member);
			if (!HasStarted || Info.ReplacesLosses)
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
			if (!Info.IgnoresAttacks)
				step?.OnAttacked(this, member, attacker);
		}

		/// <summary>Lets a tick go by. A team comes to one step in a tick at most, so a script may jump in circles.</summary>
		public void Tick()
		{
			if (IsOver)
				return;

			if (!HasStarted && lacking.Count == 0)
				Start();

			if (!HasStarted || (step != null && members.Count > 0 && !step.IsDone(this)))
				return;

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
