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
using System.Linq;
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>The kinds of thing that a script has a team go for.</summary>
	public enum AttackTarget
	{
		None, Anything, Buildings, HarvestersAndRefineries, Infantry, Vehicles, Factories, BaseDefenses, BaseThreats, PowerPlants,
		OccupiableBuildings, TechBuildings
	}

	/// <summary>What there is on the map of the kinds of thing that a script has a team go for.</summary>
	public static class Quarries
	{
		// Whoever can fire within so many cells of the middle of a base is a threat to it.
		const int BaseRange = 20;

		/// <summary>The nearest thing of a kind to a team that <paramref name="suits"/> it; null if there is none.</summary>
		public static Actor Nearest(MissionTeam team, AttackTarget kind, Func<Actor, bool> suits)
		{
			var leader = TeamOrders.LeaderOf(team);
			if (!leader.IsInWorld)
				return null;

			var baseCenter = kind == AttackTarget.BaseThreats ? team.Teams.Mission.Houses.BaseCenter(team.Owner) : null;
			return team.Teams.World.ActorsWithTrait<MissionActor>()
				.Where(a => a.Actor.IsInWorld && IsOfKind(a, kind, leader, baseCenter) && !IsLeftAlone(a.Actor, leader))
				.OrderBy(a => (a.Actor.Location - leader.Location).LengthSquared)
				.Select(a => a.Actor)
				.FirstOrDefault(suits);
		}

		static bool IsOfKind(TraitPair<MissionActor> candidate, AttackTarget kind, Actor leader, CPos? baseCenter)
		{
			// Who passes itself off as a friend is taken for one.
			var actor = candidate.Actor;
			if (actor.AppearsFriendlyTo(leader))
				return false;

			var isBuilding = candidate.Trait.Forces.HasFlag(MissionForces.Buildings);

			// Those that are nobody's yet are there for soldiers and engineers to take. A tank's click leaves them alone.
			if (kind == AttackTarget.OccupiableBuildings)
				return isBuilding && actor.Info.HasTraitInfo<AttackGarrisonedInfo>();

			if (kind == AttackTarget.TechBuildings)
				return actor.Info.HasTraitInfo<CapturableInfo>() && !actor.Info.HasTraitInfo<RequiresBuildableAreaInfo>();

			if (actor.Owner.NonCombatant)
				return false;

			return kind switch
			{
				AttackTarget.Anything => true,
				AttackTarget.Buildings => isBuilding,
				AttackTarget.HarvestersAndRefineries => actor.Info.HasTraitInfo<HarvesterInfo>()
					|| actor.Info.HasTraitInfo<RefineryInfo>() || actor.Info.HasTraitInfo<SlaveMinerParentInfo>(),
				AttackTarget.Infantry => candidate.Trait.Forces.HasFlag(MissionForces.Infantry),
				AttackTarget.Vehicles => candidate.Trait.Forces.HasFlag(MissionForces.Vehicles),
				AttackTarget.Factories => candidate.Trait.Forces.HasFlag(MissionForces.Factories),
				AttackTarget.BaseDefenses => isBuilding && actor.Info.HasTraitInfo<AttackBaseInfo>(),
				AttackTarget.BaseThreats => actor.Info.HasTraitInfo<AttackBaseInfo>() && baseCenter is CPos center
					&& (actor.Location - center).LengthSquared <= BaseRange * BaseRange,
				AttackTarget.PowerPlants => isBuilding && actor.Info.TraitInfos<PowerInfo>().Any(p => p.Amount > 0),
				_ => false
			};
		}

		// As the computer in general, a script leaves alone what nobody fires at unless told to.
		static bool IsLeftAlone(Actor actor, Actor attacker)
		{
			return actor.TraitsImplementing<IDisableEnemyAutoTarget>().Any(d => d.DisableEnemyAutoTarget(actor, attacker));
		}
	}
}
