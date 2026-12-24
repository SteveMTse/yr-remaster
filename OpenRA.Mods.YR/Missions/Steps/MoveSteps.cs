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
using OpenRA.Mods.Common.Pathfinder;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step in which the members go somewhere, in the way that their team's type asks for, and which is done once each of
	/// them has stopped or is near enough.
	/// </summary>
	public abstract class TravelStep : MemberStep
	{
		CPos? destination;
		HashSet<Actor> fighting;

		/// <summary>Where the team goes, or null if there is no such place: the step is done at once then.</summary>
		protected abstract CPos? DestinationOf(MissionTeam team);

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

		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return destination != null;
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			if (destination is not CPos cell)
				return;

			var fights = AlwaysFights || (team.Info.IsAggressive && !team.Info.IgnoresAttacks) || fighting.Contains(member);
			TeamOrders.SendTo(member, cell, fights);
		}

		protected override bool IsCloseEnough(MissionTeam team, Actor member)
		{
			// Whoever is to put others down does so where the script sent it, not on the way there.
			return destination is CPos cell && team.Teams.IsNear(member, cell) && (member.TraitOrDefault<Cargo>()?.IsEmpty() ?? true);
		}
	}

	[Desc("The members go to a waypoint.")]
	public sealed class MoveToStep : TravelStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("Where they go.")]
		public readonly int Waypoint = 0;

		protected override CPos? DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Waypoint(Waypoint);
		}
	}

	/// <summary>A step in which the members go to a building of a type.</summary>
	public abstract class TravelToBuildingStep : TravelStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[Desc("Which one, if there are several.")]
		public readonly WhichBuilding Which = WhichBuilding.Nearest;

		/// <summary>The building, or null if there is none.</summary>
		protected abstract Actor GoalOf(MissionTeam team);

		protected override CPos? DestinationOf(MissionTeam team)
		{
			return GoalOf(team)?.Location;
		}
	}

	[Desc("The members go to a building of their own house's.")]
	public sealed class MoveToOwnBuildingStep : TravelToBuildingStep
	{
		protected override Actor GoalOf(MissionTeam team)
		{
			return TeamOrders.Choose(team, Type, owner => owner == team.Owner, Which);
		}
	}

	[Desc("The members go to a building that isn't their side's.")]
	public sealed class MoveToBuildingStep : TravelToBuildingStep
	{
		protected override Actor GoalOf(MissionTeam team)
		{
			return TeamOrders.ChooseOthers(team, Type, Which);
		}
	}

	[Desc("The members go to the middle of their own base.")]
	public sealed class RegroupAtOwnBaseStep : TravelStep
	{
		protected override CPos? DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Houses.BaseCenter(team.Owner);
		}
	}

	[Desc("The members go to where they are still safe from the enemy's base.")]
	public sealed class GatherAtEnemyBaseStep : TravelStep
	{
		protected override CPos? DestinationOf(MissionTeam team)
		{
			var houses = team.Teams.Mission.Houses;
			var enemy = houses.Enemy(team.Owner);
			if (enemy == null || houses.BaseCenter(enemy) is not CPos center)
				return null;

			// A team that is nearer than that already gathers where it is.
			var here = TeamOrders.LeaderOf(team).Location;
			var way = here - center;
			var safe = team.Teams.Info.SafeDistance;
			return way.Length > safe ? center + way * safe / way.Length : here;
		}
	}

	[Desc("The members gather where their leader stood as the step began. The leader isn't sent anywhere.")]
	public sealed class FollowFriendliesStep : TravelStep
	{
		Actor leader;

		public override void Begin(MissionTeam team)
		{
			leader = TeamOrders.LeaderOf(team);
			base.Begin(team);
		}

		protected override CPos? DestinationOf(MissionTeam team)
		{
			return leader.Location;
		}

		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return member != leader && base.HasToMove(team, member);
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			if (member != leader)
				base.Act(team, member);
		}
	}

	[Desc("The members go one way, drawn at random as the step begins, as far as their leader can drive straight on.",
		"If the leader can't drive, as an aircraft can't, none of them goes anywhere.")]
	public sealed class ScoutStep : TravelStep
	{
		protected override CPos? DestinationOf(MissionTeam team)
		{
			var leader = TeamOrders.LeaderOf(team);
			var way = CVec.Directions[team.State.Random.Next(CVec.Directions.Length)];
			var locomotor = leader.TraitOrDefault<Mobile>()?.Locomotor;
			var start = leader.Location;
			var goal = start;
			while (locomotor != null && CanStep(leader, locomotor, goal, goal + way))
				goal += way;

			return goal != start ? goal : null;
		}

		// As the pathfinder would: onto the map, up no cliff, and past nothing but what can be made to move aside.
		static bool CanStep(Actor leader, Locomotor locomotor, CPos from, CPos to)
		{
			var cost = locomotor.MovementCostToEnterCell(leader, from, to, BlockedByActor.Immovable, leader);
			return cost != PathGraph.MovementCostForUnreachableCell;
		}
	}

	/// <summary>A step in which some of the members leave the cells that they stand on.</summary>
	public abstract class RunApartStep : MemberStep
	{
		/// <summary>Whether a member that can move does.</summary>
		protected abstract bool Runs(Actor member);

		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return member.Info.HasTraitInfo<IMoveInfo>() && Runs(member);
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			if (HasToMove(team, member))
				member.QueueActivity(false, new Nudge(member));
		}
	}

	[Desc("The members leave the cells that they stand on.")]
	public sealed class ScatterStep : RunApartStep
	{
		protected override bool Runs(Actor member)
		{
			return true;
		}
	}

	[Desc("The infantry among the members runs apart.")]
	public sealed class PanicStep : RunApartStep
	{
		protected override bool Runs(Actor member)
		{
			return member.Trait<MissionActor>().Forces == MissionForces.Infantry;
		}
	}

	[Desc("Does nothing: Panic, which it is to end, is over once each has run from its cell and stands.")]
	public sealed class CalmDownStep : MissionStep { }

	[Desc("The members turn.")]
	public sealed class FaceStep : MemberStep
	{
		[Desc("Which way they look then.")]
		public readonly WAngle Facing = WAngle.Zero;

		protected override void Act(MissionTeam team, Actor member)
		{
			// Who is deployed stays as it stands.
			if (member.Info.HasTraitInfo<MobileInfo>() && !TeamOrders.IsDeployed(member))
				member.QueueActivity(false, new Turn(member, Facing));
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

		protected override CPos? DestinationOf(MissionTeam team)
		{
			return team.Teams.Mission.Waypoint(Waypoint);
		}
	}
}
