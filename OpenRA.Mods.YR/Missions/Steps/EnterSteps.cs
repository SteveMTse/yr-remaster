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
using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;
using OpenRA.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>
	/// A step in which each member goes into the nearest building of one kind that a player's click could send it into.
	/// </summary>
	public abstract class EnterStep : MemberStep
	{
		// Where the members that have their part already go: not all of them need fit into one building.
		Dictionary<Actor, int> expected;

		/// <summary>Whether a building is of the kind, and of an owner whose buildings the members may enter.</summary>
		protected abstract bool IsOfKind(MissionTeam team, Actor building);

		/// <summary>Whether a building has room for a member and so many others.</summary>
		protected abstract bool HasRoomFor(Actor building, Actor member, int others);

		public override void Begin(MissionTeam team)
		{
			expected = new Dictionary<Actor, int>();
			base.Begin(team);
		}

		protected override bool Act(MissionTeam team, Actor member)
		{
			var buildings = team.Teams.World.ActorsHavingTrait<MissionActor>()
				.Where(b => b.IsInWorld && IsOfKind(team, b) && HasRoomFor(b, member, expected.GetValueOrDefault(b)))
				.OrderBy(b => (b.Location - member.Location).LengthSquared);

			var building = buildings.FirstOrDefault(b => ClickOrders.Give(member, Target.FromActor(b)) != null);
			if (building == null)
				return false;

			expected[building] = expected.GetValueOrDefault(building) + 1;
			return true;
		}
	}

	/// <summary>A step in which the members go aboard buildings that carry them.</summary>
	public abstract class OccupyStep : EnterStep
	{
		protected override bool HasRoomFor(Actor building, Actor member, int others)
		{
			var cargo = building.TraitOrDefault<Cargo>();
			var passenger = member.Info.TraitInfoOrDefault<PassengerInfo>();
			return cargo != null && passenger != null && cargo.Info.Types.Contains(passenger.CargoType)
				&& cargo.HasSpace((others + 1) * passenger.Weight);
		}
	}

	[Desc("The soldiers garrison the nearest building that is nobody's.")]
	public sealed class GarrisonBuildingStep : OccupyStep
	{
		protected override bool IsOfKind(MissionTeam team, Actor building)
		{
			return building.Owner.NonCombatant && building.Info.HasTraitInfo<AttackGarrisonedInfo>();
		}
	}

	[Desc("The soldiers go into the nearest of their side's bio reactors.")]
	public sealed class EnterBioReactorStep : OccupyStep
	{
		protected override bool IsOfKind(MissionTeam team, Actor building)
		{
			return team.Owner.IsAlliedWith(building.Owner) && building.Info.HasTraitInfo<PowerInfo>()
				&& building.Info.HasTraitInfo<CargoInfo>();
		}
	}

	[Desc("The members go into the nearest of their side's grinders.")]
	public sealed class EnterGrinderStep : EnterStep
	{
		protected override bool IsOfKind(MissionTeam team, Actor building)
		{
			return team.Owner.IsAlliedWith(building.Owner) && building.Info.HasTraitInfo<GrinderInfo>();
		}

		protected override bool HasRoomFor(Actor building, Actor member, int others)
		{
			return true;
		}
	}
}
