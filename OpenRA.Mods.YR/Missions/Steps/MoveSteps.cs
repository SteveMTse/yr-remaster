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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step in which the members go somewhere, in the way that their team's type asks for, and which is done once each of
	/// them has stopped or is near enough.
	/// </summary>
	public abstract class TravelStep : MemberStep
	{
		// As many cells from the place as the engine has a unit stop that a person sends to one that others have taken.
		const int NearEnough = 8;

		CPos destination;
		HashSet<Actor> fighting;

		/// <summary>Where the team goes.</summary>
		protected abstract CPos DestinationOf(MissionTeam team);

		/// <summary>Whether the members stop to fight what they meet, whatever their team's type says.</summary>
		protected virtual bool AlwaysFights => false;

		public override void Begin(MissionTeam team)
		{
			destination = DestinationOf(team);
			fighting = new HashSet<Actor>();
			base.Begin(team);
		}

		public override void OnAttacked(MissionTeam team, Actor member, Actor attacker)
		{
			// From then on the member stops to fight, and goes on after that.
			if (!AlwaysFights && !team.Info.IsAggressive && IsAtWork(member) && fighting.Add(member))
				SetToWork(team, member);
		}

		protected override bool Act(MissionTeam team, Actor member)
		{
			var move = member.TraitOrDefault<IMove>();
			if (move == null)
				return false;

			var fights = AlwaysFights || (team.Info.IsAggressive && !team.Info.IgnoresAttacks) || fighting.Contains(member);
			member.QueueActivity(false, fights
				? new AttackMoveActivity(member, () => move.MoveTo(destination, NearEnough, evaluateNearestMovableCell: true))
				: move.MoveTo(destination, NearEnough, evaluateNearestMovableCell: true));

			return true;
		}

		protected override bool IsCloseEnough(MissionTeam team, Actor member)
		{
			return team.Teams.IsNear(member, destination);
		}
	}

	[Desc("The members go to a waypoint.")]
	public sealed class MoveToStep : TravelStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where they go.")]
		public readonly int Waypoint = 0;

		protected override CPos DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Waypoint(Waypoint);
		}
	}

	[Desc("The members go to a waypoint and stop to fight what they meet on the way.")]
	public sealed class PatrolToStep : TravelStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where they go.")]
		public readonly int Waypoint = 0;

		protected override bool AlwaysFights => true;

		protected override CPos DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Waypoint(Waypoint);
		}
	}
}
