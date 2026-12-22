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
using OpenRA.Mods.Common.Activities;
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	[Desc("The members board those of them that can carry others.")]
	public sealed class LoadOntoTransportStep : MemberStep
	{
		// What is on its way to each carrier: the engine counts a passenger only once it stands before the door.
		Dictionary<Actor, int> expected;

		public override void Begin(MissionTeam team)
		{
			expected = new Dictionary<Actor, int>();
			base.Begin(team);
		}

		protected override bool Act(MissionTeam team, Actor member)
		{
			var passenger = member.Info.TraitInfoOrDefault<PassengerInfo>();
			if (passenger == null)
				return false;

			foreach (var carrier in team.Members)
			{
				var cargo = carrier.TraitOrDefault<Cargo>();
				if (cargo == null || carrier == member || !cargo.Info.Types.Contains(passenger.CargoType))
					continue;

				var weight = expected.GetValueOrDefault(carrier) + passenger.Weight;
				if (!cargo.HasSpace(weight))
					continue;

				expected[carrier] = weight;
				member.ResolveOrder(new Order("EnterTransport", member, Target.FromActor(carrier), false));
				return true;
			}

			return false;
		}
	}

	/// <summary>Whom a team still holds once its transports are empty.</summary>
	public enum KeptMembers { All, Transports, Passengers, None }

	[Desc("The members that carry others put them down where they are. Then the team lets some of its members go.")]
	public sealed class UnloadStep : MemberStep
	{
		[Desc("Whom it keeps.")]
		public readonly KeptMembers Keep = KeptMembers.All;

		public override bool IsDone(MissionTeam team)
		{
			if (!base.IsDone(team))
				return false;

			foreach (var member in team.Members.ToArray())
				if (Keep != KeptMembers.All && Keep != RoleOf(member))
					member.Trait<MissionActor>().LeaveTeam();

			return true;
		}

		protected override bool Act(MissionTeam team, Actor member)
		{
			var cargo = member.TraitOrDefault<Cargo>();
			if (cargo == null || cargo.IsEmpty())
				return false;

			member.QueueActivity(false, new UnloadCargo(member, cargo.Info.LoadRange));
			return true;
		}

		static KeptMembers RoleOf(Actor member)
		{
			return member.Info.HasTraitInfo<CargoInfo>() ? KeptMembers.Transports : KeptMembers.Passengers;
		}
	}

	[Desc("Each member that can deploy does.")]
	public sealed class DeployStep : MemberStep
	{
		protected override bool Act(MissionTeam team, Actor member)
		{
			var acts = false;
			foreach (var deploy in member.TraitsImplementing<IIssueDeployOrder>().ToArray())
			{
				if (!deploy.CanIssueDeployOrder(member, false))
					continue;

				var order = deploy.IssueDeployOrder(member, false);
				if (order == null || !member.AcceptsOrder(order.OrderString))
					continue;

				member.ResolveOrder(order);
				acts = true;
			}

			return acts;
		}
	}
}
