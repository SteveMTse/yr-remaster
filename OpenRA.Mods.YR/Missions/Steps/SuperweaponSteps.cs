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
using OpenRA.Mods.Cnc.Activities;
using OpenRA.Mods.Common.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step in which the team's house helps it with a superweapon. The team waits for one that is nearly charged, and goes
	/// on without one that isn't, or that the house hasn't got.
	/// </summary>
	public abstract class SuperweaponStep : MissionStep
	{
		bool hasFired;

		/// <summary>The superweapon, by the original's name.</summary>
		protected abstract string Superweapon { get; }

		public override bool IsDone(MissionTeam team)
		{
			if (hasFired)
				return HasWorked(team);

			// The player fires for themselves.
			if (team.Owner == team.Teams.Mission.Human)
				return true;

			var houses = team.Teams.Mission.Houses;
			var superweapons = houses.Of(team.Owner).Superweapons;
			if (superweapons.IsCharged(Superweapon, 100))
			{
				Fire(team, superweapons);
				hasFired = true;
				return HasWorked(team);
			}

			return !superweapons.IsCharged(Superweapon, houses.Info.NearlyReadyPercent);
		}

		protected abstract void Fire(MissionTeam team, HouseSuperweapons superweapons);

		/// <summary>Whether the members have felt what the superweapon does.</summary>
		protected virtual bool HasWorked(MissionTeam team)
		{
			return true;
		}
	}

	[Desc("The house has its iron curtain make the members invulnerable.")]
	public sealed class IronCurtainOnTeamStep : SuperweaponStep
	{
		protected override string Superweapon => "IronCurtainSpecial";

		protected override void Fire(MissionTeam team, HouseSuperweapons superweapons)
		{
			var leader = TeamOrders.LeaderOf(team);
			if (leader.IsInWorld)
				superweapons.Fire(Superweapon, leader.Location);
		}
	}

	/// <summary>A step in which the house has its chronosphere put the members beside something.</summary>
	public abstract class ChronoshiftStep : SuperweaponStep
	{
		// How many cells off its goal the team looks for a place where it can stand.
		const int SearchRange = 10;

		// The chronosphere moves who stands within so many cells of the one at which it is aimed, to the left as well as up.
		const int Reach = 1;

		protected override string Superweapon => "ChronoSphereSpecial";

		protected override void Fire(MissionTeam team, HouseSuperweapons superweapons)
		{
			var leader = TeamOrders.LeaderOf(team);
			if (GoalOf(team) is Actor goal && PlaceBeside(goal, team, leader.Location) is CPos place)
				superweapons.Fire(Superweapon, place, leader.Location);
		}

		/// <summary>What the members are to stand beside; null if there is none, and then they stay.</summary>
		protected abstract Actor GoalOf(MissionTeam team);

		// The next step would have a member do something else before it has jumped.
		protected override bool HasWorked(MissionTeam team)
		{
			return !team.Members.Any(m => m.IsBusyWith<Teleport>());
		}

		/// <summary>
		/// The place for whoever stands at a cell now where most of the members around that can stand, which keep their places
		/// beside it; the nearest such to the goal. Null if none of them can stand anywhere there.
		/// </summary>
		static CPos? PlaceBeside(Actor goal, MissionTeam team, CPos from)
		{
			var movers = team.Members
				.Where(m => m.IsInWorld && Math.Abs(m.Location.X - from.X) <= Reach && Math.Abs(m.Location.Y - from.Y) <= Reach)
				.Select(m => (Position: m.OccupiesSpace as IPositionable, Offset: m.Location - from))
				.Where(m => m.Position != null)
				.ToArray();

			// None is unexplored to a house that a computer plays.
			int Landing(CPos cell) => movers.Count(m => m.Position.CanEnterCell(cell + m.Offset));

			var place = goal.World.Map.FindTilesInCircle(goal.Location, SearchRange).MaxByOrDefault(Landing);
			return Landing(place) > 0 ? place : null;
		}
	}

	[Desc("The house has its chronosphere put the members beside a building of a kind.")]
	public sealed class ChronoshiftToBuildingStep : ChronoshiftStep
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The kind.")]
		public readonly string Type = null;

		[FieldLoader.Require]
		[Desc("Which one of several.")]
		public readonly WhichBuilding Which = WhichBuilding.Nearest;

		protected override Actor GoalOf(MissionTeam team)
		{
			return TeamOrders.ChooseOthers(team, Type, Which);
		}
	}

	[Desc("The house has its chronosphere put the members beside what is nearest to them of a kind.")]
	public sealed class ChronoshiftToTargetStep : ChronoshiftStep
	{
		[FieldLoader.Require]
		[Desc("The kind.")]
		public readonly AttackTarget Target = AttackTarget.None;

		protected override Actor GoalOf(MissionTeam team)
		{
			return Quarries.Nearest(team, Target, a => a.CanBeViewedByPlayer(team.Owner));
		}
	}
}
