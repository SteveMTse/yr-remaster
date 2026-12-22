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
using OpenRA.Mods.Common;
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The members board those of them that can carry others.")]
	public sealed class LoadOntoTransportStep : BoardingStep
	{
		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return CarrierFor(team, member) != null;
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			var carrier = CarrierFor(team, member);
			if (carrier == null)
				return;

			Expect(member, carrier);
			member.ResolveOrder(new Order("EnterTransport", member, Target.FromActor(carrier), false));
		}

		/// <summary>The first member that has room for another, which can get to it; null if there is none.</summary>
		Actor CarrierFor(MissionTeam team, Actor member)
		{
			var passenger = member.Info.TraitInfoOrDefault<PassengerInfo>();
			if (passenger == null)
				return null;

			foreach (var carrier in team.Members)
			{
				var cargo = carrier.TraitOrDefault<Cargo>();
				if (cargo != null && carrier != member && carrier.IsInWorld && cargo.Info.Types.Contains(passenger.CargoType)
					&& cargo.HasSpace(WeightOnTheWayTo(carrier) + passenger.Weight)
					&& TeamOrders.CanComeBeside(member, carrier))
					return carrier;
			}

			return null;
		}
	}

	[Desc("Nothing more: LoadOntoTransport, after which it comes in a script, is over only once all who can are aboard.")]
	public sealed class WaitUntilLoadedStep : MissionStep { }

	/// <summary>Whom a team still holds once its transports are empty.</summary>
	public enum KeptMembers { All, Transports, Passengers, None }

	[Desc("The members that carry others put them down where they are, or at the nearest place where they can. Then the team",
		"lets some of its members go, and its empty carriers leave the map if its type says so.")]
	public sealed class UnloadStep : MemberStep
	{
		// How many cells off a carrier looks for a place where it can put its passengers down.
		const int SearchRange = 10;

		[Desc("Whom it keeps.")]
		public readonly KeptMembers Keep = KeptMembers.All;

		public override bool IsDone(MissionTeam team)
		{
			if (!base.IsDone(team))
				return false;

			foreach (var member in team.Members.ToArray())
			{
				var actor = member.Trait<MissionActor>();
				if (team.Info.TransportsReturn && member.IsInWorld && member.TraitOrDefault<Cargo>()?.IsEmpty() == true)
					actor.LeaveMap();
				else if (Keep != KeptMembers.All && Keep != RoleOf(member))
					actor.LeaveTeam();
			}

			return true;
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			var cargo = member.TraitOrDefault<Cargo>();
			if (cargo != null && !cargo.IsEmpty() && PlaceFor(member, cargo) is CPos place)
				member.QueueActivity(false, new UnloadCargo(member, Target.FromCell(member.World, place), WDist.Zero));
		}

		protected override bool IsThrough(MissionTeam team, Actor member)
		{
			return member.Trait<Cargo>().IsEmpty();
		}

		// The passengers get off once those make room who stand around them.
		protected override bool IsPatient => true;

		/// <summary>The cell nearest to a carrier at which it can stop and a passenger get off, or null if none is near.</summary>
		static CPos? PlaceFor(Actor carrier, Cargo cargo)
		{
			var map = carrier.World.Map;
			var terrain = cargo.Info.UnloadTerrainTypes;
			foreach (var cell in map.FindTilesInCircle(carrier.Location, SearchRange))
				if ((terrain.Count == 0 || terrain.Contains(map.GetTerrainInfo(cell).Type)) && CanStopAt(carrier, cell)
					&& Util.ExpandFootprint(cell, true).Any(c => c != cell && CanGetOffTo(cargo, c)))
					return cell;

			return null;
		}

		static bool CanStopAt(Actor carrier, CPos cell)
		{
			var aircraft = carrier.TraitOrDefault<Aircraft>();
			if (aircraft != null)
				return aircraft.CanLand(cell, blockedByMobile: false);

			var mobile = carrier.TraitOrDefault<Mobile>();
			return cell == carrier.Location || (mobile != null && mobile.CanEnterCell(cell, carrier, BlockedByActor.Stationary)
				&& TeamOrders.IsWayTo(carrier, cell));
		}

		static bool CanGetOffTo(Cargo cargo, CPos cell)
		{
			return cargo.Passengers.Any(p => p.Trait<IPositionable>().CanEnterCell(cell, null, BlockedByActor.Immovable));
		}

		static KeptMembers RoleOf(Actor member)
		{
			return member.Info.HasTraitInfo<CargoInfo>() ? KeptMembers.Transports : KeptMembers.Passengers;
		}
	}

	[Desc("Each member that can deploy does, unless it is deployed already.")]
	public sealed class DeployStep : MemberStep
	{
		protected override void Act(MissionTeam team, Actor member)
		{
			// The same order would have it pack up.
			if (TeamOrders.IsDeployed(member))
				return;

			foreach (var deploy in member.TraitsImplementing<IIssueDeployOrder>().ToArray())
			{
				if (!deploy.CanIssueDeployOrder(member, false))
					continue;

				var order = deploy.IssueDeployOrder(member, false);
				if (order != null && member.AcceptsOrder(order.OrderString))
					member.ResolveOrder(order);
			}
		}
	}
}
