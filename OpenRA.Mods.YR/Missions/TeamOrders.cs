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
using OpenRA.Activities;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Which one of several buildings a script means.</summary>
	public enum WhichBuilding { LeastThreat, MostThreat, Nearest, Farthest }

	/// <summary>What several steps of a script have the members of a team do, and to what.</summary>
	public static class TeamOrders
	{
		// As many cells from a place as the engine has a unit stop that a person sends to one that others have taken.
		const int NearEnough = 8;

		// Whoever can fire within so many cells of a building makes it a threat.
		static readonly WDist ThreatRange = WDist.FromCells(10);

		/// <summary>
		/// Sends a member somewhere, so that it stops to fight what it meets if asked to. Returns whether it can move.
		/// </summary>
		public static bool SendTo(Actor member, CPos cell, bool fights)
		{
			var move = member.TraitOrDefault<IMove>();
			if (move == null)
				return false;

			member.QueueActivity(false, fights ? new AttackMoveActivity(member, Go) : Go());
			return true;

			Activity Go() => move.MoveTo(cell, NearEnough, evaluateNearestMovableCell: true);
		}

		/// <summary>
		/// Has a member do to something what a player's click on it would: capture it, plant a charge, slip in, fire. If a
		/// click would do nothing, because it is no enemy or only ground, it is fired at. Returns whether the member has
		/// anything to do to it.
		/// </summary>
		public static bool GoFor(Actor member, in Target target)
		{
			if (target.Type == TargetType.Actor && ClickOrders.Give(member, target) != null)
				return true;

			var attack = AttackOn(member, target);
			attack?.AttackTarget(target, AttackSource.Default, false, true, true);
			return attack != null;
		}

		/// <summary>Whether a player's click would have a member do something to another actor, and it could get there.</summary>
		public static bool CanGoFor(Actor member, Actor other)
		{
			var target = Target.FromActor(other);
			if (!member.IsInWorld || ClickOrders.Pick(member, target, TargetModifiers.None, out _) == null)
				return false;

			var mobile = member.TraitOrDefault<Mobile>();
			if (mobile == null)
				return true;

			// What can't be reached may still come into range from somewhere near.
			var world = member.World;
			var paths = world.WorldActor.Trait<IPathFinder>();
			var range = AttackOn(member, target)?.GetMaximumRangeVersusTarget(target) ?? WDist.Zero;
			return world.Map.FindTilesInCircle(other.Location, range.Length / 1024)
				.Any(c => paths.PathExistsForLocomotor(mobile.Locomotor, member.Location, c));
		}

		/// <summary>The building whose ground a cell is, or null.</summary>
		public static Actor BuildingAt(World world, CPos cell)
		{
			return world.WorldActor.Trait<BuildingInfluence>().GetBuildingsAt(cell).FirstOrDefault();
		}

		/// <summary>Of the buildings of a type that some players have, the one that a script means; null if there is none.</summary>
		public static Actor Choose(MissionTeam team, string type, Func<Player, bool> isOneOfThem, WhichBuilding which)
		{
			var buildings = team.Teams.World.ActorsHavingTrait<MissionActor>()
				.Where(b => b.IsInWorld && b.Info.Name == type && isOneOfThem(b.Owner));

			int Distance(Actor building) => (building.Location - team.Members[0].Location).LengthSquared;

			return which switch
			{
				WhichBuilding.LeastThreat => buildings.MinByOrDefault(b => Threat(team, b)),
				WhichBuilding.MostThreat => buildings.MaxByOrDefault(b => Threat(team, b)),
				WhichBuilding.Nearest => buildings.MinByOrDefault(Distance),
				_ => buildings.MaxByOrDefault(Distance)
			};
		}

		static AttackBase AttackOn(Actor member, Target target)
		{
			return member.TraitsImplementing<AttackBase>().FirstOrDefault(a => !a.IsTraitDisabled && a.HasAnyValidWeapons(target));
		}

		static int Threat(MissionTeam team, Actor building)
		{
			return building.World.FindActorsInCircle(building.CenterPosition, ThreatRange)
				.Count(a => a.Info.HasTraitInfo<AttackBaseInfo>() && team.Owner.RelationshipWith(a.Owner) == PlayerRelationship.Enemy);
		}
	}
}
