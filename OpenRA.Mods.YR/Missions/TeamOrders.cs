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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Activities;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>Which one of several buildings a script means.</summary>
	public enum WhichBuilding { LeastThreat, MostThreat, Nearest, Farthest }

	/// <summary>What several steps of a script have the members of a team do, and to what.</summary>
	public static class TeamOrders
	{
		/// <summary>The ticks between two looks at how the members get on.</summary>
		public const int LookInterval = 25;

		// Whom so many looks in a row found where it was, without a shot, won't get any farther.
		public const int Patience = 20;

		// As many cells from a place as the engine has a unit stop that a person sends to one that others have taken.
		const int NearEnough = 8;

		// Whoever can fire within so many cells of a building makes it a threat.
		static readonly WDist ThreatRange = WDist.FromCells(10);

		/// <summary>Sends a member somewhere, if it can move, so that it stops to fight what it meets if asked to.</summary>
		public static void SendTo(Actor member, CPos cell, bool fights)
		{
			var move = member.TraitOrDefault<IMove>();
			if (move != null)
				member.QueueActivity(false, fights ? new AttackMoveActivity(member, Go) : Go());

			Activity Go() => move.MoveTo(cell, NearEnough, evaluateNearestMovableCell: true);
		}

		/// <summary>
		/// Whether a member is deployed where it stands, or just changing from or to that. One in a tank bunker counts too.
		/// </summary>
		public static bool IsDeployed(Actor member)
		{
			return DeployedOf(member) != null || member.TraitOrDefault<Bunkerable>()?.Bunker != null;
		}

		/// <summary>
		/// Has a member pack up, or drive out of its bunker, in place of what it was doing if it is deployed, and returns
		/// whether it is.
		/// </summary>
		public static bool PackUp(Actor member)
		{
			var bunkerable = member.TraitOrDefault<Bunkerable>();
			if (bunkerable?.Bunker != null)
			{
				member.QueueActivity(false, bunkerable.DriveOut(member));
				return true;
			}

			var deployed = DeployedOf(member);
			if (deployed == null)
				return false;

			// Until a deployment that has begun is over this ends at once, and has to be given again.
			member.QueueActivity(false, new DeployForGrantedCondition(member, deployed, true));
			return true;
		}

		/// <summary>Has a unit drop what it does, and with that what its turret would go on firing at.</summary>
		public static void Stop(Actor unit)
		{
			unit.ResolveOrder(new Order("Stop", unit, false));
		}

		/// <summary>
		/// Has a member do to something what a player's click on it would: capture it, plant a charge, slip in, fire. What a
		/// click would do nothing to, because it is no enemy, is fired at all the same, and bare ground gets one salvo.
		/// </summary>
		public static void GoFor(Actor member, in Target target)
		{
			if (target.Type == TargetType.Actor && ClickOrders.Give(member, target) != null)
				return;

			var attack = AttackOn(member, target);
			if (attack == null)
				return;

			if (target.Type == TargetType.Terrain)
				member.QueueActivity(false, new FireSalvo(member, attack, target));
			else
				attack.AttackTarget(target, AttackSource.Default, false, true, true);
		}

		/// <summary>Whether a member would do something to a target that it is sent for, and can get to where it does.</summary>
		public static bool CanGoFor(Actor member, Target target)
		{
			return member.IsInWorld && (AttackOn(member, target) != null || CanClickOn(member, target))
				&& CanComeIntoRange(member, target);
		}

		/// <summary>Whether a player's click would have a member do something to another actor, and it can get there.</summary>
		public static bool CanClickOn(Actor member, Actor other)
		{
			var target = Target.FromActor(other);
			return member.IsInWorld && CanClickOn(member, target) && CanComeIntoRange(member, target);
		}

		/// <summary>Whether a weapon of a member's reaches a target from where the member stands.</summary>
		public static bool IsInRange(Actor member, in Target target)
		{
			var attack = AttackOn(member, target);
			return attack != null && target.IsInRange(member.CenterPosition, attack.GetMaximumRangeVersusTarget(target));
		}

		/// <summary>Takes a look at how a member gets on, and returns whether it has got nowhere for long.</summary>
		public static bool IsStuck(Actor member, Standstill standstill)
		{
			// What flies may stand on its pad for long, to be armed again.
			return !member.Info.HasTraitInfo<AircraftInfo>()
				&& standstill.Look(member.Location, member.Trait<MissionActor>().Salvos) >= Patience;
		}

		/// <summary>Whether a member has no shot left, and its house nothing that would arm it again.</summary>
		public static bool IsSpent(Actor member)
		{
			var rearmable = member.TraitOrDefault<Rearmable>();
			return rearmable != null && rearmable.RearmableAmmoPools.All(pool => !pool.HasAmmo)
				&& !member.World.ActorsHavingTrait<Reservable>()
					.Any(a => a.Owner == member.Owner && a.IsInWorld && rearmable.Info.RearmActors.Contains(a.Info.Name));
		}

		/// <summary>Whether a way leads a member to a cell, as far as the ground goes. What flies gets everywhere.</summary>
		public static bool IsWayTo(Actor member, CPos cell)
		{
			var mobile = member.TraitOrDefault<Mobile>();
			return mobile == null || member.World.WorldActor.Trait<IPathFinder>()
				.PathExistsForLocomotor(mobile.Locomotor, member.Location, cell);
		}

		/// <summary>Whether a way leads a member beside something.</summary>
		public static bool CanComeBeside(Actor member, Actor other)
		{
			return Util.AdjacentCells(member.World, Target.FromActor(other)).Any(c => IsWayTo(member, c));
		}

		// To where a weapon of the member's reaches the target, or beside that if none does.
		static bool CanComeIntoRange(Actor member, Target target)
		{
			var range = AttackOn(member, target)?.GetMaximumRangeVersusTarget(target) ?? WDist.Zero;
			if (range == WDist.Zero)
				return Util.AdjacentCells(member.World, target).Any(c => IsWayTo(member, c));

			// What covers several cells can be hit from farther off its middle.
			var map = member.World.Map;
			var reach = range.Length + target.Positions.Max(p => (p - target.CenterPosition).HorizontalLength);
			var cells = Math.Min((reach + 1023) / 1024, map.Grid.MaximumTileSearchRange);
			return map.FindTilesInCircle(map.CellContaining(target.CenterPosition), cells)
				.Any(c => target.IsInRange(map.CenterOfCell(c), range) && IsWayTo(member, c));
		}

		/// <summary>The member by whose place a team's is known: where one was that rides or has yet to land says nothing.</summary>
		public static Actor LeaderOf(MissionTeam team)
		{
			return team.Members.FirstOrDefault(m => m.IsInWorld) ?? team.Members[0];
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

			var here = LeaderOf(team).Location;
			int Distance(Actor building) => (building.Location - here).LengthSquared;

			return which switch
			{
				WhichBuilding.LeastThreat => buildings.MinByOrDefault(b => Threat(team, b)),
				WhichBuilding.MostThreat => buildings.MaxByOrDefault(b => Threat(team, b)),
				WhichBuilding.Nearest => buildings.MinByOrDefault(Distance),
				_ => buildings.MaxByOrDefault(Distance)
			};
		}

		/// <summary>The same of the buildings that aren't those of the team's side.</summary>
		public static Actor ChooseOthers(MissionTeam team, string type, WhichBuilding which)
		{
			return Choose(team, type, owner => !team.Owner.IsAlliedWith(owner), which);
		}

		static bool CanClickOn(Actor member, Target target)
		{
			return target.Type == TargetType.Actor && ClickOrders.Pick(member, target, TargetModifiers.None, out _) != null;
		}

		static GrantConditionOnDeploy DeployedOf(Actor member)
		{
			return member.TraitsImplementing<GrantConditionOnDeploy>()
				.FirstOrDefault(d => !d.IsTraitDisabled && d.DeployState != DeployState.Undeployed);
		}

		// One whose weapon has no shot left just now counts too: it will have some again.
		static AttackBase AttackOn(Actor member, Target target)
		{
			return member.TraitsImplementing<AttackBase>()
				.FirstOrDefault(a => !a.IsTraitDisabled && a.GetMaximumRangeVersusTarget(target) > WDist.Zero);
		}

		static int Threat(MissionTeam team, Actor building)
		{
			return building.World.FindActorsInCircle(building.CenterPosition, ThreatRange)
				.Count(a => a.Info.HasTraitInfo<AttackBaseInfo>() && team.Owner.RelationshipWith(a.Owner) == PlayerRelationship.Enemy);
		}
	}
}
