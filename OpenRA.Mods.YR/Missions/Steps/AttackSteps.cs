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

using System.Linq;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The kinds of thing that a script has a team go for.</summary>
	public enum AttackTarget
	{
		None, Anything, Buildings, HarvestersAndRefineries, Infantry, Vehicles, Factories, BaseDefenses, BaseThreats, PowerPlants,
		OccupiableBuildings, TechBuildings
	}

	[Desc("The members go for what is nearest to the team of a kind, all for the same, and then for the next. Who can do nothing",
		"to it comes along.")]
	public sealed class AttackStep : MissionStep
	{
		// The ticks between two looks for members that have nothing to do.
		const int LookInterval = 25;

		// Whoever can fire within so many cells of the middle of a base is a threat to it.
		const int BaseRange = 20;

		[FieldLoader.Require]
		[Desc("The kind.")]
		public readonly AttackTarget Target = AttackTarget.None;

		Actor quarry;
		int lookTicks;

		public override bool IsDone(MissionTeam team)
		{
			var isNew = quarry == null || quarry.IsDead || !quarry.IsInWorld || team.Owner.IsAlliedWith(quarry.Owner);
			if (isNew)
				quarry = Nearest(team);

			if (quarry == null)
				return true;

			if (!isNew && --lookTicks > 0)
				return false;

			lookTicks = LookInterval;
			foreach (var member in team.Members.ToArray())
				if (isNew || member.IsIdle)
					SetOnQuarry(member);

			return false;
		}

		public override void OnJoined(MissionTeam team, Actor member)
		{
			if (quarry != null)
				SetOnQuarry(member);
		}

		void SetOnQuarry(Actor member)
		{
			if (member.IsInWorld && ClickOrders.Give(member, OpenRA.Traits.Target.FromActor(quarry)) == null)
				TeamOrders.SendTo(member, quarry.Location, true);
		}

		Actor Nearest(MissionTeam team)
		{
			var leader = team.Members.FirstOrDefault(m => m.IsInWorld);
			if (leader == null)
				return null;

			return team.Teams.World.ActorsWithTrait<MissionActor>()
				.Where(a => a.Actor.IsInWorld && IsOfKind(team, a) && !IsLeftAlone(a.Actor, leader))
				.OrderBy(a => (a.Actor.Location - leader.Location).LengthSquared)
				.Select(a => a.Actor)
				.FirstOrDefault(a => team.Members.Any(m => TeamOrders.CanGoFor(m, a)));
		}

		bool IsOfKind(MissionTeam team, TraitPair<MissionActor> candidate)
		{
			var actor = candidate.Actor;
			if (team.Owner.IsAlliedWith(actor.Owner))
				return false;

			// Those that are nobody's yet are there to be taken, as much as those that an enemy has. No house builds one.
			if (Target == AttackTarget.OccupiableBuildings)
				return actor.Info.HasTraitInfo<AttackGarrisonedInfo>();

			if (Target == AttackTarget.TechBuildings)
				return actor.Info.HasTraitInfo<CapturableInfo>() && !actor.Info.HasTraitInfo<RequiresBuildableAreaInfo>();

			if (actor.Owner.NonCombatant)
				return false;

			var isBuilding = candidate.Trait.Forces.HasFlag(MissionForces.Buildings);
			return Target switch
			{
				AttackTarget.Anything => true,
				AttackTarget.Buildings => isBuilding,
				AttackTarget.HarvestersAndRefineries => actor.Info.HasTraitInfo<HarvesterInfo>()
					|| actor.Info.HasTraitInfo<RefineryInfo>() || actor.Info.HasTraitInfo<SlaveMinerParentInfo>(),
				AttackTarget.Infantry => candidate.Trait.Forces.HasFlag(MissionForces.Infantry),
				AttackTarget.Vehicles => candidate.Trait.Forces.HasFlag(MissionForces.Vehicles),
				AttackTarget.Factories => candidate.Trait.Forces.HasFlag(MissionForces.Factories),
				AttackTarget.BaseDefenses => isBuilding && actor.Info.HasTraitInfo<AttackBaseInfo>(),
				AttackTarget.BaseThreats => actor.Info.HasTraitInfo<AttackBaseInfo>() && IsAtBaseOf(team, actor),
				AttackTarget.PowerPlants => isBuilding && actor.Info.TraitInfos<PowerInfo>().Any(p => p.Amount > 0),
				_ => false
			};
		}

		static bool IsAtBaseOf(MissionTeam team, Actor actor)
		{
			return team.Teams.Mission.Houses.BaseCenter(team.Owner) is CPos center
				&& (actor.Location - center).LengthSquared <= BaseRange * BaseRange;
		}

		// As the computer in general, a script leaves alone what nobody fires at unless told to.
		static bool IsLeftAlone(Actor actor, Actor attacker)
		{
			return actor.TraitsImplementing<IDisableEnemyAutoTarget>().Any(d => d.DisableEnemyAutoTarget(actor, attacker));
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

		protected override bool Act(MissionTeam team, Actor member)
		{
			return target.Type != TargetType.Invalid && TeamOrders.GoFor(member, target);
		}
	}

	[Desc("The members go for the building at a waypoint, or fire at the ground there if there is none.")]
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
