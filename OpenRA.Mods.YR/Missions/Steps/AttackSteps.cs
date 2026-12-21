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
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The members go for what is nearest to the team of a kind, all for the same, and then for the next. Who can do nothing",
		"to it comes along.")]
	public sealed class AttackStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("The kind.")]
		public readonly AttackTarget Target = AttackTarget.None;

		Actor quarry;
		bool foundNone;
		int lookTicks;

		// How each member gets on that goes for the quarry, and the quarries that nobody got to.
		Dictionary<Actor, Standstill> standstills;
		HashSet<Actor> givenUp;

		public override void Begin(MissionTeam team)
		{
			standstills = new Dictionary<Actor, Standstill>();
			givenUp = new HashSet<Actor>();
		}

		public override bool IsDone(MissionTeam team)
		{
			var isGone = quarry != null && (quarry.IsDead || !quarry.IsInWorld || team.Owner.IsAlliedWith(quarry.Owner));
			if (--lookTicks > 0 && !isGone)
				return false;

			// Only now is the step done that found nothing: a script that jumps back to it doesn't search in every tick then.
			if (foundNone)
				return true;

			lookTicks = TeamOrders.LookInterval;
			var isNew = quarry == null || isGone || !GetsOn(team);
			if (isNew)
			{
				quarry = Nearest(team);
				foundNone = quarry == null;
				standstills.Clear();
			}

			foreach (var member in team.Members.ToArray())
			{
				if (foundNone)
					TeamOrders.Stop(member);
				else if (isNew || member.IsIdle || !IsAtEase(member))
					SetOnQuarry(member);
			}

			return false;
		}

		public override void OnJoined(MissionTeam team, Actor member)
		{
			if (quarry != null)
				SetOnQuarry(member);
		}

		void SetOnQuarry(Actor member)
		{
			if (!member.IsInWorld || (!IsAtEase(member) && TeamOrders.PackUp(member)))
				return;

			// A plane that nothing will arm again flies along with the others.
			if (TeamOrders.IsSpent(member) || ClickOrders.Give(member, OpenRA.Traits.Target.FromActor(quarry)) == null)
				TeamOrders.SendTo(member, quarry.Location, true);
		}

		// Who is deployed stays so while the quarry is in its range.
		bool IsAtEase(Actor member)
		{
			return !TeamOrders.IsDeployed(member) || TeamOrders.IsInRange(member, OpenRA.Traits.Target.FromActor(quarry));
		}

		/// <summary>Whether one of the members can still do something to the quarry, and they haven't stood there for long.</summary>
		bool GetsOn(MissionTeam team)
		{
			var canHit = false;
			var isStuck = true;
			foreach (var member in team.Members)
			{
				if (TeamOrders.IsSpent(member) || !TeamOrders.CanClickOn(member, quarry))
					continue;

				canHit = true;
				if (!standstills.TryGetValue(member, out var standstill))
					standstills.Add(member, standstill = new Standstill());

				isStuck &= TeamOrders.IsStuck(member, standstill);
			}

			if (canHit && isStuck)
				givenUp.Add(quarry);

			return canHit && !isStuck;
		}

		Actor Nearest(MissionTeam team)
		{
			// What one member can do goes for each of its type that a way leads to from there.
			var asked = new List<Actor>();
			foreach (var member in team.Members)
				if (member.IsInWorld && !TeamOrders.IsSpent(member)
					&& !asked.Any(a => a.Info.Name == member.Info.Name && TeamOrders.IsWayTo(a, member.Location)))
					asked.Add(member);

			return Quarries.Nearest(team, Target, a => !givenUp.Contains(a) && asked.Any(m => TeamOrders.CanClickOn(m, a)));
		}
	}

	/// <summary>A step in which the members go for one thing, until it is gone or another's.</summary>
	public abstract class AssaultStep : MemberStep
	{
		Target target;

		/// <summary>What the members go for; invalid if it isn't there.</summary>
		protected abstract Target TargetOf(MissionTeam team);

		public override void Begin(MissionTeam team)
		{
			target = TargetOf(team);
			base.Begin(team);
		}

		public override bool IsDone(MissionTeam team)
		{
			return target.Type == TargetType.Invalid || base.IsDone(team);
		}

		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return CanGo(member) && !TeamOrders.IsInRange(member, target);
		}

		protected override bool HasToGiveUp(Actor member)
		{
			return TeamOrders.IsSpent(member);
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			if (CanGo(member))
				TeamOrders.GoFor(member, target);
		}

		bool CanGo(Actor member)
		{
			return target.Type != TargetType.Invalid && TeamOrders.CanGoFor(member, target);
		}
	}

	[Desc("The members go for the building at a waypoint. If there is none, each fires a salvo at the ground there.")]
	public sealed class AttackAtStep : AssaultStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("The waypoint.")]
		public readonly int Waypoint = 0;

		protected override Target TargetOf(MissionTeam team)
		{
			var cell = team.Teams.Mission.Waypoint(Waypoint);
			var building = TeamOrders.BuildingAt(team.Teams.World, cell);
			return building != null ? Target.FromActor(building) : Target.FromCell(team.Teams.World, cell);
		}
	}

	[Desc("The members go for the building at a waypoint.")]
	public sealed class AttackBuildingAtStep : AssaultStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Waypoint)]
		[Desc("The waypoint.")]
		public readonly int Waypoint = 0;

		protected override Target TargetOf(MissionTeam team)
		{
			var building = TeamOrders.BuildingAt(team.Teams.World, team.Teams.Mission.Waypoint(Waypoint));
			return building != null ? Target.FromActor(building) : Target.Invalid;
		}
	}

	[Desc("The members go for a building of a type that isn't their side's.")]
	public sealed class AttackBuildingStep : AssaultStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The type.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[Desc("Which one, if there are several.")]
		public readonly WhichBuilding Which = WhichBuilding.Nearest;

		protected override Target TargetOf(MissionTeam team)
		{
			var building = TeamOrders.Choose(team, Type, owner => !team.Owner.IsAlliedWith(owner), Which);
			return building != null ? Target.FromActor(building) : Target.Invalid;
		}
	}

	[Desc("The members take up a posture, in which they stay.")]
	public sealed class TakePostureStep : MissionStep
	{
		[FieldLoader.Require]
		[Desc("The posture.")]
		public readonly Posture Posture = Posture.Guard;

		public override void Begin(MissionTeam team)
		{
			foreach (var member in team.Members)
				OnJoined(team, member);
		}

		public override bool IsDone(MissionTeam team)
		{
			return Posture == Posture.Guard;
		}

		public override void OnJoined(MissionTeam team, Actor member)
		{
			member.TraitOrDefault<MissionPosture>()?.Take(Posture);
		}
	}
}
