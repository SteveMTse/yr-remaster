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

using OpenRA.Mods.Common.Traits;
using OpenRA.Mods.YR.Traits;

namespace OpenRA.Mods.YR.Missions
{
	/// <summary>What a house's units are to these events. Aircraft never count, here nor in the original.</summary>
	static class CountedUnits
	{
		public const MissionForces OnLand = MissionForces.Infantry | MissionForces.Vehicles;
		public const MissionForces All = OnLand | MissionForces.Ships;
	}

	/// <summary>An event about a house that it names itself.</summary>
	public abstract class OfHouseEvent : MissionEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.House)]
		[Desc("The house.")]
		public readonly string House = null;

		protected Player Named(MissionTrigger trigger)
		{
			return trigger.Mission.House(House);
		}
	}

	/// <summary>An event about the trigger's own house, which is never met for a trigger that acts for nobody.</summary>
	public abstract class OwnHouseEvent : MissionEvent
	{
		public sealed override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			var house = trigger.House;
			return house != null && IsMetBy(house, trigger.Mission, moment);
		}

		protected abstract bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment);
	}

	/// <summary>An event that is met while a house has none of certain forces left.</summary>
	public abstract class NoneLeftEvent : OfHouseEvent
	{
		protected abstract MissionForces Forces { get; }

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.Mission.Census.Count(Named(trigger), Forces) == 0;
		}
	}

	[Desc("The house has no infantry, vehicles, ships or buildings left.")]
	public sealed class AllDestroyedEvent : NoneLeftEvent
	{
		protected override MissionForces Forces => CountedUnits.All | MissionForces.Buildings;
	}

	[Desc("The house has no infantry, vehicles or ships left.")]
	public sealed class AllUnitsDestroyedEvent : NoneLeftEvent
	{
		protected override MissionForces Forces => CountedUnits.All;
	}

	[Desc("The house has no infantry or vehicles left.")]
	public sealed class AllLandUnitsDestroyedEvent : NoneLeftEvent
	{
		protected override MissionForces Forces => CountedUnits.OnLand;
	}

	[Desc("The house has no ships left.")]
	public sealed class AllNavalUnitsDestroyedEvent : NoneLeftEvent
	{
		protected override MissionForces Forces => MissionForces.Ships;
	}

	[Desc("The house has no buildings left.")]
	public sealed class AllBuildingsDestroyedEvent : NoneLeftEvent
	{
		protected override MissionForces Forces => MissionForces.Buildings;
	}

	/// <summary>An event that asks whether a house uses more power than it makes.</summary>
	public abstract class PowerEvent : OfHouseEvent
	{
		PowerManager power;

		protected bool IsLow(MissionTrigger trigger)
		{
			power ??= Named(trigger).PlayerActor.Trait<PowerManager>();
			return power.ExcessPower < 0;
		}
	}

	[Desc("The house uses more power than it makes.")]
	public sealed class LowPowerEvent : PowerEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return IsLow(trigger);
		}
	}

	[Desc("The house makes as much power as it uses, or more.")]
	public sealed class FullPowerEvent : PowerEvent
	{
		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return !IsLow(trigger);
		}
	}

	[Desc("The trigger's house has lost this many buildings to others, or more.")]
	public sealed class BuildingsDestroyedEvent : OwnHouseEvent
	{
		[FieldLoader.Require]
		[Desc("How many buildings.")]
		public readonly int Count = 0;

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return mission.Census.CountLost(house, MissionForces.Buildings) >= Count;
		}
	}

	[Desc("The trigger's house has lost this many units to others, or more.")]
	public sealed class UnitsDestroyedEvent : OwnHouseEvent
	{
		[FieldLoader.Require]
		[Desc("How many units.")]
		public readonly int Count = 0;

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return mission.Census.CountLost(house, CountedUnits.All) >= Count;
		}
	}

	[Desc("The trigger's house has no building left that makes units.")]
	public sealed class NoFactoriesLeftEvent : OwnHouseEvent
	{
		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return mission.Census.Count(house, MissionForces.Factories) == 0;
		}
	}

	[Desc("The trigger's house has fewer credits than this.")]
	public sealed class CreditsBelowEvent : OwnHouseEvent
	{
		[FieldLoader.Require]
		[Desc("How many credits are enough for this not to be met.")]
		public readonly int Credits = 0;

		PlayerResources purse;

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			purse ??= house.PlayerActor.Trait<PlayerResources>();
			return purse.GetCashAndResources() < Credits;
		}
	}

	[Desc("The trigger's house has a building of this type.")]
	public sealed class BuildingExistsEvent : OwnHouseEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return mission.Census.CountType(house, Type) > 0;
		}
	}

	[Desc("The trigger's house has no building of this type.")]
	public sealed class BuildingGoneEvent : OwnHouseEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return mission.Census.CountType(house, Type) == 0;
		}
	}

	/// <summary>The trigger's house finished building or training one of a type.</summary>
	public abstract class BuiltEvent : OwnHouseEvent
	{
		public override Occurrence ListensTo => Occurrence.Built;

		protected abstract string BuiltType { get; }

		protected override bool IsMetBy(Player house, MissionTriggers mission, in MissionMoment moment)
		{
			return moment.SourceOwner == house && moment.Source.Info.Name == BuiltType;
		}
	}

	[Desc("The trigger's house finished a building of this type.")]
	public sealed class BuildingBuiltEvent : BuiltEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Building)]
		[Desc("The building's type.")]
		public readonly string Type = null;

		protected override string BuiltType => Type;
	}

	/// <summary>The trigger's house finished a unit of a type.</summary>
	public abstract class UnitTypeBuiltEvent : BuiltEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Unit)]
		[Desc("The unit's type.")]
		public readonly string Type = null;

		protected override string BuiltType => Type;
	}

	[Desc("The trigger's house finished a unit of this type.")]
	public sealed class UnitBuiltEvent : UnitTypeBuiltEvent { }

	[Desc("As UnitBuilt: the original's event that names a soldier's type, which here may name any unit's.")]
	public sealed class InfantryTrainedEvent : UnitTypeBuiltEvent { }

	[Desc("As UnitBuilt: the original's event that names an aircraft's type, which here may name any unit's.")]
	public sealed class AircraftBuiltEvent : UnitTypeBuiltEvent { }

	[Desc("This many of a type are in the world, or more, whoever has them.")]
	public sealed class TypeExistsEvent : MissionEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Actor)]
		[Desc("The type.")]
		public readonly string Type = null;

		[Desc("How many of them.")]
		public readonly int Count = 1;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.Mission.Census.CountType(Type) >= Count;
		}
	}

	[Desc("Nothing of a type is in the world, whoever had it.")]
	public sealed class TypeGoneEvent : MissionEvent
	{
		[FieldLoader.Require]
		[MissionReference(MissionPart.Actor)]
		[Desc("The type.")]
		public readonly string Type = null;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.Mission.Census.CountType(Type) == 0;
		}
	}

	[Desc("The bridge over a cell with the tag fell.")]
	public sealed class BridgeDestroyedEvent : MissionEvent
	{
		public override Occurrence ListensTo => Occurrence.BridgeDestroyed;

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return true;
		}
	}

	[Desc("The player has discovered something of the house's since the mission began, whatever has become of it, as",
		"DiscoveredByPlayer has a carrier discovered.")]
	public sealed class HouseDiscoveredEvent : OfHouseEvent
	{
		public override void WatchFromStart(MissionTrigger trigger)
		{
			trigger.Mission.Discovery.Watch(trigger.Mission.Houses.Of(Named(trigger)));
		}

		public override bool IsMet(MissionTrigger trigger, in MissionMoment moment)
		{
			return trigger.Mission.Houses.Of(Named(trigger)).IsDiscovered;
		}
	}
}
