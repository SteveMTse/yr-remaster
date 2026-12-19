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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step in which the members go somewhere, in the way that their team's type asks for, and which is done once each of
	/// them has stopped or is near enough.
	/// </summary>
	public abstract class TravelStep : MemberStep
	{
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
			var fights = AlwaysFights || (team.Info.IsAggressive && !team.Info.IgnoresAttacks) || fighting.Contains(member);
			return TeamOrders.SendTo(member, destination, fights);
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

	[Desc("The members go to a building of their own house's.")]
	public sealed class MoveToOwnBuildingStep : TravelStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[Desc("Which one, if there are several.")]
		public readonly WhichBuilding Which = WhichBuilding.Nearest;

		protected override CPos DestinationOf(MissionTeam team)
		{
			return (TeamOrders.Choose(team, Type, owner => owner == team.Owner, Which) ?? team.Members[0]).Location;
		}
	}

	[Desc("The members go to the middle of their own base.")]
	public sealed class RegroupAtOwnBaseStep : TravelStep
	{
		protected override CPos DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Houses.BaseCenter(team.Owner) ?? team.Members[0].Location;
		}
	}

	[Desc("The members go to where they are still safe from the enemy's base.")]
	public sealed class GatherAtEnemyBaseStep : TravelStep
	{
		protected override CPos DestinationOf(MissionTeam team)
		{
			var houses = team.Teams.Mission.Houses;
			var here = team.Members[0].Location;
			var enemy = houses.Enemy(team.Owner);
			if (enemy == null || houses.BaseCenter(enemy) is not CPos center)
				return here;

			var way = here - center;
			var safe = team.Teams.Info.SafeDistance;
			return way.Length > safe ? center + way * safe / way.Length : here;
		}
	}

	[Desc("The members leave the cells that they stand on.")]
	public sealed class ScatterStep : MemberStep
	{
		protected override bool Act(MissionTeam team, Actor member)
		{
			if (!member.Info.HasTraitInfo<IMoveInfo>())
				return false;

			member.QueueActivity(false, new Nudge(member));
			return true;
		}
	}

	[Desc("The members turn.")]
	public sealed class FaceStep : MemberStep
	{
		[Desc("Which way they look then.")]
		public readonly WAngle Facing = WAngle.Zero;

		protected override bool Act(MissionTeam team, Actor member)
		{
			if (!member.Info.HasTraitInfo<MobileInfo>())
				return false;

			member.QueueActivity(false, new Turn(member, Facing));
			return true;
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
