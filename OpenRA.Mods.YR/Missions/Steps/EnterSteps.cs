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
	/// <summary>
	/// A step in which each member goes into the nearest building of one kind that a player's click could send it into.
	/// </summary>
	public abstract class EnterStep : BoardingStep
	{
		/// <summary>Whether a building is of the kind, and of an owner whose buildings the members may enter.</summary>
		protected abstract bool IsOfKind(Player owner, Actor building);

		/// <summary>Whether a building has room for a member beside others of some weight.</summary>
		protected abstract bool HasRoomFor(Actor building, Actor member, int weight);

		protected override bool HasToMove(MissionTeam team, Actor member)
		{
			return BuildingFor(member) != null;
		}

		protected override void Act(MissionTeam team, Actor member)
		{
			Send(member);
		}

		/// <summary>
		/// Sends a unit, of a team or of none, into the nearest building that has room for it beside those that the step has
		/// sent there, and returns whether there is one.
		/// </summary>
		public bool Send(Actor unit)
		{
			var building = BuildingFor(unit);
			if (building == null || ClickOrders.Give(unit, Target.FromActor(building)) == null)
				return false;

			Expect(unit, building);
			return true;
		}

		/// <summary>The nearest building that a click could send a unit into, and that it can get to; null without one.</summary>
		Actor BuildingFor(Actor unit)
		{
			return unit.World.ActorsHavingTrait<MissionActor>()
				.Where(b => b.IsInWorld && IsOfKind(unit.Owner, b) && HasRoomFor(b, unit, WeightOnTheWayTo(b)))
				.OrderBy(b => (b.Location - unit.Location).LengthSquared)
				.FirstOrDefault(b => TeamOrders.CanComeBeside(unit, b)
					&& ClickOrders.Pick(unit, Target.FromActor(b), TargetModifiers.None, out _) != null);
		}
	}

	/// <summary>A step in which the members go aboard buildings that carry them.</summary>
	public abstract class OccupyStep : EnterStep
	{
		protected override bool HasRoomFor(Actor building, Actor member, int weight)
		{
			var cargo = building.TraitOrDefault<Cargo>();
			var passenger = member.Info.TraitInfoOrDefault<PassengerInfo>();
			return cargo != null && passenger != null && cargo.Info.Types.Contains(passenger.CargoType)
				&& cargo.HasSpace(weight + passenger.Weight);
		}
	}

	/// <summary>A step in which the soldiers go into buildings that they fire from.</summary>
	public abstract class GarrisonStep : EnterStep
	{
		protected override bool HasRoomFor(Actor building, Actor member, int weight)
		{
			var passenger = member.Info.TraitInfoOrDefault<PassengerInfo>();
			return passenger != null && building.Trait<Garrisonable>().CanTake(building, member)
				&& building.Trait<Cargo>().HasSpace(weight + passenger.Weight);
		}
	}

	[Desc("The soldiers garrison the nearest building that is nobody's.")]
	public sealed class GarrisonBuildingStep : GarrisonStep
	{
		protected override bool IsOfKind(Player owner, Actor building)
		{
			return building.Owner.NonCombatant && building.Info.HasTraitInfo<GarrisonableInfo>();
		}
	}

	[Desc("The soldiers go into the nearest of their house's battle bunkers.")]
	public sealed class OccupyBattleBunkerStep : GarrisonStep
	{
		protected override bool IsOfKind(Player owner, Actor building)
		{
			// A house in the street that its soldiers hold isn't one that was built.
			return owner == building.Owner && building.Info.HasTraitInfo<GarrisonableInfo>()
				&& building.Info.HasTraitInfo<RequiresBuildableAreaInfo>();
		}
	}

	[Desc("The soldiers go into the nearest of their side's bio reactors.")]
	public sealed class EnterBioReactorStep : OccupyStep
	{
		protected override bool IsOfKind(Player owner, Actor building)
		{
			return owner.IsAlliedWith(building.Owner) && building.Info.HasTraitInfo<PowerInfo>()
				&& building.Info.HasTraitInfo<CargoInfo>();
		}
	}

	[Desc("The members go into the nearest of their side's grinders.")]
	public sealed class EnterGrinderStep : EnterStep
	{
		protected override bool IsOfKind(Player owner, Actor building)
		{
			return owner.IsAlliedWith(building.Owner) && building.Info.HasTraitInfo<GrinderInfo>();
		}

		protected override bool HasRoomFor(Actor building, Actor member, int weight)
		{
			return true;
		}
	}

	[Desc("The vehicles drive into the nearest of their side's tank bunkers, each into one of its own.")]
	public sealed class OccupyTankBunkerStep : EnterStep
	{
		protected override bool IsOfKind(Player owner, Actor building)
		{
			return owner.IsAlliedWith(building.Owner) && building.Info.HasTraitInfo<TankBunkerInfo>();
		}

		protected override bool HasRoomFor(Actor building, Actor member, int weight)
		{
			// A click on a bunker that is taken gives an order too, which does nothing.
			var bunkerable = member.TraitOrDefault<Bunkerable>();
			return weight == 0 && bunkerable != null && bunkerable.Bunker == null && bunkerable.CanEnter(building);
		}
	}
}
